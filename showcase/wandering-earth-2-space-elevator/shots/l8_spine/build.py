import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
from pathlib import Path
import bpy
from tools.sfm_scaffold import load

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import camera
import lighting
import polish

SUN_ROT = (58, 0, -38)
KEY, FILL, RIM = 3.60, .058, .15
EXPOSURE, GLOW, GRADE = -.40, .17, .63

def build():
    scene = sr.scene.reset("l8_spine")
    cam, cloud = load("l8_spine",model=0)
    camera.install(cam)
    root = sr.asset.load("spine",name="L8 station structure")
    # sr.asset.load keeps an unlinked template with the original object names.
    # Give each live survey anchor the canonical name for tools/anchors.py.
    live = list(root.users_collection[0].objects)
    for obj in live:
        if obj.name.startswith("anchor:") and obj.name[-4]=="." and obj.name[-3:].isdigit():
            name = obj.name[:-4]
            source = bpy.data.objects.get(name)
            if source and source != obj:
                source.name = "library "+name
            obj.name = name
    polish.cables(scene)
    polish.ring_hardware(scene)
    polish.slab_surfaces(scene)
    nt = sr.look.space(scene,sun_rot_deg=SUN_ROT,key=KEY,fill=FILL,rim=RIM,
                  grade_strength=GRADE,exposure=EXPOSURE,glow=GLOW,vignette=.15,grain=.012)
    out = nt.nodes["out"]
    incoming = out.inputs["Image"].links[0].from_socket
    toe = nt.nodes.new("CompositorNodeMixRGB")
    toe.name = "Dark green film toe"
    toe.blend_type = "ADD"
    toe.inputs[0].default_value = 1
    toe.inputs[2].default_value = (.0019,.0062,.0046,1)
    nt.links.new(incoming,toe.inputs[1])
    nt.links.new(toe.outputs[0],out.inputs["Image"])
    sun = bpy.data.lights["look_sun"]
    for frame,power in [(2805,2.6),(2821,3.05),(2841,3.35),(2861,3.8),
                        (2876,2.3),(2897,2.3),(2918,3.3),(2950,4.2),
                        (2974,2.9),(2984,1.95)]:
        sun.energy = power
        sun.keyframe_insert("energy",frame=frame)
    if any(o.name.startswith("Outer segmented gallery") for o in scene.objects):
        lighting.grazing_reflectors(scene)
    lighting.optics(cam,nt,scene)
    polish.rim_returns(scene,cam)
    polish.handoffs(scene,cam)
    scene.frame_set(2805)
    sr.scene.save(HERE / "scene.blend")

if __name__ == "__main__":
    build()
