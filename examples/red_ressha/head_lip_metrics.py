"""Project the actual subdivided editable lip patch; no old relief functions.

The semantic patch (lower return through upper return, out to mouth corners)
is frozen by cage topology. This is a 2D envelope diagnostic, not lip likeness.
"""
from pathlib import Path
import sys,argparse,json
BASE=Path(__file__).parent

def render(out):
    import bpy
    sys.path.insert(0,str(BASE.parents[1]/'src/mechharness'))
    from blender_worker import _load_camera,_setup_camera
    config=json.loads((BASE/'head_reference_projection.json').read_text())
    _,w,h,f,p,r,t=_load_camera({'camera_path':config['camera_path']});_setup_camera(w,h,f,p,r,t)
    scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=1;scene.cycles.use_denoising=False
    scene.render.threads_mode='FIXED';scene.render.threads=4
    scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.resolution_percentage=100
    scene.render.film_transparent=False;scene.render.image_settings.file_format='PNG';scene.view_settings.view_transform='Standard'
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
    mats=[]
    for label,col in [('black',(0,0,0,1)),('white',(1,1,1,1))]:
        m=bpy.data.materials.new('lip-metric-'+label);m.use_nodes=True;nt=m.node_tree;nt.nodes.clear()
        em=nt.nodes.new('ShaderNodeEmission');em.inputs[0].default_value=col;o=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(em.outputs[0],o.inputs[0]);mats.append(m)
    for obj in scene.objects:
        if obj.type in ('MESH','CURVE'):
            obj.hide_render=obj.name=='smoke transparent curved goggles';obj.data.materials.clear();obj.data.materials.append(mats[0])
            if obj.type=='MESH':
                for poly in obj.data.polygons:poly.material_index=0
    face=bpy.data.objects['FACE_continuous_cast_sculpt'];face.data.materials.append(mats[1])
    if len(face.data.vertices)!=147:raise RuntimeError('semantic cage changed; metric correspondence must be reviewed')
    for poly in face.data.polygons:
        row,col=divmod(poly.index,6)
        if 3<=row<10 and col<3:poly.material_index=1
    scene.render.filepath=str(out/'lip-patch-mask.png');bpy.ops.render.render(write_still=True)
    (out/'lip-patch-definition.json').write_text(json.dumps({'blend':bpy.data.filepath,'rows':[3,10],'half_columns':[0,3],'meaning':'actual subdivided semantic lip editing patch, not shading-derived contour'},indent=2))

def score(out):
    import cv2,numpy as np
    d=json.loads((BASE/'face_patch_reference.json').read_text());im=cv2.imread(d['reference']);target=np.zeros(im.shape[:2],np.uint8)
    region=d['regions']['lip_envelope'] if 'lip_envelope' in d['regions'] else d['regions']['lips']
    cv2.fillPoly(target,[np.array(region['polygon'],np.int32)],255)
    raw=cv2.imread(str(out/'lip-patch-mask.png'),0);a=raw>127;b=target>127
    result={'iou':float((a&b).sum()/max(1,(a|b).sum())),'scope':'actual semantic lip envelope projection only; sections and visual review remain required','annotation_uncertainty_px':6}
    overlay=im.copy();overlay[b&~a]=(40,210,40);overlay[a&~b]=(210,40,220)
    cv2.imwrite(str(out/'lip-patch-overlay.png'),overlay[825:905,385:540]);(out/'lip-patch-metrics.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode');p.add_argument('out',type=Path);a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]);a.out.mkdir(parents=True,exist_ok=True)
    (render if a.mode=='render' else score)(a.out)
