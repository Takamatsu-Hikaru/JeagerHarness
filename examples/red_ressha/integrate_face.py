"""Transplant accepted native face meshes into the existing articulated toy."""
from pathlib import Path
import sys,json,hashlib,argparse
import bpy
sys.path.insert(0,str(Path(__file__).parent))
from head_mounting import editable,finish_face_materials
p=argparse.ArgumentParser();p.add_argument('head',type=Path);p.add_argument('out',type=Path)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
baseline=Path(bpy.data.filepath)
root=bpy.data.objects['HEAD_sculpture']
for old in list(root.children_recursive):
    if editable(old.name):bpy.data.objects.remove(old,do_unlink=True)
with bpy.data.libraries.load(str(a.head),link=False) as (available,selected):
    names=[n for n in available.objects if editable(n)]
    selected.objects=list(names)
for o in selected.objects:
    bpy.context.scene.collection.objects.link(o);o.parent=root
    key=('face_silver' if o.name.startswith('FACE') else 'blue_trim' if o.name.startswith('blue') else
         'scarlet' if o.name.startswith('temple red') else 'silver_paint' if o.name.startswith('temple silver') else 'eyes')
    o.data.materials.clear();o.data.materials.append(bpy.data.materials[key])
finish_face_materials(root)
bpy.context.scene.frame_set(200);bpy.context.view_layer.update()
(a.out/'integration.json').write_text(json.dumps({'baseline':str(baseline),
    'baseline_sha256':hashlib.sha256(baseline.read_bytes()).hexdigest(),
    'head':str(a.head),'head_sha256':hashlib.sha256(a.head.read_bytes()).hexdigest(),
    'transplanted_objects':names},indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'red-ressha.blend'))
