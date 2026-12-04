"""L3 second guide-ring pass. Rebuild through tools/bl.sh."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import bpy
import json
import math
from pathlib import Path
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from assets.ring.parts import load_ring
from tools.sfm_scaffold import load

D=Path(__file__).resolve().parent
layout=json.loads((D/'layout_r2.json').read_text())
sc=sr.scene.reset("l3_ring2")
cam,cloud=load("l3_ring2")
registered = json.loads((D/'camera_fix.json').read_text())
sr.cam.set_keys(cam,registered['camera'])
sc.eevee.use_raytracing=True
sr.look.space(sc,(-132,30,41),key=6.5,fill=.06,rim=.34,grade_strength=.66,exposure=-.15,glow=.36,grain=.014)
sr.fx.stars(sc,.42,17)
sc.eevee.use_volume_custom_range=True
sc.eevee.volumetric_start=.06
sc.eevee.volumetric_end=100

def station(kind):
    root=load_ring(kind,'Guide_'+kind,40)
    m=Matrix(layout[kind])
    if kind=='star':
        # Turn over the bilateral web so its spindle and roller rims face camera.
        m=m@Matrix.Diagonal((1,1,-2.15,1))
    if kind=='clamp':
        m=m@Matrix.Diagonal((-1,1,1,1))
    dark=sr.mat.paint('Dark service sill',(.015,.024,.020),rough=.66,wear=.58)
    recess=sr.mat.hull_grey('Recess in dark service sill',value=.018,wear=.59)
    if kind=='star':
        def attach(obj,mat):
            obj.parent=root
            for slot in obj.material_slots:slot.material=mat
        silver=sr.mat.paint('Scuffed star bearing edge',(.49,.49,.43),rough=.34,wear=.45)
        iron=sr.mat.hull_grey('Steel web backing',value=.13,wear=.4)
        bright_skin=sr.mat.paint('Raked girder flanges',(.31,.33,.29),rough=.33,wear=.32)
        back=sr.kit.ring_truss(39,2.5,31,segments=48,loc=(0,0,6.1),name='Rear twin chord')
        attach(back,bright_skin)
        attach(sr.kit.module_cyl(5.0,8.2,18,loc=(0,0,-4.0),name='Hanging station spindle'),iron)
        for j in range(3):
            a=2*math.pi*j/3
            for t in [-2.6,2.6]:
                c=Vector((40*math.cos(a)-t*math.sin(a),40*math.sin(a)+t*math.cos(a),1.6))
                attach(sr.kit.module_cyl(3.12,9.5,4+j,loc=c,name='Ribbed double roller'),iron)
                for h in [-3.1,2.4]:
                    attach(sr.geo.cyl('Light roller bearing band',3.24,.74,c+Vector((0,0,h)),(0,0,0),verts=24,mat=silver),silver)
        for ob in root.children:
            if 'Triangle_girder' in ob.name or 'Star_outer_lattice' in ob.name:
                for slot in ob.material_slots:
                    slot.link='OBJECT';slot.material=bright_skin
    for ob in root.children:
        ob.matrix_parent_inverse=m
        if kind=='clamp':
            for slot in ob.material_slots:
                if slot.material and slot.material.name in ('ring_teal_casting','ring_backplate'):
                    replacement=dark if slot.material.name=='ring_teal_casting' else recess
                    slot.link='OBJECT'
                    slot.material=replacement
    bpy.context.view_layer.update()
    # Snap to the built hardware; held-out residuals include asset shape error.
    trees=[]
    for ob in root.children:
        if ob.type=='MESH':
            mw=ob.matrix_world
            trees.append(BVHTree.FromPolygons([mw@v.co for v in ob.data.vertices],[p.vertices[:] for p in ob.data.polygons]))
    for name,xyz in layout['points'].items():
        if name.startswith(kind+'.') and name not in ('clamp.right_jaw','clamp.lower_yoke'):
            nearest=min((tree.find_nearest(Vector(xyz)) for tree in trees),key=lambda h:h[3])
            sr.proj.anchor(name, nearest[0], parent=root)
    return root

star=station('star')
star.matrix_world = Matrix(registered['early_matrix']) @ star.matrix_world
clamp=station('clamp')
clamp.matrix_world = Matrix(registered['clamp_matrix']) @ clamp.matrix_world
bpy.context.view_layer.update()
# The two triangulated stations stay fixed as the camera flies between them.
# Fit the aft bearing independently to its centre and radius
# across the approach and exit. Its shaft and struts share the bearing transform.
bearing_centre = (-2.143, -7.097, 82.621)
bearing_radius = 9.32
inner = load_ring('lattice', 'Upper guide bearing', bearing_radius, loc=bearing_centre)
bpy.context.view_layer.update()
skin=sr.mat.paint('Deep bearing metal',(.029,.041,.038),rough=.50,wear=.5)
for ob in inner.children:
    for slot in ob.material_slots:
        if slot.material and slot.material.name!='ring_polished_edge':
            slot.link='OBJECT';slot.material=skin
for k in range(18):
    a=2*math.pi*k/18
    c, s = math.cos(a), math.sin(a)
    obj = sr.geo.tube('Far axial stanchion', (39.4*c, 39.4*s, -12),
                      (46.5*c, 46.5*s, 77), .51, verts=6, mat=skin)
    obj.parent = inner
# The close docking hardware is wider and deeper on the filmed side.
# Build its cut-out face, welded return and paired inclined brackets at the
# depth measured from the travelling mark, in the orientation of its trace.
jaw_iron=sr.mat.paint('Cast yoke face',(.012,.022,.020),rough=.59,wear=.55)
jaw_dark=bpy.data.materials.new('Shadowed port jaw');jaw_dark.use_nodes=True
surf=jaw_dark.node_tree.nodes.get('Principled BSDF')
surf.inputs['Base Color'].default_value=(.007,.013,.011,1)
surf.inputs['Roughness'].default_value=.70;surf.inputs['Specular IOR Level'].default_value=.17
jaw_trim=sr.mat.paint('Yoke machined lip',(.16,.20,.18),rough=.35,wear=.42)
def yoke(name,frame,outline,origin,depth,thick):
    # Front and back have matching steps, with separate bright inset strips.
    front=[sr.proj.unproject(cam,frame,xy,depth) for xy in outline]
    normal=cam.matrix_world.to_quaternion()@Vector((0,0,-thick))
    verts=front+[v+normal for v in front];n=len(front)
    faces=[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.materials.append(jaw_dark if name.startswith('Left') else jaw_iron)
    ob=bpy.data.objects.new(name,mesh);sc.collection.objects.link(ob);ob.parent=clamp
    ob.matrix_parent_inverse=clamp.matrix_world.inverted()
    for idx in (0,1,n-2):
        edge=sr.geo.tube(name+' rim',front[idx],front[(idx+1)%n],.0055*thick*10,verts=6,mat=jaw_iron if name.startswith('Left') else jaw_trim)
        edge.parent=clamp
        edge.matrix_parent_inverse=clamp.matrix_world.inverted()
    if origin:sr.proj.anchor('clamp.'+origin,front[0],parent=ob)
    return front
for nm,f in [('right_jaw',2115),('lower_yoke',2085)]:
    observed=Matrix(registered['clamp_matrix']) @ Vector(layout['points']['clamp.'+nm])
    depth=sr.proj.project(cam,f,observed)[2]
    if nm=='right_jaw':
        shape=[(1009,200),(1019,194),(1052,197),(1060,211),(1062,299),(1054,319),(1023,329),(1011,308)]
        yoke('Right facing docking shoe',f,shape,nm,depth,.38)
        yoke('Right shoe return',f,[(1055,275),(1080,259),(1104,278),(1131,300),(1150,315),(1143,328),(1107,320),(1060,319)],None,depth+.28,.23)
        yoke('Left passing dock',f,[(-22,99),(41,120),(94,174),(121,242),(109,276),(67,254),(47,202),(-15,182)],None,depth+.45,.65)
        yoke('Left outer support',f,[(40,135),(74,163),(143,254),(169,286),(156,302),(122,276),(80,229),(39,193)],None,depth+.44,.70)
        yoke('Left lower jaw',f,[(-12,351),(49,327),(97,358),(79,390),(33,427),(-30,458)],None,depth+.36,.68)
    else:
        shape=[(677,240),(672,224),(670,208),(680,206),(689,222),(693,249),(682,260),(675,254)]
        yoke('Lower cradle left cheek',f,shape,nm,depth,.56)
        yoke('Lower cradle right cheek',f,[(696,241),(685,210),(696,204),(710,216),(716,246),(707,254),(703,258)],None,depth+.02,.54)
        for q in [[(675,216),(699,212),(701,217),(678,222)],[(680,249),(708,243),(711,249),(681,257)]]:
            yoke('Cradle transverse strap',f,q,None,depth-.06,.29)
bpy.context.view_layer.update()
from shots.l3_ring2.car_fix import build_car
from shots.l3_ring2.cables_fix import build_cables
from shots.l3_ring2.moving_r2 import effects

build_cables(cam)
build_car(cam)
effects(cam)
# Add the photographed shadow pedestal and transient veiling glare after the grade.
tree=sc.node_tree
out=next(n for n in tree.nodes if n.type=='COMPOSITE')
old=out.inputs['Image'].links[0].from_socket
lift=tree.nodes.new('CompositorNodeMixRGB');lift.blend_type='ADD'
lift.label='Shadow pedestal and flash veil';lift.inputs[0].default_value=1
tree.links.new(old,lift.inputs[1]);tree.links.new(lift.outputs[0],out.inputs['Image'])
for f,r,g,b in [(1979,.001,.0022,.0006),(1980,.0017,.0024,.0006),
                (1983,.008,.005,.0008),(1985,.024,.011,.0012),
                (1986,.032,.015,.0015),(1988,.009,.005,.0007),
                (1991,.0005,.0015,.0006),(2129,.0005,.0015,.0006)]:
    lift.inputs[2].default_value=(r,g,b,1);lift.inputs[2].keyframe_insert('default_value',frame=f)
sc.frame_set(2005)
sr.scene.save(D/'scene.blend')
