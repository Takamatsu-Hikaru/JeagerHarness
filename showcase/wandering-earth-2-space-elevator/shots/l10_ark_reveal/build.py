import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
from pathlib import Path
from math import radians

import bpy
from mathutils import Vector
from assets.ark_disc.guide import at, annulus, build_guides, SPINES, COLLAR_Z, COLLAR_OFFSET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
SHOT = "l10_ark_reveal"
HUB_SFM = Vector((-9.159, 3.539, -1.380))
METRES_PER_UNIT = 46.4
SUN_ROTATION = (62, 0, 132)


def reveal_camera():
    keys = sr.cam.load_keys(str(HERE / "sfm/keys_0.json"))
    for k in keys:
        k["loc"] = (Vector(k["loc"]) - HUB_SFM) * METRES_PER_UNIT
    # The first reveal shutter straddles the shot boundary.
    sweep = sr.cam.load_keys(str(HERE.parent / "l9_sweep/camera_keys.json"))
    keys.insert(0, next(k for k in sweep if k["f"] == 3089))
    cam = sr.cam.make("reveal_camera", lens=keys[0]["lens"])
    sr.cam.set_keys(cam, keys)
    from shots.l10_ark_reveal.earth import SKY_CLIP_END
    cam.data.clip_start, cam.data.clip_end = 10, SKY_CLIP_END
    return cam


def upper_cables(cam):
    liner = sr.mat.paint("guide_rail", (.14,.17,.16), rough=.34, wear=.13)
    rope = sr.mat.paint("cable_braid", (.077,.088,.079), rough=.48)
    bpy.context.scene.frame_set(3300)
    exits = (((7,0),(208,0),(271,0)), ((962,0),(1085,0),(1212,0)),
             ((600,564),(642,564),(688,564)))
    for sector, a in enumerate(SPINES):
        for lane, (offset,radius) in enumerate(((-8,2.7),(0,3.9),(8,2.7))):
            shoe = Vector(at(229,a,COLLAR_Z,offset*2.2)) + COLLAR_OFFSET
            # Set the far cable tangent using the observed screen-edge crossing.
            edge_index = 2-lane if sector != 2 else lane
            ray = sr.proj.unproject(cam,3300,exits[sector][edge_index],1) - cam.location
            radial = (shoe - cam.location).xy.length
            edge = cam.location + ray * (radial/ray.xy.length)
            tip = shoe + (edge-shoe) * ((17000-COLLAR_Z)/(edge.z-COLLAR_Z))
            sr.geo.tube(f"riser_far_{sector}_{lane}",shoe,tip,radius*1.15,verts=12,mat=rope)
            direction = (tip-shoe).normalized()
            for n in range(2):
                pt = shoe + direction * (27 + 98*n)
                sr.geo.tube(f"riser_ferrule_{sector}_{lane}_{n}",pt,pt+direction*8,
                                radius*1.65,verts=10,mat=liner)


def blockout(cam):
    white = sr.mat.paint("layout_ivory",(.5,.54,.52))
    gold = sr.mat.paint("layout_amber",(.34,.17,.045))
    for i,(r1,r2) in enumerate(((68,81),(185,215),(268,285),(326,476),(495,577),(639,735),(774,795),(970,1000))):
        annulus(f"layout_band_{i}",r1,r2,-8,16,0,360,gold if i in (3,5) else white,120)
    for i,a in enumerate(SPINES):
        sr.geo.box(f"layout_spine_{i}",(710,60,45),at(450,a,25),rot=(0,0,a),mat=white)
    build_guides(False)
    upper_cables(cam)
    from shots.l10_ark_reveal.earth import add_earth
    add_earth(bpy.context.scene, layout=True)


def lighting(scene):
    sr.look.space(scene, SUN_ROTATION, key=5.7, fill=.82/5.7, rim=0)
    scene.view_settings.look = "None"
    sun = scene.objects["look_sun"]
    sun.data.angle = radians(.85)
    sun.data.color = (1,.975,.88)
    # Overhead elevator infrastructure shades the south-west quadrant.
    # Position along the incoming sun ray keeps the occluder outside the shot.
    direction = sun.rotation_quaternion @ Vector((0,0,1))
    shadow_centre = Vector((-1380,-1380,0)) + 12500 * direction
    sr.geo.box("out_of_frame_elevator_shadow",(3200,7200,32),shadow_centre,rot=(0,0,45))
    bounce = scene.objects["look_bounce"]
    bounce.rotation_mode = 'XYZ'
    bounce.rotation_euler = (radians(53),0,radians(-46))
    bounce.data.color = (.70,.82,.82)
    bounce.data.angle = radians(12)
    crowns = [obj for obj in scene.objects
              if "Pier crowns and perforated" in obj.name or obj.name.startswith("Hub | cable tensioners")]
    if crowns:
        receivers = bpy.data.collections.new("Crown solar exposure")
        for obj in crowns:
            receivers.objects.link(obj)
        crown_key = sr.light.sun("Exposed crown key", (28,0,132), 5.5, (1,.975,.88), .85)
        crown_key.data.use_shadow = False
        crown_key.light_linking.receiver_collection = receivers
    tree = sr.comp.setup(scene,glow=.19,grade="teal_dark",vignette=.14,grain=.012,
                         saturation=1.08,exposure=-.1)
    out = tree.nodes["out"]
    plate = out.inputs[0].links[0].from_socket
    blur = tree.nodes.new("CompositorNodeBlur")
    blur.label = "Optical softness"
    blur.filter_type = "GAUSS"
    blur.use_relative = True
    blur.factor_x, blur.factor_y = .075, .17
    tree.links.new(plate,blur.inputs[0])
    pedestal = tree.nodes.new("CompositorNodeMixRGB")
    pedestal.label = "Deep space exposure floor"
    pedestal.blend_type = "ADD"
    pedestal.inputs[0].default_value = 1
    pedestal.inputs[2].default_value = (.00053,.00147,.00095,1)
    tree.links.new(blur.outputs[0],pedestal.inputs[1])
    tree.links.new(pedestal.outputs[0],out.inputs[0])


def main():
    scene = sr.scene.reset(SHOT)
    cam = reveal_camera()
    if "--blockout" in sys.argv:
        blockout(cam)
    else:
        station = sr.asset.load("ark_disc")
        from shots.l9_sweep.foreground import build_dock, build_cabin
        from shots.l9_sweep.hub import build_hub_services
        build_hub_services(station)
        build_dock()
        build_cabin(station)
        upper_cables(cam)
        from earth import build_environment
        build_environment(scene,cam)
    lighting(scene)
    if "--blockout" not in sys.argv:
        from title import add_title
        add_title(scene)
    scene.frame_set(scene.frame_start)
    sr.scene.save(HERE / "scene.blend")


if __name__ == "__main__":
    main()
