"""Fixed-light close-up, clay and actual sampled-grid inspection, no video."""
from pathlib import Path
import sys,argparse
sys.path.insert(0,str(Path(__file__).parent))
import bpy
from build_model import studio_camera,render
from geometry import material,pipe
p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--clay-only',action='store_true')
p.add_argument('--grid-only',action='store_true')
p.add_argument('--photo-only',action='store_true')
p.add_argument('--quick',action='store_true')
p.add_argument('--clean',action='store_true')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene;scene.cycles.use_denoising=False
if a.clean:
    scene.cycles.use_denoising=True
    scene.cycles.denoising_use_gpu=False
    scene.cycles.denoiser='OPENIMAGEDENOISE'
if a.photo_only:
    render(scene,bpy.data.objects['Camera.regions.photo11'],a.out/'photo11.png',(1024,1366),64)
    sys.exit(0)
camera=studio_camera('Camera.face.polish',(.08,-.65,.095),(-.004,-.115,.076),90)
if a.quick:
    render(scene,camera,a.out/'mouth-close.png',(960,686),48)
    clay=material('polish_clay','B5BCC1',rough=.52);scene.view_layers[0].material_override=clay
    bpy.data.objects['smoke transparent curved goggles'].hide_render=True
    render(scene,camera,a.out/'mouth-clay.png',(960,686),32)
    sys.exit(0)
if not a.clay_only and not a.grid_only:
    render(scene,camera,a.out/'mouth-close.png',(1200,857),96)
    side=studio_camera('Camera.face.oblique',(.40,-.68,.16),(0,-.10,.11),78)
    render(scene,side,a.out/'face-oblique.png',(1000,1000),64)
clay=material('polish_clay','B5BCC1',rough=.52);scene.view_layers[0].material_override=clay
bpy.data.objects['smoke transparent curved goggles'].hide_render=True
if not a.grid_only:render(scene,camera,a.out/'mouth-clay.png',(1200,857),64)
if not a.clay_only:
    # Every eighth original row/column; these are native vertex coordinates,
    # not a separately drawn control cage or a smoothed illustration.
    scene.view_layers[0].material_override=None
    for o in bpy.context.scene.objects:
        if o.type in ('MESH','CURVE'):
            o.data.materials.clear();o.data.materials.append(clay)
    wire=material('sampled_mesh_wire','2A4559',rough=.6)
    face=bpy.data.objects['FACE_continuous_cast_sculpt'];verts=face.data.vertices
    for j in range(0,241,8):
        pts=[tuple(verts[j*193+i].co+__import__('mathutils').Vector((0,-.012,0))) for i in range(193)]
        pipe('sampled native row',pts,.012,'sampled_mesh_wire',face.parent)
    for i in range(0,193,8):
        pts=[tuple(verts[j*193+i].co+__import__('mathutils').Vector((0,-.012,0))) for j in range(241)]
        pipe('sampled native column',pts,.012,'sampled_mesh_wire',face.parent)
    render(scene,camera,a.out/'face-grid.png',(1200,857),48)
