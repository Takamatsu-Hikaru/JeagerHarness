"""Actual CPU ONNX depth / prompted segmentation, saved as auxiliary evidence.

Depth is relative inverse depth, not a physical measurement of reflective paint.
Prompts and crops remain explicit and outputs are never used as ground truth.
"""
from pathlib import Path
import argparse,json,hashlib
import cv2
import numpy as np
import onnxruntime as ort

p=argparse.ArgumentParser();p.add_argument('manifest',type=Path);p.add_argument('out',type=Path)
p.add_argument('--models',type=Path,default=Path('D:/cadjeagerbench-runtime/vision-models'))
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
op=ort.SessionOptions();op.intra_op_num_threads=2;op.inter_op_num_threads=1
op.enable_mem_pattern=False
def session(name):return ort.InferenceSession(str(a.models/name),sess_options=op,providers=['CPUExecutionProvider'])
cases=json.loads(a.manifest.read_text(encoding='utf8'))
depth=session('depth_anything_v2_vits.onnx');record=[]
for c in cases:
    im=cv2.imdecode(np.fromfile(c['path'],np.uint8),cv2.IMREAD_COLOR)
    x0,y0,x1,y1=c['crop'];im=im[y0:y1,x0:x1];h,w=im.shape[:2]
    inp=cv2.cvtColor(cv2.resize(im,(518,518),interpolation=cv2.INTER_CUBIC),cv2.COLOR_BGR2RGB)/255.
    inp=((inp-np.array([.485,.456,.406]))/np.array([.229,.224,.225])).transpose(2,0,1)[None].astype('float32')
    d=depth.run(None,{depth.get_inputs()[0].name:inp})[0].squeeze()
    d=cv2.resize(d,(w,h),interpolation=cv2.INTER_CUBIC)
    name=c['name'];np.save(a.out/(name+'-relative-depth.npy'),d)
    lo,hi=np.percentile(d,[2,98]);vis=np.uint8(np.clip((d-lo)/(hi-lo),0,1)*255)
    cv2.imwrite(str(a.out/(name+'-depth.png')),cv2.applyColorMap(vis,cv2.COLORMAP_INFERNO))
    cv2.imwrite(str(a.out/(name+'-input.png')),im)
    record.append({'name':name,'path':c['path'],'image_sha256':hashlib.sha256(Path(c['path']).read_bytes()).hexdigest(),'crop':c['crop'],'relative_depth_percentiles':[float(lo),float(hi)]})
    print('depth',name,flush=True)
del depth
encoder=session('mobile_sam_image_encoder.onnx');decoder=session('sam_mask_decoder_multi.onnx')
for c,r in zip(cases,record):
    if not c.get('prompts'):continue
    im=cv2.imread(str(a.out/(c['name']+'-input.png')));h,w=im.shape[:2]
    scale=1024/max(h,w);nh,nw=int(h*scale+.5),int(w*scale+.5)
    rgb=cv2.cvtColor(cv2.resize(im,(nw,nh)),cv2.COLOR_BGR2RGB).astype('float32')
    emb=encoder.run(None,{'input_image':rgb})[0]
    r['segments']=[]
    for pr in c['prompts']:
        coords=np.array(pr['points']+ [pr['box'][:2],pr['box'][2:]],dtype='float32')
        coords-=np.array(c['crop'][:2]);coords*=np.array([nw/w,nh/h])
        labels=np.array([pr['labels']+[2,3]],dtype='float32')
        outputs=decoder.run(None,{'image_embeddings':emb,'point_coords':coords[None],'point_labels':labels,
            'mask_input':np.zeros((1,1,256,256),np.float32),'has_mask_input':np.zeros(1,np.float32),'orig_im_size':np.array([h,w],np.float32)})
        masks,scores=outputs[:2];idx=int(np.argmax(scores[0]));mask=masks[0,idx]>0
        base=c['name']+'-'+pr['name'];cv2.imwrite(str(a.out/(base+'-sam.png')),mask.astype('uint8')*255)
        overlay=im.copy();overlay[mask]=(overlay[mask]*.55+np.array([50,220,80])*.45).astype('uint8')
        cv2.imwrite(str(a.out/(base+'-sam-overlay.png')),overlay)
        r['segments'].append({'prompt':pr,'selected_index':idx,'predicted_iou':float(scores[0,idx]),'pixels':int(mask.sum()),'warning':'model confidence, not measured IoU'})
        print('sam',base,r['segments'][-1]['predicted_iou'],flush=True)
(a.out/'inference.json').write_text(json.dumps({'cases':record,'models':json.loads((a.models/'sources.json').read_text()),'depth_units':'relative inverse depth; each crop independently inferred','use':'diagnostic only; human reviewed against two source photos'},indent=2))
