import bpy, sys, math, os
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
from mathutils import Vector
sc = bpy.context.scene
sc.frame_set(0)
out = r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"
os.makedirs(out, exist_ok=True)
sunk = [o for o in sc.objects if o.type=='LIGHT' and o.name=='look_sun']
print("sun objs", len(sunk))
def render(name):
    sc.render.filepath = os.path.join(out, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("wrote", name)
# A: hide fog + steam, current lights
for o in sc.objects:
    if o.name.startswith(('fog_','steam_')):
        o.hide_render = True
render("A_nofx")
# B: raise sky and sun, exposure 0
sr.sky.daylight((48,0,60), haze=0.8, strength=1.5)
sunk[0].data.energy = 5.5
sc.view_settings.exposure = 0.0
render("B_sky15")
# C: even brighter
sr.sky.daylight((48,0,60), haze=0.8, strength=3.0)
sunk[0].data.energy = 6.0
sc.view_settings.exposure = 0.15
render("C_sky30")
# D: with fx back on (sky 3.0)
for o in sc.objects:
    if o.name.startswith(('fog_','steam_')):
        o.hide_render = False
render("D_fx_sky30")
