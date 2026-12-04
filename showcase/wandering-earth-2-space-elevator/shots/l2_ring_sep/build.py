"""Round 2 reconstructed ring passage. Build through tools/bl.sh from the project root."""
import sys
from pathlib import Path
ROOT=Path(r"D:\Craft\projects\shot-replica")
sys.path.insert(0,str(ROOT))
import sr
import json, math, random, bpy
from mathutils import Vector, Matrix, Euler, Quaternion
from tools.sfm_scaffold import load
from assets.ring.parts import load_ring
SHOT=ROOT/'shots/l2_ring_sep'
DOC=json.loads((SHOT/'layout_r2.json').read_text())
FPS_LENS=84.06806303604806*1280/36
BLOCK='--block' in sys.argv
sc=sr.scene.reset('l2_ring_sep')
def empty(name,parent=None):
    o=bpy.data.objects.new(name,None);sc.collection.objects.link(o);o.parent=parent;return o
def rot(x):
    return Euler(tuple(math.radians(v) for v in x)).to_quaternion()
def pix(px,dep):
    return Vector(((px[0]-640)*dep/FPS_LENS,(282-px[1])*dep/FPS_LENS,-dep))
def key(o,attr,v,f):
    setattr(o,attr,v);o.keyframe_insert(attr,frame=f)
def add_mat_outline(name,points,thick,m,parent=None,kind='tube'):
    pp=[Vector(x) for x in points]; children=[]
    for i,(a,b) in enumerate(zip(pp,pp[1:])):
        if (b-a).length<.01:continue
        if kind=='truss':
            o=sr.kit.truss_beam(a,b,thick,seed=5+i,bays=max(2,int((a-b).length/thick)),name=f'{name}.{i}')
        else:o=sr.geo.tube(f'{name}.{i}',a,b,thick,verts=8,mat=m)
        o.parent=parent;children.append(o)
    return children
def set_matrix(o,m):
    o.rotation_mode='QUATERNION';o.rotation_quaternion=m.to_quaternion()
def fit_camera():
    c0,a=load('l2_ring_sep',0);c1,b=load('l2_ring_sep',1)
    k0,k1=[json.loads((SHOT/'sfm'/f'dense_{i}.json').read_text()) for i in (0,1)]
    last=k0[-1]; first=k1[0]
    q=rot(last['rot'])@rot(first['rot']).inverted()
    tr=Vector(last['loc'])-q@Vector(first['loc'])
    c1.parent.location=tr;c1.parent.rotation_mode='QUATERNION';c1.parent.rotation_quaternion=q
    # Publish a single active camera to keep projection and render tools in agreement.
    merged=k0.copy()
    for k in k1:
        rr=q@rot(k['rot']);loc=tr+q@Vector(k['loc'])
        merged.append(dict(k,loc=list(loc),rot=[math.degrees(v) for v in rr.to_euler()]))
    from shots.l2_ring_sep.camera_path import smooth
    car_center=json.loads((SHOT/'sfm/car_to_model0.json').read_text())['loc']
    targets=(car_center,DOC['pass']['ring']['center'],tr+q@Vector(DOC['star']['ring']['center']))
    sr.cam.set_keys(c0,smooth(merged,targets));sc.camera=c0
    return c0,c1.parent
cam,late=fit_camera()
cam.data.clip_start=.018
sc.frame_set(1758)
car_transform=json.loads((SHOT/'sfm/car_to_model0.json').read_text())
qcar=rot(car_transform['rot'])
sun=qcar@rot((38,0,125))
nt=sr.look.space(sc,tuple(math.degrees(v) for v in sun.to_euler()),key=10.5,fill=.045,rim=.08,glow=.56,vignette=.28,grain=.014,exposure=-.15)
nt.nodes['saturation'].inputs['Saturation'].default_value=.98
nt.nodes['glow'].inputs['Threshold'].default_value=.65
sc.eevee.volumetric_start=.05
sc.eevee.volumetric_end=180
# Sample the actual passage during the half-frame shutter. The near truss
# accelerates through the camera field faster than a single velocity sample.
sc.eevee.motion_blur_steps=3
sc.eevee.motion_blur_max=12
sr.fx.stars(sc,.28,23)
def projected_lift():
    last=next(n for n in nt.nodes if n.type=='COMPOSITE')
    s=last.inputs[0].links[0].from_socket
    mix=nt.nodes.new('CompositorNodeMixRGB');mix.blend_type='ADD'
    mix.inputs[0].default_value=1;mix.inputs[2].default_value=(.0028,.0049,.0031,1)
    nt.links.new(s,mix.inputs[1]);nt.links.new(mix.outputs[0],last.inputs[0])
projected_lift()
DARK=sr.mat.hull_grey('structural.Teal',.07,.65)
EDGE=sr.mat.paint('galvanised.rail',(.20,.245,.23),rough=.39,wear=.6)
def fade_surface(obj, start, end, entering=False):
    # Fade between the openings observed in different SfM models. Cache the
    # shader by source and interval so a whole assembly shares one transition.
    for slot in obj.material_slots:
        if not slot.material:
            continue
        ident=(slot.material,start,end,entering)
        if ident in fade_materials:
            slot.link='OBJECT';slot.material=fade_materials[ident]
            continue
        mat=slot.material.copy()
        fade_materials[ident]=mat
        slot.link='OBJECT';slot.material=mat
        tree=mat.node_tree
        out=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
        surface=out.inputs['Surface'];shader=surface.links[0].from_socket
        fade=tree.nodes.new('ShaderNodeMixShader')
        tree.links.new(shader,fade.inputs[1])
        tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0],fade.inputs[2])
        tree.links.new(fade.outputs[0],surface)
        for frame,value in [(start,float(entering)),(end,float(not entering))]:
            key(fade.inputs[0],'default_value',value,frame)

fade_materials={}
def car():
    root=sr.asset.load('car',loc=car_transform['loc'],rot=car_transform['rot'],scale=car_transform['scale'])
    # The prior shot has the shared hero flame and wake shaders. Append just these materials.
    with bpy.data.libraries.load(str(ROOT/'shots/l1_pullout/scene.blend'),link=False) as (src,dst):
        dst.materials=[m for m in src.materials if m.startswith(('l1_flame_','l1_column_'))]
    sc.frame_set(1758);bpy.context.view_layer.update()
    mroot=root.matrix_world.inverted()
    for o in list(root.children_recursive):
        if not o.name.startswith('nozzle_'):continue
        tag=o.name.split('_')[1][:2]; p=mroot@o.matrix_world.translation
        for flame in [True,False]:
            ob=sr.fx.plume(('fire_' if flame else 'vacuum_')+tag,tuple(p+Vector((0,0,0 if flame else -1))), (0,0,-1),28 if flame else 575,1.88 if flame else 1.65,(1,.25,.045),2.2 if flame else .01,ord(tag[0])+int(tag[1]),kind='flame' if flame else 'trail')
            ob.parent=root
            mat=bpy.data.materials.get(('l1_flame_' if flame else 'l1_column_')+tag)
            if mat:
                ob.data.materials[0]=mat
                if not flame:
                    # The long station passage shares l1's near-nozzle onset in metres.
                    # Pull its ramp stops toward the throat when the wake is extended.
                    for n in mat.node_tree.nodes:
                        if n.type!='VALTORGB':continue
                        ramp=n.color_ramp
                        if len(ramp.elements) in (4,5):
                            elements=list(ramp.elements)
                            for el in elements[1:-1]:el.position*=.15
            # The rear pod's visible outlet sits down the tapered fairing in the preceding shot.
            if tag[0] in 'CD':ob.location+=Vector((0,-30-p.y,-13.85-p.z))
            for light in ob.children:
                if light.type=='LIGHT':
                    light.hide_render=True;light.data.use_shadow=False
    # Match the key's occlusion on the right and the shadow lining of the two rear pods.
    selection=bpy.data.collections.new('pods in exhaust shadow')
    for part in list(root.children_recursive):
        if any(part.name.split('.')[0]==f'pod_{tag}' for tag in 'BCD'):
            selection.objects.link(part)
            if part.name.startswith(('pod_C','pod_D')):
                part.data=part.data.copy()
                part.data.materials.append(sr.mat.hull_grey('rear pod heatshield lining',.018,.7))
                for face in part.data.polygons:
                    if (part.matrix_basis.to_3x3()@face.normal).normalized().y>.94:
                        face.material_index=len(part.data.materials)-1
    for child in selection.collection_objects:child.light_linking.link_state='EXCLUDE'
    side=next(part for part in root.children_recursive if part.name.split('.')[0]=='pod_B')
    rimset=bpy.data.collections.new('numbered pod graze');rimset.objects.link(side)
    rim=sr.light.sun('numbered pod graze',tuple(math.degrees(v) for v in (qcar@rot((65,0,-93))).to_euler()),4.9,(.92,.97,1),angle_deg=1.4)
    rim.light_linking.receiver_collection=rimset
    bpy.data.objects['look_sun'].light_linking.receiver_collection=selection
    with bpy.data.libraries.load(str(ROOT/'shots/l1_pullout/scene.blend')) as (source,dst):
        dst.objects=[n for n in source.objects if n.startswith(('l1_aft_fairing_','l1_scattered_light_')) or (n.startswith('cable_') and not n.startswith('cable_far'))]
    for obj in dst.objects:
        if obj.parent: obj.parent=None
        obj.parent=root;sc.collection.objects.link(obj)
        for con in obj.constraints:
            if con.type=='LOCKED_TRACK':con.target=cam
    for obj in root.children_recursive:
        if obj.name.startswith('cable_'):
            for slot in obj.material_slots:
                slot.material=sr.mat.paint('car sleeve cable',(.087,.115,.11),rough=.71,wear=.4)
            fade_surface(obj, 1766, 1778)
        if obj.type=='LIGHT':
            obj.animation_data_clear();obj.hide_render=True
    for tag,sx,sy in [('A',1,1),('B',-1,1),('C',-1,-1),('D',1,-1)]:
        lamp=sr.light.point('amber heat spill '+tag,(sx*37,14.2 if sy>0 else -30,-10.5 if sy>0 else -17.2),180,(1,.32,.08),.6)
        lamp.parent=root;lamp.data.use_shadow=False;lamp.data.volume_factor=0
        # Irradiance at the hull is power / distance squared. Carry the
        # original nozzle spill through the change in reconstruction scale.
        for field,coefficient,power in [('energy',180.,2),('shadow_soft_size',.6,1)]:
            driver=lamp.data.driver_add(field).driver
            var=driver.variables.new();var.name='rigscale';var.type='SINGLE_PROP'
            var.targets[0].id=root;var.targets[0].data_path='scale[0]'
            driver.expression=f'{coefficient}*(rigscale/{car_transform["scale"]})**{power}'
    # The source asset also contains matching anchor names in an unlinked library collection.
    for e in root.children_recursive:
        if e.name.startswith('anchor:') and '.' in e.name[-4:] and e.name[-3:].isdigit():
            src=bpy.data.objects.get(e.name[:-4])
            if src:src.name='source.'+src.name
            e.name=e.name[:-4]
    return root
hero=car()
def fit_stations():
    rings={}
    for name,var in (('pass','lattice'),('star','star')):
        st=DOC[name]['ring']
        obj=load_ring(var,'station.'+name,st['radius'],st['center'])
        set_matrix(obj,Matrix(st['rotation']));obj.parent=late if name=='star' else None
        if name=='star':
            for part in obj.children_recursive:
                if part.type=='MESH':fade_surface(part,1909,1924,entering=True)
        rings[name]=obj
    # These features have independently triangulated depths: the near sill stands forward of the outer rail.
    for name,features in [('pass',['rib','inner']),('star',['star_bridge','hub'])]:
        g=empty('fittings.'+name,late if name=='star' else None)
        r=DOC[name]['ring']['radius']; fp=1898 if name=='pass' else 1940
        for n in features:
            pp=DOC[name][n]
            if n=='inner':continue # inner arc already defines the library's lower sill
            add_mat_outline(name+'.'+n,pp,r*(.019 if n!='hub' else .027),EDGE,g)
        if name=='star':
            for part in g.children:
                fade_surface(part,1909,1924,entering=True)
    # Continue the crossing velocity of the near ring past the end of its independent solve.
    sc.frame_set(1923);fwd=cam.matrix_world.to_quaternion()@Vector((0,0,-1))
    crossing=empty('Near station assembly')
    for obj in (rings['pass'],bpy.data.objects['fittings.pass']):
        obj.parent=crossing
    key(crossing,'location',Vector((0,0,0)),1923)
    key(crossing,'location',-fwd*32,1934)
    return rings
rings=fit_stations()
def cage():
    g=empty('First guide cage');basis=rot(json.loads((SHOT/'sfm/keys_0.json').read_text())[49]['rot'])
    # Build the faceted mouths of the two docking hoods, with a return flange, sunken backing
    # and intermittent bright plated webs. The main arch supports them at a separate depth.
    for n,pp in DOC['cage'].items():
        pts=[Vector(p) for p in pp];side=n.startswith('bay')
        view=(Vector((0,0,0))-sum(pts,Vector())/len(pts)).normalized()
        d=(basis@Vector((0,0,-1)))* (2.4 if side else 4)
        if not side:
            # A smooth arc is sampled from the recovered chord depths; a single aperture track
            # off the mostly smooth metal can fall on a different z layer.
            cam_pos=Vector(next(k['loc'] for k in json.loads((SHOT/'sfm/keys_0.json').read_text()) if k['f']==1856))
            ds=sorted((p-cam_pos).length for p in pts);dd=ds[len(ds)//2]
            pts=[cam_pos+(p-cam_pos).normalized()*dd for p in pts]
        add_mat_outline(n+'.front',pts,.65 if side else .85,EDGE,g,'truss')
        add_mat_outline(n+'.back',[p+d for p in pts],.46 if side else .7,DARK,g,'truss')
        for i,(a,b) in enumerate(zip(pts,pts[1:])):
            if side:
                mesh=bpy.data.meshes.new(n+'.plating');mesh.from_pydata([a,b,b+d,a+d],[],[(0,1,2,3)]);mesh.materials.append(DARK)
                ob=bpy.data.objects.new(n+'.return',mesh);sc.collection.objects.link(ob);ob.parent=g
            for j in range(4):
                p0=a.lerp(b,j/4);p1=a.lerp(b,(j+1)/4)+d
                sr.geo.tube(n+'.web',p0,p1,.15 if side else .23,verts=6,mat=EDGE).parent=g
                sr.geo.tube(n+'.rivetbar',p0,p0+d,.17,verts=6,mat=DARK).parent=g
    # Set a second nested collar on the recovered opening, with its posts reaching up the tether.
    pp=[Vector(p) for p in DOC['cage']['arch']]
    c=sum(pp,Vector())/len(pp);c.z-=3
    col=load_ring('clamp','cage docking collar',18,tuple(c));col.parent=g
    sc.frame_set(1856);q=cam.matrix_world.to_quaternion()@rot((37,-7,20));col.rotation_mode='QUATERNION';col.rotation_quaternion=q
cage()
for name,items in {'cage':[('bay_right',2),('bay_left',2)],'pass':[('outer',6),('rib',0)],'star':[('outer',6),('star_bridge',0),('hub',1)]}.items():
    for n,i in items:
        e=empty('anchor:'+f'{name}.{n}.{i}',late if name=='star' else None);e.location=DOC[name][n][i]
if not BLOCK:
    exec(compile((SHOT/'effects.py').read_text(encoding='utf-8-sig'),str(SHOT/'effects.py'),'exec'))
    from shots.l2_ring_sep.crossing_yoke import add_crossing_yoke
    add_crossing_yoke(cam)
    fade_surface(bpy.data.objects['Port ring rim at crossing'],1912,1923,entering=True)
sc.frame_set(1758)
sr.scene.save(str(SHOT/'scene.blend'))



