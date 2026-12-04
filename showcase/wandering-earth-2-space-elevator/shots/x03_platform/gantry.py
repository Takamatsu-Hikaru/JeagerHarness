"""Register gantry hinge anchors and the apron light reflected onto the tower."""
import bpy
import sr


def attach_anchors(gantry_root):
    # The pale concrete and inspection door catch the sun. The dark machine
    # channels and folding booms receive the much weaker light reflected from the apron.
    names=("concrete","cabinet","rail","steel")
    groups={name:bpy.data.collections.new("X03 "+name+" light receivers") for name in names}
    for ob in gantry_root.children_recursive:
        if name := ob.get("x03_attachment"):
            sr.proj.anchor(name, ob)
        if ob.type not in {"MESH","CURVE"}:
            continue
        if ob.name.startswith(("R sunlit precast","R concrete side backing","R polished edge")):
            group="concrete"
        elif ob.name.startswith(("R inner rail face","R traced column nose")):
            group="rail"
        elif ob.name.startswith(("R service cabinet","R outboard door","R lower cover","R lock","R handle",
                                 "R hinge","R inspection","R fine stencil","R laurel","R panel screw")):
            group="cabinet"
        else:
            group="steel"
        groups[group].objects.link(ob)
    for group,power in [("concrete",30000),("cabinet",13800),("rail",80000),("steel",4300)]:
        light=sr.light.area("Apron bounce on gantry "+group,(24,-43,40),(46,-23,20),24,power,(1,.90,.71))
        light.light_linking.receiver_collection=groups[group]
    light=sr.light.area("Reflected light on the left recesses",(-32,-17,20),(-47,8,8),26,2500,(.85,.88,.78))
    light.light_linking.receiver_collection=groups["steel"]

def fit_jaws(gantry, car, guides, contact_frame):
    """The knuckles descend with the tower. Both shoes land on the receiver bands."""
    import math
    from mathutils import Vector
    sc = bpy.context.scene
    previous = sc.frame_current
    sc.frame_set(contact_frame)
    material = sr.mat.paint("Forged clamp fingers", (.077,.088,.079), rough=.63, wear=.48)
    hose_skin = sr.mat.paint("Woven hydraulic hose jackets", (.53,.53,.46), rough=.77, wear=.51)
    car_to_world = car.matrix_world.copy()
    pairs = []
    anchors = {o.get("x03_attachment"): o for o in gantry.children_recursive if o.get("x03_attachment")}
    for side,tag in [("L","A"),("R","B")]:
        wrist = anchors["arm_"+side+".claw"]
        upper = anchors["arm_"+side+".elbow"].parent
        joint = car_to_world.inverted() @ wrist.matrix_world.translation
        mouth = guides[tag].location.copy()
        sleeve = next(o for o in car.children if o.name.startswith("pod_sleeve_"+tag))
        lip_points = [sleeve.matrix_basis @ v.co - mouth for v in sleeve.data.vertices]
        radius = max(math.hypot(p.x,p.y) for p in lip_points if -.80 < p.z < -.18)
        angle = math.atan2(joint.y-mouth.y,joint.x-mouth.x)
        def around(r, a, dz):
            return mouth + Vector((r*math.cos(a),r*math.sin(a),dz))
        for sign in (-1,1):
            # Taper a square-section curved cheek down to the machined contact surface.
            points = [joint, around(radius+.40,angle+sign*.24,-.52),
                      around(radius+.16,angle+sign*.49,-.61),
                      around(radius+.10,angle+sign*.71,-.62)]
            verts = []
            for i,centre in enumerate(points):
                tangent = points[min(i+1,3)]-points[max(0,i-1)]
                lateral = Vector((-tangent.y,tangent.x,0)).normalized()
                thick = (.43,.42,.29,.14)[i]
                for dy,dz in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                    verts.append(car_to_world @ (centre+lateral*dy*thick+Vector((0,0,dz*(thick+.06)))))
            faces = [(3,2,1,0),(12,13,14,15)]
            faces += [(4*j+i,4*j+(i+1)%4,4*(j+1)+(i+1)%4,4*(j+1)+i)
                      for j in range(3) for i in range(4)]
            name = side+" sleeve gripping finger "+str(sign)
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(verts,[],faces)
            mesh.materials.append(material)
            mesh.update()
            obj = bpy.data.objects.new(name,mesh)
            sc.collection.objects.link(obj)
            obj.parent = wrist.parent
            obj.matrix_parent_inverse = wrist.parent.matrix_world.inverted()
            pairs.append((obj, sleeve))
        # The heavy black return under each jack already follows the tracked sag.
        # These pale lines hang off the upper ram just before its wrist.
        mount = anchors["arm_"+side+".mount"]
        elbow = anchors["arm_"+side+".elbow"]
        for j in range(2):
            name = side+" pale hydraulic lead "+str(j+1)
            curve = bpy.data.curves.new(name,"CURVE")
            curve.dimensions = "3D"
            curve.bevel_depth = (.087,.061)[j]
            curve.bevel_resolution = 2
            spline = curve.splines.new("BEZIER")
            spline.bezier_points.add(3)
            for bp in spline.bezier_points:
                bp.handle_left_type=bp.handle_right_type="AUTO"
            start = mount.matrix_world.translation.lerp(elbow.matrix_world.translation,.58+j*.055)
            end = elbow.matrix_world.translation
            sag = Vector((0,-.40-.14*j,-.72-.29*j))
            for bp,frac,drop in zip(spline.bezier_points,(0,.25,.73,1),(.41,1.33,1.03,.21)):
                bp.co=start.lerp(end,frac)+sag*drop
            curve.materials.append(hose_skin)
            lead = bpy.data.objects.new(name,curve)
            sc.collection.objects.link(lead)
            lead.parent = upper
            lead.matrix_parent_inverse = upper.matrix_world.inverted()
        print(f"[x03] {side} gripping jaw at frame {contact_frame}, collar radius {radius:.2f} car m")
    # Evaluate the saved wrist motion against the real collar triangles at the two
    # open poses and the contact pose. This also catches an accidentally detached jaw.
    from mathutils.bvhtree import BVHTree
    def surfaces(obj):
        return BVHTree.FromPolygons([obj.matrix_world @ v.co for v in obj.data.vertices],
                                    [list(p.vertices) for p in obj.data.polygons])
    for frame in (255,271,contact_frame):
        sc.frame_set(frame)
        hits = [bool(surfaces(finger).overlap(surfaces(sleeve))) for finger,sleeve in pairs]
        print(f"[x03] frame {frame}, fingers touching L/L/R/R: {hits}")
    sc.frame_set(previous)
