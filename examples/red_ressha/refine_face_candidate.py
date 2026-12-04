"""Replace only the lower face and blue surround in an immutable baseline.

Keeps baseline lighting, all cameras, materials, moving parts and animation.
"""
from pathlib import Path
import sys,json,hashlib,argparse
sys.path.insert(0,str(Path(__file__).parent))
import bpy
import geometry as g
from head import head
from head_mounting import editable,finish_face_materials,EDIT_PREFIXES
from build_model import render,studio_camera,light

p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
p.add_argument('--no-render',action='store_true');p.add_argument('--reference-fill',action='store_true');a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
a.out.mkdir(parents=True,exist_ok=True)
baseline=Path(bpy.data.filepath);baseline_hash=hashlib.sha256(baseline.read_bytes()).hexdigest()
root=bpy.data.objects['HEAD_sculpture']
allowed={o.name for o in root.children_recursive if editable(o.name)}
def snapshot():
    result={}
    for o in [root,*root.children_recursive]:
        if editable(o.name):continue
        item={'parent':o.parent.name if o.parent else None,'matrix':[list(r) for r in o.matrix_local]}
        if o.type in ('MESH','CURVE'):
            ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
            item['mesh']=hashlib.sha256(str([(v.co[:]) for v in m.vertices]).encode()+str([tuple(f.vertices) for f in m.polygons]).encode()).hexdigest()
            ev.to_mesh_clear()
            item['materials']=[m.name for m in o.data.materials]
        result[o.name]=item
    return result
before=snapshot()
# Build fresh source geometry in a temporary scene so original names and
# protected objects do not participate in the rebuilding operation.
scene=bpy.context.scene
temp=bpy.data.scenes.new('face source sandbox');bpy.context.window.scene=temp
g.materials();temp_master=g.empty('refinement_source');newroot,_,_=head(temp_master)
newobjects=[o for o in newroot.children_recursive if editable(o.name)]
replacement=[]
for o in newobjects:
    name=o.name.split('.')[0]
    replacement.append((name,o.data.copy(),o.type,{k:o[k] for k in o.keys()}))
bpy.context.window.scene=scene
for o in list(temp.objects):bpy.data.objects.remove(o,do_unlink=True)
bpy.data.scenes.remove(temp)
for name in allowed:
    old=bpy.data.objects.get(name)
    if old:bpy.data.objects.remove(old,do_unlink=True)
for name,data,kind,props in replacement:
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.parent=root
    for k,v in props.items():o[k]=v
    # Reuse existing material datablocks, avoiding unrelated appearance changes.
    key=('face_silver' if name.startswith('FACE') else 'blue_trim' if name.startswith('blue') else
         'scarlet' if name.startswith('temple red') else 'silver_paint' if name.startswith('temple silver') else 'eyes')
    data.materials.clear();data.materials.append(bpy.data.materials[key])
finish_face_materials(root)
bpy.context.view_layer.update();after=snapshot()
assert before==after,'Protected head objects changed'
assert hashlib.sha256(baseline.read_bytes()).hexdigest()==baseline_hash
report={'baseline':str(baseline),'baseline_sha256':baseline_hash,'protected_head_objects':len(before),
        'protected_objects_unchanged':True,'allowed_changes':sorted(allowed),'camera_unchanged':True}
if a.reference_fill:
    light('Reference window fill',(-.25,-.75,.15),(0,-.08,.085),4,.50)
    bg=scene.world.node_tree.nodes['Background'];bg.inputs['Color'].default_value=(.32,.32,.32,1);bg.inputs['Strength'].default_value=.65
    report['lighting']='Head paint lookdev: neutral environment .32 at .65 plus 4 W / .50 m near-frontal window; fixed camera, same geometry for masks/clay.'
(a.out/'local-preservation.json').write_text(json.dumps(report,indent=2))
(a.out/'source-snapshot').mkdir(exist_ok=True)
for name in ('head.py','face_features.py','face_refinement.py','head_mounting.py','head_surface_details.py','face_reference_controls.py','face_patch_reference.json','head_reference_projection.json'):
    (a.out/'source-snapshot'/name).write_bytes(Path(__file__).with_name(name).read_bytes())
scene.camera=bpy.data.objects['Camera.regions.photo11']
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'head-study.blend'))
if not a.no_render:
    render(scene,scene.camera,a.out/'photo11.png',(1024,1366),48)
    close=studio_camera('Camera.face.trial',(.08,-.65,.095),(-.004,-.115,.076),90)
    render(scene,close,a.out/'mouth-close.png',(1400,1000),48)
    clay=g.material('face_trial_clay','B5BCC1',rough=.52);scene.view_layers[0].material_override=clay
    bpy.data.objects['smoke transparent curved goggles'].hide_render=True
    render(scene,close,a.out/'mouth-clay.png',(1400,1000),32)
