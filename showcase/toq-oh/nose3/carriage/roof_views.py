"""Render photographed roof elevations alongside the corresponding solid-model views."""
from pathlib import Path
import json
import sys

import numpy as np
from numba import njit
from PIL import Image,ImageDraw,ImageFont

import roof

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'nose3/chest'))
from mating import read_solid
BASE=ROOT.parent/'toq-oh/export/scene_green_S_final'
OUT=ROOT/'notes/nose3/N3C/carriage/roof'
PHOTOS=ROOT/'notes/blue_green/blueprint'


@njit
def raster(xy,dep,colors,buffer,canvas):
    h,w=buffer.shape
    for i in range(len(xy)):
        a,b,c=xy[i]
        n=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if abs(n)<1e-8:continue
        for y in range(max(0,int(np.floor(min(a[1],b[1],c[1])))),min(h,int(np.ceil(max(a[1],b[1],c[1])))+1)):
            for x in range(max(0,int(np.floor(min(a[0],b[0],c[0])))),min(w,int(np.ceil(max(a[0],b[0],c[0])))+1)):
                xx,yy=x+.5-a[0],y+.5-a[1]
                v=(xx*(c[1]-a[1])-yy*(c[0]-a[0]))/n
                t=((b[0]-a[0])*yy-(b[1]-a[1])*xx)/n
                if v<-.000001 or t<-.000001 or v+t>1.000001:continue
                z=dep[i,0]+v*(dep[i,1]-dep[i,0])+t*(dep[i,2]-dep[i,0])
                if z>buffer[y,x]:
                    buffer[y,x]=z;canvas[y,x]=colors[i]


def render(parts,xlim,zmax,side,tilt,size):
    phi=np.radians(tilt);yaw=np.radians(0 if tilt>65 else -8.5)
    forward=np.array([np.sin(yaw)*np.cos(phi),side*np.cos(yaw)*np.cos(phi),np.sin(phi)])
    right=np.array([np.cos(yaw),-side*np.sin(yaw),0])
    up=np.array([-np.sin(yaw)*np.sin(phi),-side*np.cos(yaw)*np.sin(phi),np.cos(phi)])
    center=np.array([np.mean(xlim),0,0])
    w,h=size
    zspan=((31.45 if tilt<65 else 32.8)*1.16,zmax)
    corners=np.array([[x,y,z] for x in xlim for y in (-19.65,19.65) for z in zspan])-center
    vlimits=corners@up;ulimits=corners@right
    k=min((w-22)/np.ptp(ulimits),(h-14)/np.ptp(vlimits))
    origin=np.array([w*.5-k*ulimits.mean(),h*.5+k*vlimits.mean()])
    canvas=np.full((h,w,3),246,np.uint8)
    depth=np.full((h,w),-1000.,np.float64)
    light=np.array([-.48,side*.46,.78]);light/=np.linalg.norm(light)
    for name,m in parts.items():
        mesh=m.to_mesh64()
        v=mesh.vert_properties[:,:3];f=np.asarray(mesh.tri_verts,dtype=int);tri=v[f]
        select=((tri[:,:,2].max(1)>29.2*1.16)&(tri[:,:,0].max(1)>xlim[0]-1)&(tri[:,:,0].min(1)<xlim[1]+1))
        f=f[select];tri=v[f]
        if not len(tri):continue
        norm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        norm/=np.maximum(np.linalg.norm(norm,axis=1)[:,None],1e-12)
        lum=.48+.48*np.maximum(0,norm@light)+.07*np.maximum(0,norm@forward)
        base={'black':(70,71,71),'grey_light':(201,202,202),'body':(182,183,180)}[name.split('__')[-1]]
        colors=np.asarray(np.clip(lum[:,None]*base,0,255),np.uint8)
        projected=np.column_stack((((v-center)@right)*k,-((v-center)@up)*k))+origin
        raster(projected[f],(v@forward)[f],colors,depth,canvas)
    mask=depth>-999
    ambient=np.zeros(depth.shape)
    count=0
    for mm in (.43,1.05,2.15):
        step=max(1,round(k*mm))
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1)):
            delta=np.roll(depth,(dy*step,dx*step),(0,1))-depth
            ambient+=np.clip((delta-.35*mm)/2.5,0,1)
            count+=1
    canvas[mask]=(canvas[mask]*(1-.60*ambient[mask,None]/count)).astype(np.uint8)
    return Image.fromarray(canvas)


def fonts(n):
    return ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',n)


def paired_board(all_old,all_new,view):
    cw,rh=530,215
    board=Image.new('RGB',(3*cw+60,4*rh+100),'#f6f6f6');p=ImageDraw.Draw(board)
    side,tilt,label= {'top':(-1,84,'顶面'),'right':(1,12,'螺钉窝一侧'),'left':(-1,10,'压线一侧')}[view]
    p.text((20,12),'绿烈车 A—D   '+label,fill='#232522',font=fonts(29))
    for i,title in enumerate(('实物照片','S4 灰模','修订灰模')):
        p.text((28+i*cw,61),title,fill='#323930',font=fonts(20))
    for idx,car in enumerate('abcd'):
        y=97+idx*rh
        p.text((4,y+5),car.upper(),fill='#253529',font=fonts(25))
        photo=Image.open(PHOTOS/f'g_{view}_{car}_clean.png').convert('RGB')
        if view!='top':
            photo=photo.crop((0,.07*photo.height,photo.width,.56*photo.height))
        else:
            photo=photo.crop((0,.045*photo.height,photo.width,.955*photo.height))
        photo.thumbnail((cw-34,rh-10),Image.Resampling.LANCZOS)
        board.paste(photo,(32+(cw-34-photo.width)//2,y+(rh-photo.height)//2))
        x0,x1={'a':(49.0,111.9),'b':(112.0,172.5),'c':(182,208),'d':(213,308)}[car]
        for j,source in enumerate((all_old,all_new)):
            sub={k:v for k,v in source.items() if k.startswith(car+'__')}
            zmax=max(m.bounding_box()[5] for m in sub.values())
            im=render(sub,(1.16*x0,1.16*x1),zmax,side,tilt,(cw-6,rh-8))
            board.paste(im,((j+1)*cw+26,y+3))
        p.line((18,y+rh-1,3*cw+38,y+rh-1),fill='#d0d3ce')
    board.save(OUT/f'{view}.jpg',quality=94,subsampling=0)


def elevation(m,origin,end):
    return [[round(q,3) for q in hit.position] for hit in m.ray_cast(origin,end)]


def protected_rays(car,before,after):
    x0,x1={'a':(35,111.8),'b':(112.3,172.2),'c':(182.4,207.7),'d':(213.2,307.7)}[car]
    rays=[((x*1.16,-23,z*1.16),(x*1.16,23,z*1.16))
          for x in np.arange(x0+.21,x1,2.11) for z in np.arange(3.81,28.55,2.17)]
    if car=='a':
        rays.extend(((x*1.16,y,60),(x*1.16,y,0))
                    for x in np.arange(35.27,49.18,1.31) for y in np.arange(-18.08,18.1,1.81))
    if car=='d':
        rays.extend(((x*1.16,y,60),(x*1.16,y,0))
                    for x in np.arange(270.21,307.7,1.17) for y in np.arange(-16.45,16.5,1.53))
    changed=0;max_error=0;first=[]
    for a,b in rays:
        def hits(m):
            p=sorted(np.linalg.norm(np.array(v.position)-a) for v in m.ray_cast(a,b))
            return np.array([d for i,d in enumerate(p) if i==0 or d-p[i-1]>.0001])
        u,v=hits(before),hits(after)
        miss=len(u)!=len(v)
        error=0 if miss or not len(u) else float(np.max(np.abs(u-v)))
        max_error=max(max_error,error)
        if miss or error>.0008:
            changed+=1
            if len(first)<2:first.append(dict(ray=[a,b],old=u.tolist(),new=v.tolist()))
    return dict(count=len(rays),changed=changed,max_matched_position_delta_mm=max_error,first_mismatches=first)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    old={};new={};report={}
    for group in json.loads((BASE/'scene.json').read_text())['parts'][:2]:
        d={}
        for piece in group['pieces']:
            n=piece['name']
            if n in [f'{c}__{m}' for c in 'abcd' for m in ('body','black','grey_light')]:
                d[n]=read_solid(BASE/piece['mesh'])
        old.update(d);new.update(roof.build(group['id'],d))
    for car in 'abcd':
        n=car+'__body';m=new[n];before=roof.physical(old[n])
        _,_,_,head=roof.tooling(car)
        xy={'a':(105.5,35.08),'b':(127.95,34.75),'c':(200.55,34.95),'d':(224.75,34.93)}[car]
        x,z=np.array(xy)*1.16
        report[car]=dict(valid=str(m.status()),max_z_old=before.bounding_box()[5],max_z_new=m.bounding_box()[5],
                         geometry_remaining_in_screw_head=(m^head).volume(),protected=protected_rays(car,before,m),
                         positive_Y_to_center=elevation(m,(x,24,z),(x,0,z)),
                         screw_front=elevation(head,(x+.6,24,z+.34),(x+.6,0,z+.34)))
    for v in ('top','right','left'):paired_board(old,new,v)
    (OUT/'geometry.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report,indent=1))


if __name__=='__main__':
    main()
