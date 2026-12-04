import numpy as np, json
from PIL import Image, ImageDraw
from scipy.spatial.transform import Rotation as Rot
def read_points(path):
    with open(path,'rb') as s:
        h=[]
        for line in s:
            h.append(line.decode('ascii').strip())
            if h[-1]=='end_header': break
        n=int(h[2].split()[-1])
        return np.fromfile(s,dtype=[("xyz","<f4",(3,)),("rgb","u1",(3,))])["xyz"].astype(float)
keys={k['f']:k for k in json.load(open('shots/l4_car01/sfm/keys_0.json'))}
car=np.load('shots/l4_car01/align/car_verts.npy')
rng=np.random.default_rng(1); car=car[rng.choice(len(car),5000,replace=False)]
def euler_xyz_deg(r): return Rot.from_euler('XYZ', r, degrees=True).as_matrix()
def project(P, loc, Reul, lens=52.45, sensor=36.0, W=1280, H=564):
    R=euler_xyz_deg(Reul); v=(P-loc)@R; depth=-v[:,2]
    tx=(lens/(sensor/2)); ty=(lens/(sensor/2*(H/W)))
    px=W/2 + (W/2)*(v[:,0]/np.maximum(depth,1e-9))/tx
    py=H/2 - (H/2)*(v[:,1]/np.maximum(depth,1e-9))/ty
    return px,py,depth
cands=json.load(open('shots/l4_car01/align/candidates.json'))
frames=[2200,2222,2250,2266]
W,H=1280,564
for ci,c in enumerate(cands):
    s= c['scale']; R=np.array(c['R']); t=np.array(c['t'])
    sheet=Image.new('RGB',(W, 2*282),(10,10,10))
    for k,f in enumerate(frames):
        im=Image.open(f'shots/l4_car01/ref/{f:04d}.jpg').convert('RGB').resize((640,282))
        dr=ImageDraw.Draw(im)
        Ps=(s*(R@car.T).T)+t
        kk=keys[min(keys,key=lambda q:abs(q-f))]
        px,py,dep=project(Ps, np.array(kk['loc']), kk['rot'])
        ok=(dep>0)&(px>=0)&(px<1280)&(py>=0)&(py<564)
        for x,y,dd in zip(px[ok],py[ok],dep[ok]):
            x2=x*0.5; y2=y*0.5
            col=(255,120,40) if dd<60 else (80,200,255)
            dr.ellipse((x2-1,y2-1,x2+1,y2+1),fill=col)
        dr.text((5,5),f'cand {ci} f{f} sc {c["score"]:.2f} s {s:.2f}',fill=(255,255,0))
        sheet.paste(im,((k%2)*640,(k//2)*282))
    sheet.save(f'shots/l4_car01/align/proj_cand{ci}.jpg',quality=88)
print('ok')
