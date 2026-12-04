"""Top-down climb above the launch island. Build via tools/bl.sh from the project root."""
import math
import sys
from pathlib import Path

ROOT = Path(r"D:\Craft\projects\shot-replica")
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(HERE)]
import bpy
import sr
from tools.sfm_scaffold import load
from mathutils import Vector

SHOT = "x07_topdown"
START, END = 829, 930
FOCUS = 8.0
APERTURE = [(829,1.15),(865,1.25),(899,1.6),(930,1.65)]
SUN_ROT = (34, 0, 120)
DAY = dict(key=4.2, haze=.38, sky_strength=.40, fog=.0016, haze_rgb=(.102,.176,.168),
           grade_strength=.35, glow=.14, vignette=.085, grain=.009, exposure=-.08)
SUN_ANGLE = .75
VENT_BOUNCE = [(829,6),(840,10),(852,32),(860,24),(881,11),(930,8)]


def near_wash(camera):
    # The low apron blocks the sun on the underside of the bank at the opening.
    # Changes in angular size and density reveal the passing tower after frame 845.
    poses = [(829,123,252,865,605,1),(838,133,271,800,628,1),
             (845,108,332,720,635,.97),(852,139,487,637,690,.54),
             (860,188,656,535,592,.10),(866,202,743,486,535,0)]
    mat = bpy.data.materials.new("shadowed lower launch wash")
    mat.use_nodes = True
    mat.surface_render_method = "DITHERED"
    tree = mat.node_tree
    tree.nodes.clear()
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(HERE/"tex/near_launch_wash.png"), check_existing=True)
    tex.extension = 'CLIP'
    em = tree.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.28
    contrast = tree.nodes.new("ShaderNodeGamma")
    contrast.inputs["Gamma"].default_value = 1.54
    tree.links.new(tex.outputs["Color"],contrast.inputs["Color"])
    tree.links.new(contrast.outputs["Color"],em.inputs[0])
    mix = tree.nodes.new("ShaderNodeMixShader")
    alpha = tree.nodes.new("ShaderNodeMath")
    alpha.operation = 'MULTIPLY'
    tree.links.new(tex.outputs["Alpha"],alpha.inputs[0])
    tree.links.new(alpha.outputs[0],mix.inputs[0])
    tree.links.new(tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0],mix.inputs[1])
    tree.links.new(em.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],tree.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    bpy.ops.mesh.primitive_plane_add(size=2)
    ob = bpy.context.object
    ob.name = "front of rising apron wash"
    ob.parent = camera
    ob.data.materials.append(mat)
    ob.visible_shadow = False
    depth = 8.95
    px = depth / (camera.data.lens*1280/36)
    for f,x,y,w,h,cov in poses:
        ob.location = Vector(((x-640)*px,(282-y)*px,-depth))
        ob.scale = (w*.5*px,h*.5*px,1)
        ob.keyframe_insert("location",frame=f)
        ob.keyframe_insert("scale",frame=f)
        alpha.inputs[1].default_value = cov
        alpha.inputs[1].keyframe_insert("default_value",frame=f)

    # The inboard face of the far bank faces the car. Its shadowed rolls
    # recede with the island, clearing the C nozzle as the car climbs.
    far_mat = mat.copy()
    far_mat.name = "Apron ring sunlit lip over shadow"
    far_tree = far_mat.node_tree
    far_tree.animation_data_clear()
    far_tree.nodes[alpha.name].inputs[1].default_value = .94
    far_tree.nodes[contrast.name].inputs["Gamma"].default_value = 1.42
    far_tree.nodes[em.name].inputs["Strength"].default_value = 1.36
    lip = sr.proj.quad_at("Inner face of east launch wash",camera,829,
        [(677,589),(1482,580),(1424,196),(751,166)],(9.4,9.7,11.3,11.1),far_mat)
    lip.visible_shadow = False

sc = sr.scene.reset(SHOT, START, END)
cam, points = load(SHOT, model=0)
sr.cam.set_keys(cam, sr.cam.load_keys(str(HERE / "cam_dense.json")))
cam.data.dof.use_dof = True
cam.data.dof.focus_distance = FOCUS
for frame, aperture in APERTURE:
    cam.data.dof.aperture_fstop = aperture
    cam.data.dof.keyframe_insert("aperture_fstop", frame=frame)
sc.eevee.use_volume_custom_range = True
sc.eevee.volumetric_start = 1.5
sc.eevee.volumetric_end = 178
nt = sr.look.day(sc, sun_rot_deg=SUN_ROT, **DAY)
bpy.data.objects["look_sun"].data.angle = math.radians(SUN_ANGLE)
# A broad reflection from the sunlit vent crosses the glass as the car clears the apron.
wash_light = sr.light.area("launch wash reflected in nose",(.95,-2.45,-6.5),
                           (.2,-.36,-8.1),2.2,10,(1,.91,.72))
wash_light.parent = cam
wash_light.data.use_shadow = False
for frame, power in VENT_BOUNCE:
    wash_light.data.energy = power
    wash_light.data.keyframe_insert("energy", frame=frame)
ocean_fill = sr.light.area("sea bounce on port chine",(-3.65,-.3,-7.7),
                           (-1,-.3,-8.25),3.4,8,(.59,.82,1))
ocean_fill.parent = cam
ocean_fill.data.use_shadow = False
nt.nodes["saturation"].inputs["Saturation"].default_value = 1.06
grade = nt.nodes["grade_neutral"]
grade.inputs["Color Gain"].default_value = (1.018,1.035,.915,1)
# The launch smoke reflects warm deck light at the cut-in; the open sea adds a cooler fill.
for frame, gamma in [(829,(1.024,1.033,.977,1)),(846,(1.017,1.033,.982,1)),
                     (881,(.982,1.038,1.012,1)),(930,(.982,1.038,1.012,1))]:
    grade.inputs["Color Gamma"].default_value = gamma
    grade.inputs["Color Gamma"].keyframe_insert("default_value", frame=frame)

# Photographed lens softness before film grain. Preserve the 12-pixel gate edges.
grain = nt.nodes["grain"]
soft = nt.nodes.new("CompositorNodeBlur")
soft.filter_type = 'GAUSS'
soft.size_x = soft.size_y = 1
nt.links.new(grain.inputs[1].links[0].from_socket, soft.inputs["Image"])
nt.links.new(soft.outputs["Image"], grain.inputs[1])
gate = nt.nodes.new("CompositorNodeBoxMask")
gate.mask_width = (1280-24)/1280
gate.mask_height = 1
mask_image = nt.nodes.new("CompositorNodeMixRGB")
mask_image.blend_type = 'MULTIPLY'
mask_image.inputs[0].default_value = 1
nt.links.new(grain.outputs[0], mask_image.inputs[1])
nt.links.new(gate.outputs[0], mask_image.inputs[2])
nt.links.new(mask_image.outputs[0], nt.nodes["out"].inputs[0])

if "--layout" in sys.argv or "--car-study" in sys.argv:
    from layout_r2 import build_layout
    build_layout(cam, sc, points, roof="--layout" in sys.argv)
    if "--car-study" in sys.argv:
        from car_r2 import build_car
        build_car(cam, sc)
else:
    from ground_r2 import build_ground
    from car_r2 import build_car
    from foreground_r2 import build_foreground
    build_ground(cam, sc)
    car = build_car(cam, sc)
    build_foreground(cam, sc, car)
    near_wash(cam)

sc.frame_set(START)
sr.scene.save(str(HERE / "scene.blend"))
