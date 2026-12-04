import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
from pathlib import Path
import bpy

from tools.sfm_scaffold import load

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bank import build_bank

SHOT = "x06_liftoff"
SUN = (51,0,-53)
SKY_MIX = .93
SKY_RGB = (.30,.63,.635)
VOLUME_END = 245.0
BLOCK = "--blockout" in sys.argv
STUDY = "--bank-study" in sys.argv

def daylight(sc):
    nt = sr.look.day(sc,SUN,key=4.7,haze=.52,sky_strength=.31,fog=0,
                     grade_strength=.86,glow=.36,vignette=.06,grain=.004,exposure=0)
    bpy.data.objects["look_sun"].data.color = (1,.91,.77)
    east = sr.light.area("Eastern tower reflected sun",(-25,-38,16),(-8,-8,14),13,24000,(1,.62,.34))
    east.data.shape = "RECTANGLE"
    east.data.size_y = 49
    east.data.volume_factor = .055
    east.data.use_custom_distance = True
    east.data.cutoff_distance = 64
    # A thin Mie-scattering veil above the pad. Mix the Nishita radiance with
    # its skylight pedestal before the display transform.
    tree = sc.world.node_tree
    bg = next(n for n in tree.nodes if n.type=="BACKGROUND")
    sky = bg.inputs["Color"].links[0].from_socket
    mult = tree.nodes.new("ShaderNodeMixRGB")
    mult.name = "Pale marine sky"
    mult.inputs[0].default_value=SKY_MIX
    mult.inputs[2].default_value=(*[c/bg.inputs["Strength"].default_value for c in SKY_RGB],1)
    tree.links.new(sky,mult.inputs[1])
    tree.links.new(mult.outputs[0],bg.inputs["Color"])
    # Clear terrestrial air reduces the contrast in shadowed bays. Volumes
    # share the same optical veil as opaque geometry.
    ex=nt.nodes["exposure"]
    incoming=ex.inputs["Image"].links[0].from_socket
    veil=nt.nodes.new("CompositorNodeMixRGB")
    veil.name="Launch-site airlight"
    veil.inputs[0].default_value=.09
    veil.inputs[2].default_value=(.26,.38,.38,1)
    nt.links.new(incoming,veil.inputs[1])
    nt.links.new(veil.outputs[0],ex.inputs["Image"])
    # The photographed image ends twelve pixels short of either edge.
    # Apply the image gate after optical diffusion and grading.
    source = nt.nodes["out"].inputs["Image"].links[0].from_socket
    soft = nt.nodes.new("CompositorNodeBlur")
    soft.name = "Soft lens"
    soft.filter_type = "GAUSS"
    soft.size_x = soft.size_y = 1
    nt.links.new(source,soft.inputs["Image"])
    gate = nt.nodes.new("CompositorNodeBoxMask")
    gate.name = "Film aperture"
    gate.mask_width = 1256 / 1280
    gate.mask_height = 1
    crop = nt.nodes.new("CompositorNodeMixRGB")
    crop.blend_type = "MULTIPLY"
    crop.inputs[0].default_value = 1
    nt.links.new(soft.outputs[0],crop.inputs[1])
    nt.links.new(gate.outputs[0],crop.inputs[2])
    nt.links.new(crop.outputs[0],nt.nodes["out"].inputs["Image"])
    sc.eevee.use_volume_custom_range=True
    sc.eevee.volumetric_start=9
    sc.eevee.volumetric_end=VOLUME_END
    sc.eevee.volumetric_sample_distribution=.36

def layout(cam,sc):
    steel=sr.mat.hull_grey("Layout graphite",.16)
    for name,rect,d in [("Port tower",(247,-1250,520,415),100),("Starboard tower",(833,-1250,1279,419),68)]:
        sr.proj.box_at(name,cam,700,rect,d,12,steel)
    for name,pts,d in [("Port jaw",[(438,179),(530,216),(526,244),(438,281)],98),
                        ("Starboard jaw",[(733,196),(835,99),(841,257),(733,220)],66)]:
        sr.proj.quad_at(name,cam,700,pts,d,sr.mat.paint("Layout jaw",(.36,.35,.30)))
    body=sr.geo.box("Layout car",(20,10,7.4),bevel=.7,mat=sr.mat.hull_white())
    body.rotation_euler[1]=-.14
    for f,x,y,s in ((660,651,115,1),(700,651,115,1),(720,651,108,1),(732,658,143,1.0),(740,654,140,.92),(746,662,140,.87)):
        body.location=sr.proj.unproject(cam,f,(x,y),90)
        body.keyframe_insert(data_path="location",frame=f)
        body.scale=(s,s,s)
        body.keyframe_insert(data_path="scale",frame=f)

def main():
    sc=sr.scene.reset(SHOT)
    cam,_=load(SHOT,model=0)
    sr.cam.set_keys(cam,sr.cam.load_keys(str(HERE/"sfm/dense_0.json")))
    daylight(sc)
    if BLOCK or STUDY:
        layout(cam,sc)
    else:
        from car_rig import add_car
        tower = sr.asset.load("launch_towers")
        for ob in tower.children_recursive:
            if ob.name.startswith("anchor:tower.") and ob.name[-4:]==".001":
                name = ob.name[:-4]
                source = bpy.data.objects.get(name)
                if source:
                    source.name = "template."+name
                ob.name = name
        from guides import add_guides
        car=add_car(sc,cam)
        add_guides(car)
    build_bank(cam,primitive=BLOCK)
    sc.frame_set(660)
    sr.scene.quality("final" if not (BLOCK or STUDY) else "preview")
    sr.scene.save(str(HERE/"scene.blend"))

if __name__=="__main__":
    main()

