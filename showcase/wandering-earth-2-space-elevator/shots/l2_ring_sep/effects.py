"""Station fittings and world-space effects for the first ring passage."""
from shots.l2_ring_sep.world_rails import build_world_fan, place_platform
fan=build_world_fan(cam)
# Metal highlights in the later unconnected scaffold rotate with respect to the car's sun.
sunfill=sr.light.sun('hard docking key',(38,-16,-30),3.8,(.80,.94,1),angle_deg=.75)
sc.frame_set(1867)
sunfill.rotation_euler=(cam.matrix_world.to_quaternion() @ sunfill.rotation_euler.to_quaternion()).to_euler()
for f,p in [(1758,0),(1822,0),(1830,.38),(1848,.54),(1979,.54)]:
    key(sunfill.data,'energy',p,f)
for suffix,intensity in [('ring_teal_casting',.055),('ring_backplate',.06),('ring_panel',.09),('ring_recess',.035),('ring_polished_edge',.12)]:
    m=bpy.data.materials.get(suffix)
    if not m:continue
    bs=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if bs:
        bs.inputs['Emission Color'].default_value=(.10,.14,.13,1)
        bs.inputs['Emission Strength'].default_value=intensity
# Early foreground docking arms recede on opposite sides of the vehicle.
for i,(x,y,roll) in enumerate([(57,173,-32),(1160,282,25)]):
    g=empty('platform flyby '+str(i))
    dep=84;g.scale=(2.8,2.8,2.8);g.rotation_euler=(.10,.08,math.radians(roll))
    for j in range(6):
        part=sr.kit.hull_block((.62,1.25,.85),seed=8+j,name=f'platform cheek {i}-{j}',loc=((j-2.5)*.58,0,0),markings=False)
        part.parent=g
        for slot in part.material_slots:
            if slot.material and i==1:slot.material=DARK
    for j in (0,2,3,5):
        stripe=sr.geo.box('brushed canopy stiffener',(.13,1.28,.93),loc=((j-2.5)*.58,-.02,0),rot=(0,0,0),bevel=.025,mat=sr.mat.paint('canopy ivory',(.70,.73,.67),rough=.37))
        stripe.parent=g
    place_platform(cam,g,i)
# Deep axial station masts come forward through the side hoods. Their mounts are
# derived from each triangulated rim sector rather than evenly spaced uprights.
g=empty('service rack frame')
for name in ('bay_left','bay_right'):
    hood=[Vector(v) for v in DOC['cage'][name]]
    centre=sum(hood,Vector())/len(hood)
    target=Vector(DOC['pass']['ring']['center'])
    end=centre.lerp(target,.73)
    for j in range(3):
        a=centre.lerp(hood[j],.50); b=end+Vector((0,0,j*.44))
        sr.kit.truss_beam(a,b,1.0 if j!=1 else 1.9,seed=17+j,name='heavy capture girder').parent=g
        sr.kit.hull_block((2.0,1.5,1.7),seed=j+9,loc=a,name='docking shoe',markings=False).parent=g
# Three nested apertures of the first station. 1856 shows doorways on either
# side between the collars and a pair of rails ascending behind the right hood.
sc.frame_set(1856);cw=cam.matrix_world.copy(); cq=cw.to_quaternion()
def pos(x,y,d):return cw@pix((x,y),d)
collars=[]
for j,(x,y,r,d,tilt) in enumerate([(645,358,345,222,21),(638,159,277,243,38),(638,28,211,267,51)]):
    p=pos(x,y,d);radius=r*d/FPS_LENS
    obj=load_ring('lattice',f'cage aperture {j}',radius,tuple(p))
    qq=cq@rot((tilt,-8,7+17*j))
    obj.rotation_mode='QUATERNION';obj.rotation_quaternion=qq;obj.parent=g;collars.append((p,radius,qq))
for j in range(2):
    for i in (0,1,2,4,5,6,7,8,10,11):
        angle=i*math.tau/12+.13; uv=Vector((math.cos(angle),math.sin(angle),0))
        a,r,q=collars[j];b,rr,qq=collars[j+1]
        p0=a+q@(uv*r); p1=b+qq@(uv*rr)
        sr.kit.truss_beam(p0,p1,1.05 if i%3 else 1.58,seed=i,name='laced longitudinal mast').parent=g
        for v in (-.65,.65):
            offset=cq@Vector((v,0,0))
            sr.geo.tube('running pipe',p0+offset,p1+offset,.15,verts=8,mat=EDGE).parent=g
        if i%2==0:
            sr.kit.hull_block((1.5,1.25,2.7),seed=i,loc=p0,markings=False,name='rim yoke').parent=g
from shots.l2_ring_sep.flight import build_flight
from shots.l2_ring_sep.world_fire import add_world_fire
build_flight(sc,cam,hero)
add_world_fire(cam,rings,SHOT)

# Near-face service trench. The 1898 lower lip sits several beam depths in front
# of the back flange; intermittent clamp shoulders cover alternate open bays.
def close_ring():
    root=rings['pass']
    def local(a,r,z):return Vector((r*math.cos(a),r*math.sin(a),z))
    sill=sr.mat.paint('charcoal segmented sill',(.115,.130,.122),rough=.42,wear=.55)
    glint=sr.mat.paint('ground steel flange',(.48,.52,.49),rough=.28,wear=.38)
    rng=random.Random(1998)
    for i in range(18):
        a=math.tau*i/18+.09;span=math.tau/18*.89
        segments=5;v=[];faces=[]
        for j in range(segments+1):
            t=a+j*span/segments
            v.extend([local(t,r,z) for r,z in [(27.5,-1.6),(30.55,-1.6),(31.1,2.1),(29.2,3.75),(27.5,2.5)]])
        for j in range(segments):
            for k in range(5):
                q=j*5;h=(k+1)%5;faces.append((q+k,q+5+k,q+5+h,q+h))
        me=bpy.data.meshes.new('cast radial segment');me.from_pydata(v,[],faces);me.materials.append(sill)
        o=bpy.data.objects.new('forward sill segment',me);sc.collection.objects.link(o);o.parent=root
        for rr,zz in [(27.6,2.53),(30.4,-1.64)]:
            pts=[local(a+span*j/4,rr,zz) for j in range(5)]
            add_mat_outline('worn sill arris',pts,.095,glint,root)
        if i%3:
            c=local(a+span*.22,30.2,3.0); part=sr.kit.hull_block((2.6,2.1,1.5),seed=i+21,loc=c,name='sill latch',markings=False)
            part.parent=root;part.rotation_euler.z=a
        for delta in [0.05,.16]:
            end=local(a+delta,39.4,.2); tip=local(a+delta+.065,30,3.7)
            o=sr.geo.tube('surface return pipe',tip,end,.19,verts=8,mat=glint);o.parent=root
        if i%4==0:
            for sign in [-1,1]:
                sr.geo.tube('clamp jaw tie',local(a+sign*.014,34,3.9),local(a+sign*.019,39,.3),.48,verts=5,mat=sill).parent=root
close_ring()

def rake_near_ring():
    # Polished edges catch the station's silver fill as it crosses the lens.
    # Each copy is assigned on the near instance, sparing the other collars.
    sc.frame_set(1898)
    direction=cam.matrix_world.to_quaternion()@Vector((-.65,.55,.48)).normalized()
    polished={}
    for obj in list(rings['pass'].children)+list(bpy.data.objects['fittings.pass'].children):
        edge=obj.name.startswith(('Outer_Warren_web','Outer_silver_lip','Inside_flange','Bridge_pairs',
                                  'worn sill arris','surface return pipe','pass.rib'))
        chamfer=obj.name.startswith(('Outer_interruptible_flange','Guide_sill','Rear_sill'))
        if not edge and not chamfer:continue
        for i,slot in enumerate(obj.material_slots):
            base=slot.material
            if not base or (chamfer and i!=1):continue
            if base not in polished:
                mat=base.copy();mat.name='L2 raked silver '+base.name
                tree=mat.node_tree;nodes=tree.nodes;link=tree.links.new
                out=next(n for n in nodes if n.type=='OUTPUT_MATERIAL'); original=out.inputs['Surface'].links[0].from_socket
                geom=nodes.new('ShaderNodeNewGeometry')
                dot=nodes.new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT'
                link(geom.outputs['Normal'],dot.inputs[0]);dot.inputs[1].default_value=direction
                ramp=nodes.new('ShaderNodeMapRange');ramp.interpolation_type='SMOOTHERSTEP'
                link(dot.outputs['Value'],ramp.inputs['Value']);ramp.inputs['From Min'].default_value=.12;ramp.inputs['From Max'].default_value=.80
                noise=nodes.new('ShaderNodeTexNoise');link(geom.outputs['Position'],noise.inputs['Vector']);noise.inputs['Scale'].default_value=.49;noise.inputs['Detail'].default_value=3.4
                worn=nodes.new('ShaderNodeMapRange');link(noise.outputs['Fac'],worn.inputs['Value']);worn.inputs['From Min'].default_value=.32;worn.inputs['From Max'].default_value=.69;worn.inputs['To Min'].default_value=.12
                mask=nodes.new('ShaderNodeMath');mask.operation='MULTIPLY';link(worn.outputs[0],mask.inputs[0]);link(ramp.outputs[0],mask.inputs[1])
                amount=nodes.new('ShaderNodeMath');amount.operation='MULTIPLY';link(mask.outputs[0],amount.inputs[0]);strength=amount.inputs[1]
                for frame,value in ((1879,0),(1885,.62),(1904,.62),(1918,.28),(1924,0)):
                    strength.default_value=value;strength.keyframe_insert('default_value',frame=frame)
                sheen=nodes.new('ShaderNodeEmission');sheen.inputs[0].default_value=(1,.90,.98,1);link(amount.outputs[0],sheen.inputs[1])
                add=nodes.new('ShaderNodeAddShader');link(original,add.inputs[0]);link(sheen.outputs[0],add.inputs[1]);link(add.outputs[0],out.inputs['Surface'])
                polished[base]=mat
            slot.link='OBJECT';slot.material=polished[base]
rake_near_ring()
# Wide embossed plates fold into each angular hood behind its outer box section.
sc.frame_set(1856); cw=cam.matrix_world.copy(); cq=cw.to_quaternion()
hoods=empty('armoured docking cheeks')
for q,(name,sign) in enumerate([('bay_right',-1),('bay_left',1)]):
    pts=[Vector(v) for v in DOC['cage'][name]]
    inset=cq@Vector((sign*1.75,-1.3,-2.4))
    for i,(a,b) in enumerate(zip(pts,pts[1:])):
        diff=b-a
        p=[a,b,b+inset,a+inset]
        thickness=cq@Vector((0,-.20,-1.5))
        me=bpy.data.meshes.new('folded slab');me.from_pydata(p+[v+thickness for v in p],[],[(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)])
        me.materials.append(sr.mat.paint('teal hood armour',(.095,.113,.102),rough=.38,wear=.67));o=bpy.data.objects.new('hood return panel',me);sc.collection.objects.link(o);o.parent=hoods
        add_mat_outline('lip',[p[2],p[3]],.25,EDGE,hoods)
        for j in range(3):
            part=sr.kit.hull_block((1.2,2.9,1.4),seed=9+i+j,loc=a.lerp(b,(j+.5)/3)+inset*.72,markings=False,name='capture clamp');part.parent=hoods
# The bright sky-edge mark belongs to a real outer-flange vertex. Choose its
# closest match across the observation frames and parent each marker to that mesh.
import numpy as np
lines=json.loads((SHOT/'LINES.json').read_text())['frames']
for name,part,stem in [('pass','outer.6','Outer_interruptible_flange'),('star','outer.6','Star_rim_footplate')]:
    marker=bpy.data.objects['anchor:'+name+'.'+part]
    rim=next(o for o in rings[name].children if o.name.startswith(stem))
    xyz=np.array([v.co[:] for v in rim.data.vertices])
    pts=np.c_[xyz,np.ones(len(xyz))]
    obs=[(int(f),s['anchors'][name+'.'+part]) for f,s in lines.items() if name+'.'+part in s['anchors']]
    err=np.zeros(len(pts))
    for f,uv in obs:
        sc.frame_set(f)
        pc=pts@np.array(cam.matrix_world.inverted()@rim.matrix_world).T
        proj=pc[:,:2]/-pc[:,2,None]*[FPS_LENS,-FPS_LENS]+[640,282]
        err+=np.linalg.norm(proj-np.array(uv),axis=1)**2
    marker.parent=rim;marker.location=xyz[np.argmin(err)]
# Attach the independent bridge/hood endpoints to the pieces they position.
for name,feature,i,objname in [('pass','rib',0,'pass.rib.0'),('star','hub',1,'star.hub.0'),('star','star_bridge',0,'star.star_bridge.0'),('cage','bay_right',2,'bay_right.front.1'),('cage','bay_left',2,'bay_left.front.1')]:
    sc.frame_set(1940 if name=='star' else 1898 if name=='pass' else 1856)
    mark=bpy.data.objects['anchor:'+name+'.'+feature+'.'+str(i)];world=mark.matrix_world.copy()
    mesh=bpy.data.objects.get(objname)
    if mesh:
        mark.parent=mesh;mark.matrix_parent_inverse=mesh.matrix_world.inverted();mark.matrix_basis=world

# The early solve is car-relative. Continue the service frame's crossing in
# that coordinate system with all three pieces bolted to one carriage.
sc.frame_set(1870)
guide=empty('Docking cage assembly')
for part in (bpy.data.objects['First guide cage'], g, hoods):
    part.parent=guide
down=cam.matrix_world.to_quaternion()@Vector((.04,-1.,.12)).normalized()
for frame,travel in [(1856,0.),(1862,2.),(1870,10.),(1880,22.),(1900,63.),(1923,117.)]:
    key(guide,'location',down*travel,frame)
