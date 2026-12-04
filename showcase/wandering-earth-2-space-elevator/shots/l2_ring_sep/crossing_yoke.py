"""Foreground clamp legs. The two traced ends of each leg give its change of
angle and scale as the lens crosses the service frame between 1916 and 1929."""
import math
import bpy
import sr
import numpy as np
from mathutils import Matrix, Vector
from shots.l2_ring_sep.world_rails import FOCAL, POSES, fit_point, ray, sample_camera

# Image coordinates of root and tip. Outside-frame tips continue the visible edge.
LEGS = {
    "Port capture shoe": [
        (1904,677,165,704,273),(1910,660,151,707,348),(1916,631,151,716,391),
        (1918,613,159,709,440),(1920,595,168,695,467),(1922,569,179,684,506),
        (1924,520,198,645,574),(1926,454,208,608,664),(1928,311,247,492,786),
        (1930,-141,257,30,832),(1932,-670,350,-402,1200)],
    "Starboard capture shoe": [
        (1904,821,106,833,178),(1910,808,87,847,201),(1916,823,53,903,222),
        (1918,825,40,918,225),(1920,836,32,936,232),(1922,856,24,963,252),
        (1924,882,15,1008,284),(1926,923,-10,1084,324),(1928,1007,-56,1238,367),
        (1930,1370,-86,1650,402),(1932,1900,-136,2350,690)],
}


def _plate(name, outline, face, edge, height):
    verts=[(x,y,z) for z in (0,height) for x,y in outline]
    n=len(outline)
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(face)
    mesh.materials.append(edge)
    for p in list(mesh.polygons)[2:]:
        p.material_index=1
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _finish(name,rgb,wear=.5):
    m=sr.mat.paint(name,rgb,rough=.48,wear=wear)
    bs=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    bs.inputs["Metallic"].default_value=.36
    bs.inputs["Emission Color"].default_value=(*rgb,1)
    bs.inputs["Emission Strength"].default_value=.42
    return m


def _mount(obj, station, frame):
    # All fittings share the ring crossing velocity at the model join.
    bpy.context.scene.frame_set(frame)
    world = obj.matrix_world.copy()
    obj.parent = station
    obj.matrix_parent_inverse = station.matrix_world.inverted()
    obj.matrix_basis = world


def _passing_chord(cam, station, face, edge, side):
    # The curved lip and its second chord belong to the near ring. Use its
    # measured spacing at 1924 and the triangulated yoke's world depth.
    frame = 1924
    bpy.context.scene.frame_set(frame)
    cam_loc, orientation = POSES[frame]
    depth = -(station.matrix_world.translation - Vector(cam_loc)).dot(Vector(orientation[:,2]))
    depth = max(4., depth)
    verts, faces, slots = [], [], []
    def point(x,t,offset,back):
        u=x/400.
        y=465-307*u+133*u*(u-1)/2 + 91*t + offset
        return cam_loc + ray(frame,(x,y)) * (depth+back)
    def section(x0,x1,t0,t1,width,height,idx):
        start=len(verts)
        for x,t in ((x0,t0),(x1,t1)):
            for dy,dz in ((-width,0),(width,0),(width,height),(-width,height)):
                verts.append(point(x,t,dy,dz))
        faces.extend((start+a,start+b,start+c,start+d)
                     for a,b,c,d in ((0,1,5,4),(1,2,6,5),(2,3,7,6),
                                      (3,0,4,7),(3,2,1,0),(4,5,6,7)))
        slots.extend([idx]*6)
    for bay in range(20):
        x=-240+bay*84.
        section(x,x+84,0.,0.,7.2,.045,0)
        section(x,x+83,-.085,-.085,1.7,.012,1)
        section(x,x+84,1.,1.,4.5,.04,0)
        section(x,x+82,1.045,1.045,1.4,.012,2)
        section(x+6,x+17,0.,1.,1.7,.02,2)
        section(x+12,x+82,1.,0.,1.4,.02,2)
    mesh=bpy.data.meshes.new('Cast lip and open rim web')
    mesh.from_pydata(verts,[],faces)
    for mat in (face,edge,side): mesh.materials.append(mat)
    for poly,i in zip(mesh.polygons,slots): poly.material_index=i
    obj=bpy.data.objects.new('Port ring rim at crossing',mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    _mount(obj,station,frame)


def add_crossing_yoke(cam):
    scene=bpy.context.scene
    station=bpy.data.objects["station.pass"]
    sample_camera(cam, {1924,1918} | {row[0] for leg in LEGS.values() for row in leg})
    face=_finish("Clamp slate enamel",(.064,.091,.091))
    side=_finish("Clamp recessed paint",(.024,.036,.036))
    lip=_finish("Clamp zinc edge",(.18,.22,.216))
    rim=_finish("Clamp mounting pad",(.10,.13,.12))
    _passing_chord(cam,station,face,rim,side)
    for i,(name,tracked) in enumerate(LEGS.items()):
        group=bpy.data.objects.new(name,None)
        scene.collection.objects.link(group)
        def part(obj):
            obj.parent=group
            return obj
        # Port and starboard faces are mirror handed. Local X runs down the shoe.
        sign=1 if i==0 else -1
        def plate(label,outline,front,height=.025,under=.0):
            ob=part(_plate(name+" "+label,[(x,sign*y) for x,y in outline],front,side,height))
            ob.location.z=under
            return ob
        profile=[(-.045,-.055),(.015,-.124),(.20,-.115),(.43,-.096),
                 (.72,-.078),(.79,-.112),(.98,-.105),(1.045,-.025),
                 (.976,.069),(.72,.08),(.56,.10),(.28,.107),(.035,.089)]
        plate("recessed spine",profile,side,.041)
        for j,(start,end,w) in enumerate(((.018,.265,.106),(.275,.535,.09),(.55,.759,.073),(.80,.966,.089))):
            plate("folded face "+str(j),[(start,-w),(end,-w*.77),(end+.004,w*.67),
                  (start+.024,w*.84),(start,w*.63)],face,.019,.040)
            plate("turned edge "+str(j),[(start+.019,w*.84),(end,w*.67),
                  (end,w*.74),(start+.019,w*.94)],rim,.011,.042)
        # Asymmetric service cheek, exposed piston, pivot pin and backing clevis.
        plate("chamfered joint",[(.74,-.11),(.86,-.168),(1.02,-.152),(1.069,-.05),
              (1.04,.038),(.99,.077),(.84,.069)],side,.045,.039)
        plate("bearing cap",[(.86,-.128),(.97,-.135),(1.02,-.073),(.985,-.012),
              (.865,-.016),(.83,-.069)],rim,.018,.083)
        for j in range(5):
            x=.12+j*.14
            part(sr.geo.cyl(name+" rivet",.0075,.012,(x,sign*.061,.063),verts=8,mat=lip))
        part(sr.geo.tube(name+" return pipe",(.04,sign*.111,.055),(.76,sign*.088,.06),
                         .0065,verts=8,mat=rim))
        part(sr.geo.tube(name+" ram",(.71,-sign*.114,.070),(.94,-sign*.142,.080),
                         .014,verts=12,mat=lip))
        if i==1:
            # Frame and paired rollers behind the starboard yoke. Their long negative-Y
            # offset puts the cut-out machinery bay beyond the outside of the brace.
            for j in range(2):
                ob=part(sr.kit.module_cyl(.102,.36,seed=48+j,name="Service hood roller"))
                ob.rotation_euler=(math.pi/2,0,0)
                ob.location=(.78+j*.24,1.02,-.16)
            for x in (.50,1.12):
                part(sr.geo.tube("Headstock transverse foot",(x,.20,-.25),(x,1.48,-.25),
                                 .045,verts=6,mat=side))
            for y in (.85,1.38):
                part(sr.geo.tube("Angular service hood",(.5,y,-.25),(.37,y+.12,.055),
                                 .044,verts=6,mat=rim))
                part(sr.geo.tube("Hood upper rail",(.37,y+.12,.055),(1.12,y,-.085),
                                 .039,verts=6,mat=side))
        # Rays through the two ends constrain the rigid bracket independently.
        # Use the pre-crossing views, where both features are still visible and
        # the SfM coordinates and the near ring share a stationary frame.
        observations=[row for row in tracked if 1910<=row[0]<=1922]
        root=fit_point([(f,(x,y)) for f,x,y,_,_ in observations])
        tip=fit_point([(f,(x,y)) for f,_,_,x,y in observations])
        span=np.linalg.norm(tip-root)
        axis=(tip-root)/span
        camera_point,rotation=POSES[1918]
        facing=camera_point-root
        facing-=axis*(axis@facing)
        facing/=np.linalg.norm(facing)
        lateral=np.cross(facing,axis)
        depth=-np.dot(root-camera_point,rotation[:,2])
        f,ax,ay,bx,by=next(row for row in tracked if row[0]==1918)
        breadth=math.hypot(ax-bx,ay-by)*depth/FOCAL
        group.location=root
        group.rotation_mode='QUATERNION'
        group.rotation_quaternion=Matrix(np.stack([axis,lateral,facing],axis=1).tolist()).to_quaternion()
        group.scale=(span,breadth,breadth)
        bpy.context.view_layer.update()
        _mount(group,station,1918)
