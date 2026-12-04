"""A rigid elevator on four continuous world-space guide strands."""
import json
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
import sr

D = Path(__file__).resolve().parent
FLAME_LENGTH, FLAME_RADIUS = .99, .142
TRAIL_LENGTH, TRAIL_RADIUS = 76., .42


def sleeve_strands(route, root, scale):
    """Sweep a stationary guide through each built sleeve's full trajectory."""
    layer = bpy.context.view_layer
    layer.update()
    local = root.matrix_world.inverted()
    guides = [local @ ob.matrix_world.translation for ob in root.children_recursive
              if ob.type == 'EMPTY' and ob.name.split('.')[0] in ('guide_A','guide_B','guide_C','guide_D')]
    finish = sr.mat.metal_dark('Temper steel inside elevator guides', rough=.62)
    for guide in guides:
        offset = Vector(tuple(a*b for a,b in zip(guide, scale)))
        coords = [Vector(row[1:4]) + Quaternion(row[4:]) @ offset for row in route]
        # Continue the line beyond both ends of the travel range.
        coords = [coords[0] - 80*(coords[1]-coords[0]).normalized(), *coords,
                  coords[-1] + 160*(coords[-1]-coords[-2]).normalized()]
        curve = bpy.data.curves.new('Continuous guide strand', 'CURVE')
        curve.dimensions = '3D'
        curve.resolution_u = 1
        curve.bevel_depth = .009
        curve.bevel_resolution = 1
        spline = curve.splines.new('POLY')
        spline.points.add(len(coords)-1)
        spline.points.foreach_set('co',[c for p in coords for c in (*p,1)])
        strand = bpy.data.objects.new('Elevator guide through sleeve',curve)
        bpy.context.scene.collection.objects.link(strand)
        curve.materials.append(finish)




def pod_shoulders(car):
    """The shoulder flares away from the central deck to each engine pair.
    The inboard casting and guide sleeve stay at the asset's surveyed position.
    """
    bpy.context.view_layer.update()
    car_inverse=car.matrix_world.inverted()
    shell=sr.mat.paint('Engine deck cast gunmetal',(.21,.23,.20),rough=.46,wear=.42)
    cut=sr.mat.paint('Worn engine deck bevel',(.52,.53,.45),rough=.34,wear=.37)
    # Cant and taper the outer bodywork in the variant mesh only. Both
    # booster objects and their eight surveyed socket empties remain rigid.
    for ob in list(car.children_recursive):
        if ob.type!='MESH' or not ob.name.startswith('pod_'):
            continue
        m=np.asarray(car_inverse @ ob.matrix_world)
        vertices=np.empty((len(ob.data.vertices),3),np.float32)
        ob.data.vertices.foreach_get('co',vertices.ravel())
        pts=vertices@m[:3,:3].T+m[:3,3]
        gain=np.clip((np.abs(pts[:,0])-29)/12,0,1)
        if gain.max()<.001:
            continue
        side=np.sign(pts[:,1])
        pts[:,1]=side*11.4+(pts[:,1]-side*11.4)*(1-.35*gain)+side*gain*2.5
        pts[:,2]=-5.7+(pts[:,2]+5.7)*(1-.37*gain)
        ob.data=ob.data.copy()
        restored=(pts-m[:3,3])@np.linalg.inv(m[:3,:3]).T
        ob.data.vertices.foreach_set('co',np.ascontiguousarray(restored,np.float32).ravel())
        ob.data.update()

    def casting(name,sx,sy,sections):
        # x, inner and outer Y, lowest Z. Adjacent inclined faces share their
        # edge exactly; the light catches the rounded top of the side flange.
        rings=[]
        for x,inner,outer,z in sections:
            bevel=min(.8,(outer-inner)*.25)
            rings.append([(sx*x,sy*y,h) for y,h in
                ((inner,z+1.5),(inner+bevel,z),(outer-bevel,z),
                 (outer,z+.9),(outer,z+2.5),(inner,z+2.5))])
        n=6
        faces=[tuple(reversed(range(n)))]
        for k in range(len(rings)-1):
            for j in range(n):
                j2=(j+1)%n
                faces.append((k*n+j,k*n+j2,(k+1)*n+j2,(k+1)*n+j))
        faces.append(tuple(range((len(rings)-1)*n,len(rings)*n)))
        if sx*sy<0:
            faces=[tuple(reversed(f)) for f in faces]
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata([p for ring in rings for p in ring],[],faces)
        mesh.materials.append(shell)
        mesh.materials.append(cut)
        for k in range(len(rings)-1):
            mesh.polygons[1+k*n+2].material_index=1
        ob=bpy.data.objects.new(name,mesh)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent=car

    for sx in (-1,1):
        for sy in (-1,1):
            casting('Engine shoulder gusset',sx,sy,[
                (17,5.8,14.4,-14.9),(21,5.9,14.0,-14.5),
                (25,6.2,12.9,-11.8),(29,7.0,13.5,-8.0),
                (32.4,7.6,14.7,-6.7)])
            # The cut-out in the fork exposes both real bell mouths. The two
            # tapering rails leave a bright canted edge above the warm openings.
            casting('Engine shoulder outer flange',sx,sy,[
                (30.3,12.8,14.2,-7.1),(33,13.2,15.0,-6.9),
                (39.7,14.0,17.9,-6.3),(43.0,15.8,18.4,-5.1)])
            casting('Engine shoulder inner flange',sx,sy,[
                (31.5,7.2,9.4,-6.9),(37,7.9,9.6,-6.7),
                (41.3,8.7,9.6,-5.8)])


def machinery_lips(car):
    # Octagonal casting hugging the lower machinery deck. Its shallow bevel
    # catches the raking key and gives the underbody a readable continuous edge.
    metal=sr.mat.paint('Scrubbed belly casting',(.22,.25,.23),rough=.41,wear=.36)
    lip=sr.mat.paint('Machined edge on the belly forging',(.48,.49,.43),rough=.34,wear=.31)
    outline=[(-17,-15),(17,-15),(24,-8),(24,8),(17,14),(-17,14),(-24,8),(-24,-8)]
    profiles=[(1,-13.9),(1,-16.2),(.975,-17),(.93,-17),(.93,-14.6)]
    verts=[(x*s,y*s,z) for s,z in profiles for x,y in outline]
    faces=[]
    for i in range(len(profiles)-1):
        for j in range(8):
            n=(j+1)%8
            faces.append((8*i+j,8*i+n,8*i+8+n,8*i+8+j))
    me=bpy.data.meshes.new('Beveled machinery perimeter')
    me.from_pydata(verts,[],faces)
    ob=bpy.data.objects.new('Octagonal lower deck rub rail',me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent=car
    me.materials.append(metal)
    me.materials.append(lip)
    for face in me.polygons:
        face.material_index=1 if 8<=face.index<16 else 0
    # Load-bearing transverse webs project below the main service module.
    for y in (-6.6,6.6):
        rib=sr.geo.box('Lower deck stiffener',(31,.58,.7),loc=(0,y,-22.5),bevel=.13,mat=metal)
        rib.parent=car

def car_lighting(body):
    # The broad existing keys light the approaching station. The carriage
    # travels through its shadow with a sunlit edge and scattered underside light.
    exclude = bpy.data.collections.new('Station key occluded at departing car')
    receive = bpy.data.collections.new('Departing car illuminated surfaces')
    for part in body.children_recursive:
        if part.type == 'MESH':
            exclude.objects.link(part)
            receive.objects.link(part)
    for entry in exclude.collection_objects:
        entry.light_linking.link_state = 'EXCLUDE'
    for name in ('look_sun','look_bounce','look_rim'):
        lamp = bpy.data.objects.get(name)
        if lamp:
            lamp.light_linking.receiver_collection = exclude
    graze = sr.light.sun('Guide aperture raking sunlight',(111,-21,4),4.45,(.89,.95,.92),1.3)
    bounce = sr.light.sun('Weak scattered underbody light',(147,12,136),.62,(.66,.79,.78),13)
    for lamp in (graze,bounce):
        lamp.light_linking.receiver_collection = receive


def build_car(cam):
    doc = json.loads((D/'car_route.json').read_text())
    dimensions, route = doc['scale'],doc['keys']
    car = sr.asset.load('car',name='Departing elevator')
    car.scale = dimensions
    sleeve_strands(route, car, dimensions)
    pod_shoulders(car)
    machinery_lips(car)
    car_lighting(car)
    car.rotation_mode='QUATERNION'
    for frame,x,y,z,w,qx,qy,qz in route:
        car.location=(x,y,z)
        car.rotation_quaternion=(w,qx,qy,qz)
        car.keyframe_insert('location',frame=int(frame))
        car.keyframe_insert('rotation_quaternion',frame=int(frame))
    # These samples come from a smooth 3-D spline. Interpolate between them
    # so the final shutter also sees the motion at fractional frames.
    for fc in car.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation='LINEAR'
    bells={ob.name.split('.')[0]:ob for ob in car.children_recursive if ob.name.startswith('nozzle_')}
    if len(bells)!=8:
        raise ValueError(f'Expected four paired nozzles, found {len(bells)}')
    # Use scene-space dimensions for the jets. Attachment is to the actual
    # nozzles instead of a separately keyed carrier or a screen-space origin.
    unscale=Matrix.Diagonal((*[1/v for v in dimensions],1))
    copper=sr.mat.emit("Heated copper bell seat",(1,.19,.034),2.5)
    for i,(name,bell) in enumerate(sorted(bells.items())):
        tip=sr.fx.plume(name+' exhaust',(0,0,0),(0,0,1),FLAME_LENGTH,FLAME_RADIUS,
                        (1,.31,.072),10.5,seed=31+i)
        tip.parent=bell
        tip.matrix_parent_inverse=unscale
        seat=sr.geo.ring(name+' incandescent bell lip',.123,.023,(0,0,.012),(0,0,0),segs=20,mat=copper)
        seat.parent=bell
        seat.matrix_parent_inverse=unscale
        for n in tip.data.materials[0].node_tree.nodes:
            if n.label=='Sheath to core':
                n.color_ramp.elements[-1].color=(1,.63,.32,1)
        for child in tip.children:
            if child.type=='LIGHT':
                child.data.use_shadow=False
                child.data.volume_factor=0
        if name.endswith('1'):
            # Two neighboring nozzles entrain one visible spreading wake.
            side=1 if name[-2] in 'AD' else -1
            wake=sr.fx.plume(name+' merged exhaust',(side*2.35*dimensions[0],0,.10),(0,0,1),
                             TRAIL_LENGTH,TRAIL_RADIUS,(1,.39,.13),0,seed=75+i,kind='trail')
            wake.parent=bell
            wake.matrix_parent_inverse=unscale
            nt=wake.data.materials[0].node_tree
            for node in nt.nodes:
                if node.label=='Turbulent streaks':
                    node.color_ramp.elements[0].color=(.59,.59,.59,1)
                    node.color_ramp.elements[-1].color=(.91,.91,.91,1)
                if node.label=='Wake dissipation':
                    node.color_ramp.elements[1].color=(.62,.62,.62,1)
                if node.type=='EMISSION' and not node.inputs['Color'].is_linked:
                    col=node.inputs['Color'].default_value
                    if col[0]<.8:
                        node.inputs['Color'].default_value=(.40,.46,.43,1)
            mix=next(n for n in nt.nodes if n.type=='MIX_SHADER')
            opacity=mix.inputs[0].links[0].from_socket
            scatter=nt.nodes.new('ShaderNodeMath')
            scatter.operation='MULTIPLY'
            scatter.inputs[1].default_value=.54
            nt.links.new(opacity,scatter.inputs[0])
            nt.links.new(scatter.outputs[0],mix.inputs[0])
    return car
