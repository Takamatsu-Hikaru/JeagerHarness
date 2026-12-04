"""Static close-ups and transparent-shell section views; no animation export."""
from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).parent))
import bpy
from build_model import studio_camera,render,light
from geometry import material
from check_head_surfaces import geometry
from mathutils import Vector

out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
scene.render.film_transparent=False
fill=light('Inspection face softbox',(.04,-.70,.40),(0,-.10,.12),2.3,.45,size_y=.30)
photo=bpy.data.objects['Camera.regions.photo11']
render(scene,photo,out/'photo11-lit.png',(1024,1366),96)
mouth=studio_camera('Camera.inspection.mouth',(.08,-.65,.095),(-.004,-.115,.076),90)
crown=studio_camera('Camera.inspection.crown',(.18,-.9,.50),(0,-.07,.29),95)
render(scene,mouth,out/'mouth-close.png',(1400,1000),96)
render(scene,crown,out/'crown-close.png',(1400,1000),96)
visor=bpy.data.objects['smoke transparent curved goggles']
visor.hide_render=True
render(scene,photo,out/'visor-removed.png',(1024,1366),64)
clay=material('surface_inspection_clay','B5BCC1',rough=.52)
scene.view_layers[0].material_override=clay
render(scene,mouth,out/'mouth-clay.png',(1400,1000),64)
render(scene,crown,out/'crown-clay.png',(1400,1000),64)
scene.view_layers[0].material_override=None;visor.hide_render=False
# Actual evaluated cross sections, for both eyes and the lip/crest centre lines.
targets={'visor':'smoke transparent curved goggles','eye_L':'gold eye window -1','eye_R':'gold eye window 1',
         'face':'FACE_continuous_cast_sculpt','helmet':'helmet shaped red crown','crest':'forehead silver crest'}
trees={key:geometry(bpy.data.objects[name])[1] for key,name in targets.items()}
samples={}
for key,tree in trees.items():
    rows=[]
    if key in ('visor','eye_L','eye_R'):
        for i in range(201):
            x=-10+20*i/200;z=14.2
            front=tree.ray_cast(Vector((x,-50,z)),Vector((0,1,0)),100)[0]
            back=tree.ray_cast(Vector((x,0,z)),Vector((0,-1,0)),100)[0]
            if front and back:rows.append({'x':x,'z':z,'front_y':front.y,'back_y':back.y})
    else:
        for i in range(601):
            z=(4+7*i/600) if key=='face' else (24+13*i/600)
            hit=tree.ray_cast(Vector((-.41,-50,z)),Vector((0,1,0)),100)[0]
            if hit:rows.append({'x':-.41,'z':z,'front_y':hit.y})
    samples[key]=rows
(out/'surface-sections.json').write_text(json.dumps({'blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
    'units':'head authoring mm','samples':samples},indent=2))
fill.hide_render=True;scene.camera=photo
