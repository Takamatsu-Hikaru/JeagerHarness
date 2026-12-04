"""Render comparable orthographic close-ups from a fully assembled editable train."""
from pathlib import Path
import sys,math
import bpy
from mathutils import Vector

args=sys.argv[sys.argv.index("--")+1:]
out=Path(__file__).resolve().parents[2]/"notes/nose3/N3C/carriage"/args[0]
out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene;scene.frame_set(0)
scene.render.engine="CYCLES";scene.cycles.samples=7;scene.cycles.use_denoising=True
cam=scene.camera;cam.data.type="ORTHO";cam.data.clip_end=3500
clay=bpy.data.materials.get("Mould inspection") or bpy.data.materials.new("Mould inspection")
clay.use_nodes=True
shader=clay.node_tree.nodes.get("Principled BSDF");shader.inputs["Base Color"].default_value=(.34,.37,.38,1);shader.inputs["Roughness"].default_value=.40
scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.44
scene.render.resolution_percentage=100
def shot(name,focus,direction,span,w,h,plain=False):
    focus=Vector(focus);unit=Vector(direction).normalized();cam.location=focus+unit*600
    cam.rotation_euler=(-unit).to_track_quat("-Z","Y").to_euler();cam.data.ortho_scale=span
    # Move the strip reflection with the shot. Black-on-black relief needs grazing light.
    sign=-1 if unit.y<0 else 1
    for light in [o for o in scene.objects if o.type=="LIGHT"]:
        delta,power,size={
          "Long reflection":((-42,sign*46,73),66000,53),"Cab fill":((61,sign*17,30),33000,33),
          "Shoulder edge":((18,-sign*32,66),36000,44),"Window rail":((-7,sign*50,5),7000,68),
          "Car light":((38,sign*60,120),48000,115)}.get(light.name,((0,50,100),10000,60))
        light.location=focus+Vector(delta);light.rotation_euler=(focus-light.location).to_track_quat("-Z","Y").to_euler()
        light.data.energy=power;light.data.size=size
    scene.view_layers[0].material_override=clay if plain else None
    scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.filepath=str(out/(name+".png"))
    bpy.ops.render.render(write_still=True)

views=[
 ("abc_outer",(145,0,21),(.045,-1,.085),199,1240,405),
 ("abc_inner",(145,0,21),(-.045,1,.085),199,1240,405),
 ("d_outer",(299,0,22),(.0,-1,.08),126,1060,510),
 ("d_inner",(299,0,22),(.0,1,.08),126,1060,510),
 ("b_relief",(159,-20,13),(-.31,-1,.25),78,1080,545),
 ("a_relief",(90,-18,15),(-.18,-1,.15),92,1080,545),
 ("d_relief",(305,-18,21),(.20,-1,.18),113,1080,545),
 ("roof_ab",(123,0,39),(.12,-.35,1),175,1220,490),
 ("roof_cd",(276,0,39),(.09,-.37,1),174,1220,490),
 ("roof_flank_ab",(131,0,40),(.23,-1,.19),100,1130,446),
 ("roof_flank_ab_inner",(132,0,40),(-.19,1,.17),108,1130,446),
 ("roof_flank_cd",(275,0,40),(-.20,-1,.18),152,1280,440),
 ("roof_flank_cd_inner",(263,0,40),(.18,1,.16),125,1140,425)]
views.extend([("collector",(140,0,48),(-.12,1,.085),43,880,440),
              ("b_roof_return",(185,0,36),(-.16,1,.24),47,860,430)])
if len(args)>1 and args[1]=="flanks":
    views=[v for v in views if v[0].startswith("roof_flank")]
elif len(args)>1 and args[1]=="sidequick":
    views=[v for v in views if v[0] in ("abc_outer","b_relief","d_outer","a_relief")]
for name,focus,angle,span,w,h in views:
    shot(name,focus,angle,span,w,h)
    if name in ("d_outer","b_relief","a_relief","roof_ab","roof_cd","roof_flank_ab","roof_flank_cd_inner"):
        shot(name+"_clay",focus,angle,span,w,h,True)
if args[0]!="s4":
    shot("whole",(189,0,23),(-.28,-1,.55),456,1540,370)
