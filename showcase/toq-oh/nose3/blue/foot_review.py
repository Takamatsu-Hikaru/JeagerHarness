"""Read back the foot solids and render orthographic construction views without the Studio."""
import argparse
import json
from itertools import combinations
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import foot

OUT=foot.ROOT/"notes/nose3/Blue/F"
PALETTE={'body':(36,81,157),'grey':(115,127,139),'white':(232,233,222),'black':(37,42,52),'lamp':(255,177,46),
         'glass':(45,53,65),'pane_recess':(27,33,39),'grey_pebble':(121,144,158),'pin':(92,92,97),
         'axle_steel':(68,64,60)}
def polygons(items,extra=[]):
    allv=[];alls=[];allc=[]
    for name,s,mat in items+extra:
        m=s.to_mesh();v=m.vert_properties[:,:3];f=m.tri_verts
        ids=np.asarray(m.face_id).astype(int)
        palette=np.array([PALETTE.get(k,(147,150,154)) for k in foot.MAT])
        if name.startswith(('bonnet_','short_','cheek_cradle_')) or name.endswith(('door_leaf','window_rim')):
            color=palette[np.where((ids>=50000)&(ids<50000+len(palette)),ids-50000,foot.MAT.index(mat))]
        else:color=np.tile(PALETTE.get(mat,(147,150,154)),(len(f),1))
        xyz=v[f];normal=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]);normal/=np.maximum(1e-10,np.linalg.norm(normal,axis=1)[:,None])
        allv.append(xyz);alls.append(normal);allc.append(color)
    return np.concatenate(allv),np.concatenate(alls),np.concatenate(allc)

def drawview(poly,eye,up,size,clay=False):
    tris,n,col=poly;eye=np.array(eye,dtype=float);eye/=np.linalg.norm(eye);u=np.array(up,dtype=float);u-=eye*(u@eye);u/=np.linalg.norm(u);r=np.cross(u,eye)
    xy=np.stack((tris@r,-tris@u),axis=-1)
    lo=xy.min(axis=(0,1));hi=xy.max(axis=(0,1));scale=min((size[0]-30)/(hi-lo)[0],(size[1]-30)/(hi-lo)[1])
    q=np.round((xy-(hi+lo)/2)*scale+np.array(size)/2).astype(int)
    d=(tris.mean(1)@eye);vis=np.flatnonzero(n@eye>1e-5)
    if clay:col=np.tile((184,184,179),(len(col),1))
    light=.55+.36*np.maximum(0,n@(np.array([-.37,.35,.858])))+.12*(n@eye)
    rgb=np.clip(col*light[:,None],0,255).astype(int)
    im=Image.new('RGB',size,'#e5e8e8');g=ImageDraw.Draw(im)
    for ix in vis[np.argsort(d[vis])]:
        g.polygon([tuple(p) for p in q[ix]],tuple(rgb[ix]))
    return im

def fixed_interface():
    from trimesh import load_mesh
    export=foot.ROOT.parent/'toq-oh/export'
    published=export/'scene_blue_B1'
    scene=published if (published/'scene.json').is_file() else export/'scene_green_C5'
    parts=json.loads((scene/'scene.json').read_text(encoding='utf8'))['parts']
    lower=next(r for r in parts if r['id']=='lower')
    out=[]
    for rec in lower['pieces']:
        if not rec['name'].startswith(('fixed_block','foot_pin','a__')):continue
        mesh=load_mesh(scene/rec['mesh'])
        m=foot.md.Mesh(np.array(mesh.vertices,dtype=np.float32),np.array(mesh.faces,dtype=np.uint32));m.merge()
        s=foot.M(m)
        if scene!=published:s=s.mirror((0,1,0))
        s=s ^ foot.geo.box((-31,-24,-2),(57.4,24,55))
        if not s.is_empty():out.append((rec['name'],s,rec['material']))
    return out

def run():
    ap=argparse.ArgumentParser();ap.add_argument('--name',default='first');args=ap.parse_args()
    root=OUT/args.name;sol=root/'solids';sol.mkdir(parents=True,exist_ok=True)
    items=foot.build();out=[];b=[]
    for n,s,m in items:
        me=s.to_mesh();np.savez_compressed(sol/(n+'.npz'),v=me.vert_properties[:,:3],f=me.tri_verts,face_id=me.face_id)
        out.append(dict(name=n,volume_mm3=s.volume(),triangles=s.num_tri(),material=m));b.append(np.array(s.bounding_box()).reshape(2,3))
    hits=[]
    for (i,(a,s,_)),(j,(c,t,_)) in combinations(enumerate(items),2):
        if np.all(b[i][0]<=b[j][1]) and np.all(b[j][0]<=b[i][1]):
            u=s^t
            if u.volume()>1e-5:hits.append((a,c,u.volume(),u.bounding_box()))
    (root/'closed_solids.json').write_text(json.dumps(dict(parts=out,overlap=hits),indent=1),'utf8')
    print("closed",len(items),"internal intersections",[(a,c,round(v,5)) for a,c,v,_ in hits],flush=True)
    fixed=fixed_interface()
    ref=root/'fixed_interface';ref.mkdir(exist_ok=True)
    for name,s,material in fixed:
        mesh=s.to_mesh()
        np.savez_compressed(ref/(name+'.npz'),v=mesh.vert_properties[:,:3],f=mesh.tri_verts,material=material)
    p=polygons(items,fixed);ims=[]
    for label,eye,up in [('flank',(0,1,0),(0,0,1)),('top',(0,0,1),(-1,0,0)),('face',(-1,0,.25),(0,0,1)),('oblique',(-1,1,.7),(0,0,1))]:
        im=drawview(p,eye,up,(800,550));im.save(root/(label+'.png'));im.thumbnail((442,304));ims.append(im)
    sheet=Image.new('RGB',(884,608),'white')
    for i,im in enumerate(ims):sheet.paste(im,((i%2)*442,(i//2)*304))
    sheet.save(root/'four_views.jpg',quality=94)

if __name__=='__main__':run()
