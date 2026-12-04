"""Independent and synchronous door opening from the delivered native head."""
from pathlib import Path
import sys,math,json,hashlib
sys.path.insert(0,str(Path(__file__).parent))
import bpy
from build_model import studio_camera,render
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene;scene.render.film_transparent=False
cam=studio_camera('Camera.carrier.motion',(.75,-1.6,.67),(0,0,.18),90)
left=bpy.data.objects['HEAD_door_L'];right=bpy.data.objects['HEAD_door_R']
poses=[]
for i in range(120):
    # First demonstrate independent carriers, then close together.
    def ease(t):t=max(0,min(1,t));return t*t*(3-2*t)
    l=100*(1-ease((i-8)/30)) if i<78 else 100*ease((i-78)/30)
    r=100*(1-ease((i-40)/30)) if i<78 else 100*ease((i-78)/30)
    left.rotation_euler.z=math.radians(l);right.rotation_euler.z=-math.radians(r)
    render(scene,cam,out/f'{i+1:04d}.png',(960,960),24)
    poses.append({'frame':i+1,'left_degrees':l,'right_degrees':-r})
(out/'trajectory.json').write_text(json.dumps({'input_blend':bpy.data.filepath,
    'sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'fps':24,'poses':poses},indent=2))
