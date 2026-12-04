"""Frozen-reference material/part masks on the current native geometry.

Nose/lip shape functions from the old generator are deliberately not used to
classify the rebuilt face. Their 3D shape is checked by actual sections and
reference images, not inferred from a retired procedural function.
"""
from pathlib import Path
import sys,argparse,json,hashlib
BASE=Path(__file__).parent

def regions():
    ref=json.loads((BASE/'face_regions.json').read_text())
    data=dict(ref['regions']);patch=json.loads((BASE/'face_patch_reference.json').read_text())
    data['blue_chin']={**patch['regions']['blue_chin'],'prefixes':['blue chin frame']}
    return ref,data

def render(out):
    import bpy
    sys.path.insert(0,str(BASE.parents[1]/'src/mechharness'))
    from blender_worker import _load_camera,_setup_camera
    ref,data=regions();source=Path(bpy.data.filepath)
    camera=json.loads((BASE/'head_reference_projection.json').read_text())['camera_path']
    _,w,h,f,p,r,t=_load_camera({'camera_path':camera});_setup_camera(w,h,f,p,r,t)
    scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=1
    scene.cycles.use_denoising=False;scene.render.resolution_x=w;scene.render.resolution_y=h
    scene.render.resolution_percentage=100;scene.render.pixel_aspect_x=1;scene.render.pixel_aspect_y=1
    scene.render.use_border=False;scene.render.film_transparent=False
    scene.render.image_settings.file_format='PNG';scene.view_settings.view_transform='Standard'
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
    mats=[]
    for label,col in [('black',(0,0,0,1)),('white',(1,1,1,1))]:
        m=bpy.data.materials.new('checkpoint-mask-'+label);m.use_nodes=True;nt=m.node_tree;nt.nodes.clear()
        em=nt.nodes.new('ShaderNodeEmission');em.inputs[0].default_value=col
        dest=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(em.outputs[0],dest.inputs['Surface']);mats.append(m)
    objects=[o for o in scene.objects if o.type in ('MESH','CURVE')]
    for name,item in data.items():
        for o in objects:
            o.hide_render=any(o.name.startswith(s) for s in item.get('hide',[]))
            o.data.materials.clear();o.data.materials.append(mats[int(any(o.name.startswith(s) for s in item['prefixes']))])
            for poly in getattr(o.data,'polygons',[]):poly.material_index=0
        scene.render.filepath=str(out/(name+'-mask.png'));bpy.ops.render.render(write_still=True)
    (out/'provenance.json').write_text(json.dumps({'blend':str(source),'blend_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
        'camera':camera,'reference_sha256':hashlib.sha256(Path(ref['reference']).read_bytes()).hexdigest(),
        'annotation_sha256':hashlib.sha256((BASE/'face_regions.json').read_bytes()).hexdigest(),
        'scope':'native material/part projections only; no lip/nose function score'},indent=2))

def score(out):
    import cv2,numpy as np
    ref,data=regions();image=cv2.imread(ref['reference']);h,w=image.shape[:2];result={}
    for name,item in data.items():
        target=np.zeros((h,w),np.uint8);cv2.fillPoly(target,[np.array(item['polygon'],np.int32)],255)
        for hole in item.get('holes',[]):cv2.fillPoly(target,[np.array(hole,np.int32)],0)
        raw=cv2.imread(str(out/(name+'-mask.png')),0)
        if raw is None:raise RuntimeError('missing actual mask '+name)
        pred=raw>127;truth=target>127
        pe=cv2.morphologyEx(pred.astype('uint8'),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0
        te=cv2.morphologyEx(truth.astype('uint8'),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0
        pd=cv2.distanceTransform((~pe).astype('uint8'),cv2.DIST_L2,5);td=cv2.distanceTransform((~te).astype('uint8'),cv2.DIST_L2,5)
        result[name]={'iou':float((pred&truth).sum()/max(1,(pred|truth).sum())),
            'boundary_px':float((pd[te].mean()+td[pe].mean())/2)}
        overlay=image.copy();overlay[truth&~pred]=(40,210,40);overlay[pred&~truth]=(210,40,220)
        cv2.imwrite(str(out/(name+'-overlay.png')),overlay[360:980,230:780])
        if name=='silver_face':
            rows={}
            for label,y in [('nasal_base',833),('mouth_corner',867),('lower_cheek',909)]:
                row={}
                for key,m in [('reference',truth),('candidate',pred)]:
                    xs=np.flatnonzero(m[y]);row[key]=[int(xs[0]),int(xs[-1]),int(xs[-1]-xs[0])] if len(xs) else None
                rows[label]=row
            result[name]['cross_section_widths_px']=rows
    report={'scope':'frozen 2D part/material boundaries; not a 3D likeness percentage','regions':result}
    (out/'metrics.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['render','score']);p.add_argument('out',type=Path);a=p.parse_args(args)
    a.out.mkdir(parents=True,exist_ok=True)
    (render if a.mode=='render' else score)(a.out)
