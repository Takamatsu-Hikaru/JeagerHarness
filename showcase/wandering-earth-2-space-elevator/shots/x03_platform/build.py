"""Build the offshore platform shot in its native camera-scaffold coordinates."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from tools.sfm_scaffold import load

SHOT = Path(__file__).resolve().parent
F0, F1, VIEW = 255, 293, 271
SUN_ROT, KEY, SKY = (46, 0, 132), 4.4, .70
FOG, HAZE_RGB = .00013, (.30, .48, .46)
EXPOSURE, GRAIN, VIGNETTE = -.03, .010, .12
# Centre pixels, view depths and full widths/heights at the construction frame.
# Inner banks occupy the space behind the sleeves; outer banks cross the piers.
BANKS = (
    ("west_back", 236, 400, 129, 369, 329, .29, 5),
    ("west_crown", 305, 337, 130, 172, 181, .21, 13),
    ("east_back", 941, 447, 116, 392, 406, .20, 29),
    ("east_wisp", 881, 335, 122, 150, 171, .17, 31),
    ("west_foot", 29, 584, 64, 318, 326, .35, 3),
    ("west_near", -18, 485, 67, 200, 199, .32, 17),
    ("east_foot", 1236, 589, 52, 437, 304, .37, 7),
    ("east_crown", 1287, 449, 56, 247, 221, .37, 11),
    ("pier_shadow", 215, 548, 91, 153, 309, .33, 53),
    ("underbody_fog", 553, 629, 99, 663, 177, .21, 40),
    ("starboard_surge", 1060, 636, 61, 423, 154, .36, 27),
    ("belly_mist", 581, 608, 109, 650, 145, .10, 23),
    ("west_low", 68, 650, 67, 295, 315, .28, 37),
    ("east_low", 1159, 670, 59, 458, 360, .30, 45),
    ("starboard_wash", 949, 593, 78, 306, 170, .10, 49),
    ("port_wash", 209, 605, 91, 194, 140, .06, 51),
    ("west_spill", 271, 398, 119, 250, 200, .018, 52),
    ("east_spill", 912, 380, 75, 257, 155, .070, 56),
)
# Nozzle and downstream pixels at frame 271, view depth, and axial drift.
# The east seam is closest to camera and spills across the elbow during closing.
VENTS = (
    ("Port vent", (119, 430), (387, 242), 127, 4.1),
    ("Starboard vent", (1056, 442), (814, 257), 83, 5.6),
)
PAD = {"fl": (11.4, 12.8, 13.95), "fr": (-11.4, 12.8, 13.95),
       "br": (-11.4, -12.8, 13.95), "bl": (11.4, -12.8, 13.95)}


def read(name):
    return json.loads((SHOT / name).read_text(encoding="utf-8"))


def point(pixel, depth):
    return sr.proj.unproject(cam, VIEW, pixel, depth)


def calibrate_paint():
    # Deep blue-green shadow on the near face, warm grazing light on the shoulders.
    factors = {"car_white": (.58, .64, .55), "car_band_smooth": (.52, .61, .53),
               "car_pod_white": (.86, .80, .77), "car_plate_white": (.48, .57, .51),
               "car_mark_white": (.77, .78, .62), "car_pad": (.82, .87, .64),
               "car_yellow": (.28, .29, .23), "car_tan": (.23, .25, .20)}
    if "car_pod_column" in bpy.data.materials:
        factors["car_pod_column"] = factors["car_pod_white"]
    for name, factor in factors.items():
        mat = bpy.data.materials[name]
        nt = mat.node_tree
        surface = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        base = surface.inputs["Base Color"]
        mix = nt.nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1
        if base.is_linked:
            nt.links.new(base.links[0].from_socket, mix.inputs[1])
        else:
            mix.inputs[1].default_value = base.default_value
        mix.inputs[2].default_value = (*factor, 1)
        nt.links.new(mix.outputs[0], base)


def vertex_transform(obj, transform):
    """Apply the same continuous local correction to every joined part and decal."""
    if obj.type == 'EMPTY':
        obj.location = transform(np.array([obj.location]))[0]
        return
    if obj.type != 'MESH':
        return
    obj.data = obj.data.copy()
    xyz = np.empty(len(obj.data.vertices)*3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", xyz)
    basis = np.array(obj.matrix_basis)
    local = xyz.reshape(-1, 3) @ basis[:3, :3].T + basis[:3, 3]
    moved = (transform(local) - basis[:3, 3]) @ np.linalg.inv(basis[:3, :3]).T
    obj.data.vertices.foreach_set("co", np.ascontiguousarray(moved, dtype=np.float32).ravel())
    obj.data.update()


# Three corners of the pod deck, in order: outboard front, inboard front, outboard rear.
# The fan foot lies just behind the folded front fascia.
POD_DECK = {
    "A": ([(275, 433), (404, 427), (262, 420)], (303, 428)),
    "B": ([(869, 467), (727, 448), (891, 448)], (853, 457)),
}
POD_FITTINGS = ("pod_sleeve_", "pod_clamp_", "pod_strut_", "pod_fan_", "pod_face_")


def deck_fit(tag, affine, shift):
    pixels, fan_pixel = POD_DECK[tag]
    sign = 1 if tag == "A" else -1
    corners = np.array([[41.9*sign, 17.2, 11.55], [22.6*sign, 17.2, 11.55],
                        [41.9*sign, 5.5, 11.55]])
    world = []
    for coord, pixel in zip(corners, pixels):
        depth = sr.proj.project(cam, VIEW, affine @ Vector(coord+shift))[2]
        world.append(point(pixel, depth))
    plane = np.linalg.solve(np.c_[corners[:,:2], np.ones(3)],
                            np.array([affine.inverted() @ w for w in world]))
    def shape(positions):
        plan = positions[:,:2].copy()
        # On the near stamped panel, the stencil and the slot share a vertical centreline.
        plan[:,0] += sign*1.10*np.clip(1-np.abs(np.abs(plan[:,0])-36.9)/4.8,0,1)
        result = np.c_[plan, np.ones(len(positions))] @ plane
        result[:,2] += positions[:,2]-11.55
        return result
    eye = cam.matrix_world.translation
    ray = point(fan_pixel, 1) - eye
    normal = (world[1]-world[0]).cross(world[2]-world[0])
    seat = eye + ray*((world[0]-eye).dot(normal)/ray.dot(normal))
    fan_delta = np.array(affine.inverted() @ seat)-shape(np.array([[39.4*sign, 13, 11.55]]))[0]
    return shape, fan_delta


def build_car():
    car = sr.asset.load("car")
    affine = Matrix(read("car_registration.json")["matrix"])
    base = bpy.data.objects.new("Car registration", None)
    sc.collection.objects.link(base)
    car.parent = base
    car.matrix_parent_inverse = affine
    bpy.context.view_layer.update()
    # Preserve the sill, window band and pod fronts, then refit the roof top
    # and guide mouths to the traced edges as one continuous assembly.
    traced = read("LINES.json")["frames"][str(VIEW)]
    traces = traced["anchors"]
    survey = read("r2_geometry.json")
    inverse = affine.inverted()

    def displacement(co, pixel):
        position = affine @ Vector(co)
        depth = sr.proj.project(cam, VIEW, position)[2]
        return np.array(inverse @ point(pixel, depth)) - co

    # Intersect the four corner rays with a single physical parallelogram.
    # Its mean depth is measured from the four triangulated corners. This
    # keeps the 02 stencil and the rounded top face exactly coplanar.
    eye = cam.matrix_world.translation
    rays = np.array([point(traces["car.pad_"+k], 100) - eye for k in PAD])/100
    signs = np.array([1, -1, 1, -1])
    _, _, vh = np.linalg.svd((rays*signs[:,None]).T)
    dep = vh[-1] / vh[-1].mean() * np.mean([survey["depths"]["car.pad_"+k] for k in PAD])
    dst = np.array([inverse @ (eye + Vector(r*d)) for r,d in zip(rays,dep)])
    plane = np.linalg.lstsq(np.array([[*co[:2],1] for co in PAD.values()]), dst, rcond=None)[0]
    guide_names = {"A": "lf", "B": "rf", "D": "lb"}
    guides = {o.name.split(".")[0][-1]: o for o in car.children if o.name.startswith("guide_")}
    offsets = {k: np.array(inverse @ Vector(survey["anchors"]["car.sleeve_"+short]))-np.array(guides[k].location)
               for k,short in guide_names.items()}
    offsets["C"] = displacement(np.array(guides["C"].location), (794, 412))
    pod_offset = {k:np.array(inverse @ Vector(survey["anchors"]["car.pod_"+side]))-np.array([sign*43.2,17.2,10.25])
                  for k,side,sign in [("A","l",1),("B","r",-1)]}

    decks = {k: deck_fit(k, affine, shift) for k, shift in pod_offset.items()}
    # New pod parts are parented in the library so other shots can move a complete pod.
    # This view registers the body and cable receivers separately against its SfM solve.
    for obj in list(car.children_recursive):
        if obj.name.startswith(POD_FITTINGS) and obj.parent != car:
            basis = car.matrix_world.inverted() @ obj.matrix_world
            obj.parent = car
            obj.matrix_parent_inverse.identity()
            obj.matrix_basis = basis
    bpy.context.view_layer.update()
    def roof_shape(p):
        flat = p.copy()
        flat[:, 2] = 13.95
        offset = np.c_[p[:,:2], np.ones(len(p))] @ plane - flat
        return p + np.clip((p[:, 2:3]-7.2)/6.45, 0, 1)*offset

    for obj in car.children:
        n = obj.name.split(".00")[0]
        pod = n.rsplit("_",1)[-1] if n.startswith(("pod_", "guide_")) else None
        if n.startswith(("booster_C", "booster_D")):
            obj.hide_render = True  # Their enclosing rear shells are occluded by the launch cradle.
        elif pod in guides:
            if n.startswith("guide_"):
                obj.location += Vector(offsets[pod])
            elif n.startswith(("pod_sleeve_", "pod_clamp_", "pod_strut_", "pod_fan_")):
                if pod in decks:
                    def register_top(p):
                        # Keep the casting and fan rigid at their two surveyed seats.
                        # Only the intervening clamp beam spans the depth difference.
                        blend = np.clip((np.abs(p[:,0:1])-30.3)/6.2, 0, 1)
                        deck_shape, fan_delta = decks[pod]
                        return (1-blend)*(p+offsets[pod]) + blend*(deck_shape(p)+fan_delta)
                    if n.startswith("pod_fan_"):
                        def fan_shape(p):
                            centre = 39.4 if pod == "A" else -39.4
                            p = p.copy()
                            p[:,0] = centre+1.22*(p[:,0]-centre)
                            p[:,2] = 11.55+.86*(p[:,2]-11.55)
                            return decks[pod][0](p)+decks[pod][1]
                        vertex_transform(obj,fan_shape)
                    else:
                        vertex_transform(obj, register_top)
                else:
                    obj.location += Vector(offsets[pod])
                    obj.hide_render = n.startswith("pod_fan_")
            elif pod in decks:
                vertex_transform(obj, decks[pod][0])
            else:
                obj.hide_render = True
        elif (n.startswith(("hull_", "roof_", "shoulder_", "upper_", "anchor:car.pad."))):
            if n == "roof_pad_markings":
                def stencil(p):
                    p=p.copy()
                    select=(p[:,0]>-5)&(p[:,0]<8)&(p[:,1]>-6.3)&(p[:,1]<4.2)
                    p[select,0]=.5+(p[select,0]-.5)*1.18
                    p[select,1]=-1.5+(p[select,1]+1.5)*1.18
                    return roof_shape(p)
                vertex_transform(obj,stencil)
            else:
                vertex_transform(obj, roof_shape)
    bpy.context.view_layer.update()
    for k, co in PAD.items():
        local = roof_shape(np.array([co]))[0]
        sr.proj.anchor("car.pad_"+k, affine @ Vector(local), parent=car)
    for k, short in guide_names.items():
        sr.proj.anchor("car.sleeve_"+short, guides[k])
    for k, side in [(1,"l"),(-1,"r")]:
        local = Vector((k*43.2,17.2,10.6-1.3+.95))
        tag = "A" if k == 1 else "B"
        corner = decks[tag][0](np.array([local]))[0]
        sr.proj.anchor("car.pod_"+side, affine @ Vector(corner), parent=car)
    backing = sr.mat.hull_grey("X03 blued actuator cover", value=.038, wear=.59)
    actuator = sr.mat.hull_grey("X03 oxidized ram", value=.052, wear=.44)
    slot = sr.mat.hull_grey("X03 service slot lip", value=.145, wear=.66)
    for tag,sign in [("A",1),("B",-1)]:
        fit = decks[tag][0]
        # A casting runs from the rear of the removable column into the hull.
        # Its inboard edge recedes behind the hull chamfer.
        shell = sr.geo.box(tag+" inner pod mounting neck",(8.8,6.0,15.35),
                           loc=(sign*21.25,13.15,2.20),bevel=.43,mat=backing)
        shell.parent = car
        def mount_shape(coords):
            near = coords.copy()
            near[:,1] -= np.clip((24-np.abs(near[:,0]))/7,0,1)*2.8
            return fit(near)
        vertex_transform(shell,mount_shape)
        # Welded heel blocks descend from the receiver side to the deck, with
        # a wider shoe on each side of the annular base.
        for toe,head in [(23.2,24.85),(32.35,29.35)]:
            verts=[]
            for x,y,z,w,depth,upper in [(toe,13.1,11.53,1.12,1.55,False),
                                          (toe,13.1,12.20,.97,1.40,False),
                                          (head,11.94,14.85,.68,.92,True)]:
                corners = np.array([(sign*(x+dx*w),y+dy*depth,z)
                                    for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)]])
                verts.extend(corners+offsets[tag] if upper else fit(corners))
            faces = [(3,2,1,0),(8,9,10,11)]
            faces += [(4*j+i,4*j+(i+1)%4,4*(j+1)+(i+1)%4,4*(j+1)+i)
                      for j in (0,1) for i in range(4)]
            name=tag+" pod receiver heel "+str(toe)
            mesh=bpy.data.meshes.new(name)
            mesh.from_pydata(verts,[],faces)
            mesh.materials.append(actuator)
            mesh.update()
            heel=bpy.data.objects.new(name,mesh)
            sc.collection.objects.link(heel)
            heel.parent=car
        pod = next(o for o in car.children if o.name.split(".")[0] == "pod_"+tag)
        for i, mat in enumerate(pod.data.materials):
            if mat.name == "car_chrome":
                pod.data.materials[i] = actuator
            if mat.name in ("car_pod_rim","car_port_can"):
                pod.data.materials[i] = slot
        # The shallow outer guard covers the central piston stack in the launch configuration.
        cover = sr.geo.box(tag+" recessed actuator cover",(5.22,.18,8.48),
                           loc=(sign*29.92,16.81,2.03),bevel=.16,mat=backing)
        cover.parent = car
        cover.matrix_parent_inverse.identity()
        vertex_transform(cover, decks[tag][0])
    calibrate_paint()
    # Reflected daylight from the apron reaches both pale front casings.
    receivers = bpy.data.collections.new("Apron bounce on pod faces")
    for obj in car.children:
        n = obj.name.split(".")[0]
        if n in {"pod_A","pod_B","pod_face_A","pod_face_B","pod_markings_A","pod_markings_B"}:
            receivers.objects.link(obj)
    for tag, sign in [("A",1),("B",-1)]:
        at = affine @ Vector(decks[tag][0](np.array([[sign*34,17.2,4.0]]))[0])
        light = sr.light.area(tag+" apron bounce on pod",at+affine.to_3x3() @ Vector((4,26,5)),
                               at,17,180,(1,.90,.82))
        light.light_linking.receiver_collection = receivers
    return car, guides


def build_guides(guides):
    cable = sr.mat.paint("Wound galvanized guide", (.22, .25, .22), rough=.36, wear=.32)
    dark = sr.mat.metal_dark("Guide core", rough=.48)
    # Cable bundles and smaller companion wires rise independently out of the mouths.
    for k, obj in guides.items():
        pos = obj.matrix_world.translation.copy()
        x, _, depth = sr.proj.project(cam, VIEW, pos)
        short = {"A":"lf", "B":"rf","D":"lb"}.get(k)
        if short:
            a,b = read("r2_geometry.json")["lines"]["guide."+short]
            top = pos + Vector(a) - Vector(b)
        else:
            top = point((x+4, -15), depth)
        direction = (top - pos).normalized()
        for j, (dx, radius) in enumerate(((-.70,.155),(0,.245),(.58,.125))):
            p = pos + Vector((dx, .09*(j-1), -.20))
            sr.geo.tube(f"Guide_{k}_{j}", p, p+direction*170, radius, verts=12,
                        mat=cable if j != 0 else dark)
    for x, xt, foot in [(394,389,352),(452,449,326),(819,818,337)]:
        p = point((x, foot), 122)
        top = point((xt, -40), 122)
        sr.geo.tube(f"Guide pilot {x}", p, p+(top-p)*2.5, .078, verts=10, mat=dark)


def build_steam():
    focal = cam.data.lens * 1280 / 36
    for i, (name, x, y, d, w, h, density, seed) in enumerate(BANKS):
        size = (w*d/focal, .64*w*d/focal, h*d/focal)
        pos = point((x, y), d)
        wind = 1 if x < 640 else -1
        in_tower_shadow = name in ("west_foot","west_low","west_near","pier_shadow","underbody_fog")
        ms=.32 if in_tower_shadow else .82
        rgb=(.35,.37,.32) if in_tower_shadow else (.88,.89,.68)
        # Keep the low-density spray as a veil over the denser rolling masses.
        dense = density >= .17
        bank = sr.fx.smoke_volume(name, pos, size, max(.32, density) if dense else density, rgb,
                    noise_scale=1.7, drift=(wind*1.5, .12, 1.65), ms=ms, seed=seed,
                    kind="billow" if dense else "bank")
        nt=bank.data.materials[0].node_tree
        vol=next(n for n in nt.nodes if n.type=="PRINCIPLED_VOLUME")
        fill=nt.nodes.new("ShaderNodeMath")
        fill.operation="MULTIPLY_ADD"
        nt.links.new(vol.inputs["Density"].links[0].from_socket,fill.inputs[0])
        fill.inputs[1].default_value=(.03 if name in ("pier_shadow","underbody_fog") else
                                      .45 if x>640 else .28 if not in_tower_shadow else .13)
        nt.links.new(vol.inputs["Emission Strength"].links[0].from_socket,fill.inputs[2])
        nt.links.new(fill.outputs[0],vol.inputs["Emission Strength"])
        for f, lift, expand in [(F0, -.02, .99), (VIEW, 0, 1), (F1, .075, 1.08)]:
            if name.endswith("spill"):
                if name == "east_spill":
                    lift, expand = {F0:(.03,.74), VIEW:(.07,.90), F1:(.12,1.12)}[f]
                else:
                    lift,expand={F0:(-.23,.72), VIEW:(-.06,.88), F1:(.18,1.18)}[f]
            bank.location = pos + Vector((wind*lift*size[0]*.18, 0, lift*size[2]))
            if name == "starboard_surge":
                # The last curl spills inboard at the foot of the nearer pod.
                px, py, expand = {F0:(1160,654,.78), VIEW:(1114,636,.88),
                                  F1:(944,599,1.04)}[f]
                bank.location = point((px,py), d)
            bank.scale = (expand, expand, expand)
            bank.keyframe_insert("location", frame=f)
            bank.keyframe_insert("scale", frame=f)
    for name, start_px, end_px, depth, speed in VENTS:
        source = point(start_px, depth)
        axis = point(end_px, depth) - source
        length = axis.length
        jet = sr.fx.smoke_volume(name, source + .5*axis, (length,.65*length,.62*length),
                                 .32, (.88,.89,.74), drift=(speed,0,0), ms=.65,
                                 kind="jet", noise_scale=1.55, seed=8 if name == "Port vent" else 19)
        jet.rotation_euler = axis.to_track_quat("X", "Z").to_euler()
        for frame, reach in ((F0,.66), (VIEW,.86), (F1,1.04)):
            jet.location = source + .5*reach*axis
            jet.scale = (reach,reach,reach)
            jet.keyframe_insert("location", frame=frame)
            jet.keyframe_insert("scale", frame=frame)


def blockout():
    # Simple solids for testing the calibrated car, crane, towers and horizon.
    palette = [sr.mat.paint("Layout "+n, rgb) for n,rgb in
               (("pillar",(.13,.15,.14)),("base",(.13,.16,.15)),("apron",(.44,.40,.29)))]
    for n, rect, d, m in [("west",(-95,-170,180,690),100,0),("east",(1060,-170,1430,690),84,0),
                          ("big vessel",(550,151,752,232),2000,1),("bridge",(591,135,734,189),2000,1),
                          ("boom",(512,126,632,145),1980,1),("deck",(-250,229,1530,440),780,2)]:
        sr.proj.box_at("Layout "+n,cam,VIEW,rect,d,d*.022,mat=palette[m])


def install_assets(gantry_ready=True):
    roots = []
    if gantry_ready:
        import gantry as gantry_builder
        gantry = sr.asset.load("x03_gantry")
        gantry_builder.attach_anchors(gantry)
        gantry_builder.fit_jaws(gantry, car, guides, F1)
        roots.append(gantry)
    harbor = sr.asset.load("x03_harbor")
    sc.frame_set(VIEW)
    harbor.matrix_world = cam.matrix_world @ Matrix.Rotation(math.radians(-90), 4, 'X')
    # The template collection also holds the original named anchors. The
    # appended scene copies must carry the canonical names for tools/anchors.
    for root in [*roots, harbor]:
        for obj in root.children_recursive:
            if obj.name.startswith("anchor:") and obj.name.rsplit(".", 1)[-1].isdigit():
                name = obj.name.rsplit(".", 1)[0]
                src = bpy.data.objects.get(name)
                if src and src not in sc.objects[:]:
                    src.name = "template."+name
                obj.name = name


sc = sr.scene.reset(SHOT.name, F0, F1)
sys.path.insert(0, str(SHOT))
cam, cloud = load(SHOT.name)
cam.data.clip_start = 1.0
layout = "--layout" in sys.argv
if not layout or (SHOT/"cam_dense.json").exists():
    sr.cam.set_keys(cam, read("cam_dense.json"))
sc.frame_set(VIEW)
sc.eevee.volumetric_start, sc.eevee.volumetric_end = 20, 175
nt = sr.look.day(sc, sun_rot_deg=SUN_ROT, key=KEY, sky_strength=SKY, haze=.72,
                 fog=FOG, haze_rgb=HAZE_RGB, exposure=EXPOSURE, grain=GRAIN,
                 grade_strength=.90, glow=.18, vignette=VIGNETTE)
nt.nodes["saturation"].inputs["Saturation"].default_value = 1.03
# Fine optical diffusion and airlight between the camera and the foreground
# keep the black pod recesses readable in the same haze as the lower pier.
ex=nt.nodes.get("exposure")
source=ex.inputs["Image"].links[0].from_socket
veil=nt.nodes.new("CompositorNodeMixRGB")
veil.name="Near airlight"
veil.inputs[0].default_value=.028
veil.inputs[2].default_value=(.24,.37,.29,1)
nt.links.new(source,veil.inputs[1])
soft=nt.nodes.new("CompositorNodeBlur")
soft.filter_type="GAUSS"
soft.size_x,soft.size_y=2,2
nt.links.new(veil.outputs[0],soft.inputs[0])
nt.links.new(soft.outputs[0],ex.inputs["Image"])
# The telecine frame has a six-pixel margin at preview scale on both sides.
coords=nt.nodes.new("CompositorNodeSeparateXYZ")
nt.links.new(nt.nodes["coords"].outputs["Normalized"],coords.inputs[0])
def edge_mask(operation,bound):
    node=nt.nodes.new("CompositorNodeMath")
    node.operation=operation
    nt.links.new(coords.outputs["X"],node.inputs[0])
    node.inputs[1].default_value=bound
    return node.outputs[0]
mask=nt.nodes.new("CompositorNodeMath")
mask.operation="MULTIPLY"
nt.links.new(edge_mask("GREATER_THAN",.009),mask.inputs[0])
nt.links.new(edge_mask("LESS_THAN",.991),mask.inputs[1])
frame=nt.nodes.new("CompositorNodeMixRGB")
frame.name="Picture aperture"
frame.inputs[1].default_value=(.001,.001,.001,1)
out=nt.nodes["out"].inputs[0]
nt.links.new(out.links[0].from_socket,frame.inputs[2])
nt.links.new(mask.outputs[0],frame.inputs[0])
nt.links.new(frame.outputs[0],out)
import fairing
car, guides = build_car()
fairing.build(cam, VIEW, read("r2_geometry.json"), car)
fairing.rear_cradles(guides)
build_guides(guides)
if layout:
    blockout()
elif "--harbor" in sys.argv:
    install_assets(False)
else:
    install_assets()
build_steam()
sc.frame_set(F0)
sr.scene.save(SHOT / "scene.blend")
