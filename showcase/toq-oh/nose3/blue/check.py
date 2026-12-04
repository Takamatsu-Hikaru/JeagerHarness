"""Check shipped blue meshes, motion, and engagement with the actual yellow arm."""
from pathlib import Path
import sys,json
import numpy as np
import assemble_blue as assembly
sys.path.append(str(assembly.ROOT/"nose3/chest"))
import verify_motion as motion
import verify_carriage as carriage
import mating

OUT=assembly.STUDY/"checks"
OUT.mkdir(exist_ok=True)

def parts():
    collection={}
    for p in motion.registry(assembly.BLUE):
        if p.group not in ("f_nose","s_nose"):
            collection[p.name]=carriage.StlPart(p.name,p.group,p.path)
    for end,group in (("F","f_nose"),("S","s_nose")):
        folder=assembly.BUILD/end
        manifest=assembly.read(folder/"manifest.json")
        facets=[]
        for r in manifest["solids"]:
            p=motion.Part(r["name"],group,folder/r["file"]);collection[p.name]=p
            with np.load(p.path) as dat:facets.append(dat["v"][dat["f"]])
        disk=[motion.triangles(p.path) for p in motion.registry(assembly.BLUE) if p.group==group]
        assert motion.triangle_digest(facets)==motion.triangle_digest(disk),end
    return collection

def report(task,data,ok):
    data.update(passed=bool(ok))
    assembly.write(OUT/(task+".json"),data)
    print(task,ok,flush=True)
    if not ok:raise SystemExit(2)

def capture(label,moving,peers,track,threshold=motion.VOLUME_TOL):
    item=motion.contact_scan(label,moving,peers,track,gap=.08)
    item["penetrations"]=[c for c in item.pop("contacts") if c["volume_mm3"]>threshold]
    print(label,item["counts"],len(item["penetrations"]),flush=True)
    return item

def check(task):
    allp=parts()
    alone=motion.tracks(assembly.read(assembly.BLUE/"animation.json"))
    if task=="body":
        peers={k:p for k,p in allp.items() if p.group not in ("f_nose","s_nose")}
        old=dict(peers)
        for g,rows in assembly.read(assembly.BUILD/"body/manifest.json").items():
            for q in rows:
                old[q["name"]]=carriage.StlPart(q["name"],g,assembly.BUILD/"body"/q["baseline"])
        changed=sorted(k for k in peers if peers[k].path.name!=old[k].path.name)
        r=carriage.scan(changed,peers,old,alone,{})
        # Read the A grey bore from the two outer faces of the shipped solid.
        x,z=48.3*1.16,22.8*1.16
        shape=peers["a__grey"].shape
        rays={str(sign):[list(h.position) for h in shape.ray_cast((x,24*sign,z),(x,0,z))] for sign in (1,-1)}
        r.update(changed=changed,a_bore_rays=rays)
        report(task,r,not r["positive_intersections"])
    elif task=="ends":
        findings={}
        for group in ("f_nose","s_nose"):
            moving=[p for p in allp.values() if p.group==group]
            peers=[p for p in allp.values() if p.group!=group]
            r=capture(group,moving,peers,alone)
            r["within_end"]=motion.self_intersections(moving)
            findings[group]=r
        report(task,findings,all(not r["penetrations"] and not r["within_end"] for r in findings.values()))
    elif task=="dock":
        tr=motion.tracks(assembly.read(assembly.PAIR/"animation.json"))
        track={k.removeprefix("b_"):v for k,v in tr.items()}
        yellow=[carriage.StlPart(p.name,p.group,p.path) for p in motion.registry(assembly.PAIR) if p.group.startswith("y_")]
        actual={p.name:p for p in yellow}
        frame=149
        placement=np.linalg.inv(track["upper"][frame])@track["y_shoulder"][frame]
        cast=actual["y_shoulder_casting__grey_joint"].shape.transform(placement[:3]).mirror((0,1,0))
        site=np.asarray(assembly.read(assembly.ROOT/"notes/nose3/N3C/chest/mating/assembly_manifest.json")["female_D_head_face"])
        seat=mating.retention(cast,allp["arm_clip__copper"].shape.mirror((0,1,0)),allp["d__body"].shape.mirror((0,1,0)),site)
        scans=[]
        for g in sorted({p.group for p in yellow}):
            scans.append(capture(g,[p for p in yellow if p.group==g],list(allp.values()),track,.002))
        passed=not any(s["penetrations"] for s in scans) and seat["locked_reverse_control_mm3"]>.1 and seat["released_reverse_control_mm3"]<.002 and seat["forward_stop_overtravel_0p35_mm3"]>1
        report(task,dict(frame=frame,frames=len(track["upper"]),crossing_threshold_mm3=.002,scans=scans,seat=seat),passed)

if __name__=="__main__":check(sys.argv[1])
