"""Compose the three published transforms in one physical millimetre scene."""
from pathlib import Path
import json, os, shutil, sys, hashlib
import numpy as np
import fit

ROOT=Path(__file__).resolve().parents[2]
WORK=ROOT/"notes/triple"
LIVE=ROOT.parent/"toq-oh/export"
SOURCES={"g":LIVE/"scene_green_C5","b":LIVE/"scene_blue_B1","r":ROOT.parent/"red-ressha/export/scene"}
SCENE=LIVE/"scene_triple_RGB"
DRAFT=WORK/"stage"
DT=np.dtype([("normal","<f4",3),("v","<f4",(3,3)),("a","<u2")])
FRAMES=464
EVENTS=[(0,"三列烈车"),(26,"红车折叠"),(76,"双脚翻起"),
        (131,"双胸甲先翻下"),(152,"车身分开，胸甲旋正"),(194,"绿车对准宽口"),(215,"绿车横向入槽"),(247,"绿侧纵滑锁止"),
        (262,"蓝车对准宽口"),(283,"蓝车横向入槽"),(315,"蓝侧纵滑锁止"),
        (320,"红车头架翻出"),(370,"头部立起"),(401,"红车面门展开"),(423,"三车合体")]
def read(p):return json.loads(p.read_text(encoding="utf8"))
def write(p,obj):
    temp=p.with_suffix(".tmp");temp.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    os.replace(temp,p)
def put(source,target):
    if target.exists():
        if os.path.samefile(source,target) or source.read_bytes()==target.read_bytes():return
        target.unlink()
    try:os.link(source,target)
    except OSError:shutil.copyfile(source,target)
def smooth(t,a,b):
    v=float(np.clip((t-a)/(b-a),0,1));return v*v*(3.-2.*v)
def source_frame(t,a,b,first,last):
    return int(round(first+(last-first)*np.clip((t-a)/(b-a),0,1)))
def translate(v):
    mat=np.eye(4);mat[:3,3]=v;return mat
def formation_leg(local,upper,joint):
    # The independent demo uses the full 12° leg spread. The joined x4 stance
    # has the feet only a little wider than the hips.
    rel=np.linalg.inv(upper)@local
    angle=np.arctan2(rel[1,0],rel[0,0])
    delta=angle*(5./12.-1.)
    c,s=np.cos(delta),np.sin(delta)
    pivot=np.array(joint["origin"])
    rotation=np.eye(4);rotation[:2,:2]=[[c,-s],[s,c]]
    return upper@translate(pivot)@rotation@translate(-pivot)@np.linalg.inv(upper)
def red_position(t,config):
    # The single vehicle already contains its accepted folding/lifting action.
    # Raise the complete core to docking height without changing any red joint.
    mount=np.array(config["placement_mm"]["r"])
    mix=smooth(t,28,165)
    offset=np.array([105.,0.,-2.3])*(1-mix)+mount*mix
    if t<320: frame=source_frame(t,26,156,0,125)
    elif t<401: frame=source_frame(t,320,397,125,177)
    else: frame=source_frame(t,401,423,177,199)
    return frame,translate(offset)
def leg_position(key,t,config):
    sign=-1 if key=="g" else 1
    end=247 if key=="g" else 315
    mouth=config["outside_mm"];slide=config["slide_mm"]
    far=87.
    side=far*(1-smooth(t,end-78,end-53))+mouth*smooth(t,end-78,end-53)
    side*=1-smooth(t,end-52,end-32)
    along=slide*smooth(t,74,161)*(1-smooth(t,end-32,end))
    p=np.array(config["placement_mm"][key])+[50*(1-smooth(t,0,40))*sign,side*sign,along]
    shift=0 if key=="g" else 5
    # Lift before sweeping the actual toe beneath the folded ankle.
    p[2]+=12.*smooth(t,60+shift,79+shift)*(1.-smooth(t,97+shift,125+shift))
    f=source_frame(t,48+shift,131+shift,0,90) if t<131+shift else source_frame(t,131+shift,192+shift,90,168)
    latch=fit.catch_mm(key,side,along)
    return f,translate(p),latch,side,along
def hashed_mesh(path,key,source_units,folder):
    out=folder/"meshes";out.mkdir(exist_ok=True)
    if source_units==1:
        name=key+"_"+path.stem+"_"+hashlib.sha256(path.read_bytes()).hexdigest()[:9]+path.suffix
        put(path,out/name)
    else:
        raw=path.read_bytes();tri=np.frombuffer(raw,DT,offset=84).copy();tri["v"]*=source_units
        data=raw[:84]+tri.tobytes()
        name=key+"_"+path.stem+"_"+hashlib.sha256(data).hexdigest()[:10]+".stl"
        if not (out/name).exists():(out/name).write_bytes(data)
    return "meshes/"+name
def produce(folder):
    folder.mkdir(parents=True,exist_ok=True);config=read(WORK/"fit.json")
    materials,parts,tracks,meta={},{},{},{}
    for k,path in SOURCES.items():
        spec=read(path/"scene.json");anim=read(path/"animation.json")
        matrices={g:np.asarray(a).reshape(-1,4,4) for g,a in anim["tracks"].items()}
        if k=="r":
            for arr in matrices.values():arr[:,:3,3]*=100.
        materials.update({k+"_"+n:v for n,v in spec["materials"].items()})
        meta[k]={"scene":path.name,"sha256":hashlib.sha256((path/"scene.json").read_bytes()).hexdigest()}
        for g in spec["parts"]:
            name=g["id"];group=k+"_"+name;pieces=[]
            for q in g["pieces"]:
                id_=k+"_"+q["name"]
                replacement=config.get("replacements",{}).get(id_)
                mesh=Path(replacement) if replacement else path/q["mesh"]
                unit=100 if k=="r" and not replacement else 1
                rec=dict(name=id_,material=k+"_"+q["material"],mesh=hashed_mesh(mesh,k,unit,folder))
                if q.get("smooth_mesh") and not replacement and k!="r":
                    rec["smooth_mesh"]=hashed_mesh(path/q["smooth_mesh"],k,1,folder)
                pieces.append(rec)
            parts[group]=dict(id=group,pieces=pieces)
            frames=[]
            for t in range(FRAMES):
                if k=="r":
                    idx,world=red_position(t,config);local=matrices[name][idx]
                else:
                    idx,world,latch,_,_=leg_position(k,t,config)
                    local=matrices[name][idx]
                    if name in ("lower","f_nose"):
                        joint=next(j for j in spec["joints"] if j["id"]=="leg_spread")
                        local=formation_leg(matrices["lower"][idx],matrices["upper"][idx],joint)@local
                    if name in ("latch","latch_spring") and latch>0:
                        # Use the spring's measured transverse contraction and
                        # minute radial expansion from the same train.
                        rest=matrices[name][168];pressed=matrices[name][183]
                        travel=float(next(j["limits"][1] for j in spec["joints"] if j["id"]=="latch"))
                        local=rest+(pressed-rest)*(latch/travel)
                world[2,3]-=.183161*smooth(t,104,141)
                frames.append((world@local).round(10).ravel().tolist())
            tracks[group]=frames
    for p in config.get("additions",[]):
        assert p["material"] in materials,p
        rec=dict(name=p["name"],material=p["material"],mesh=hashed_mesh(Path(p["mesh"]),p["group"][0],1,folder))
        parts[p["group"]]["pieces"].append(rec)
    spec=dict(unit="mm",up="+Z",front="-X",variant="三车合体 · 红 / 绿 C5 / 蓝 B1",materials=materials,parts=list(parts.values()),source=meta)
    anim=dict(fps=24,frame_count=FRAMES,tracks=tracks,events=[dict(frame=f,name=n) for f,n in EVENTS])
    write(folder/"animation.json",anim);write(folder/"scene.json",spec)
    stations=[dict(frame=t,**{k:dict(zip(("latch","outside","slide"),leg_position(k,t,config)[2:])) for k in ("g","b")}) for t in range(FRAMES)]
    write(WORK/"stations.json",stations)
    print(folder,len(parts),sum(len(g["pieces"]) for g in parts.values()),flush=True)
if __name__=="__main__":produce(SCENE if "live" in sys.argv[1:] else DRAFT)
