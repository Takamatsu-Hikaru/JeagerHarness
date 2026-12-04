"""Read both final Studio datasets and compare the complete Pink asset and socket tracks."""
import argparse
from pathlib import Path
import hashlib
import json

import numpy as np


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.file_digest(path.open("rb"),"sha256").hexdigest()


def listing(scene):
    return {p["name"]:p["mesh"] for part in scene["parts"] for p in part["pieces"]}


def verify(mating,combined,solo):
    m=read(mating/"assembly_manifest.json")
    orig=Path(m["input_pink_scene"]);base=Path(m["input_green_scene"])
    c,s,p,g=[read(d/"scene.json") for d in (combined,solo,orig,base)]
    ca,sa,pa,ga=[read(d/"animation.json") for d in (combined,solo,orig,base)]
    cf,sf,pf,gf=[listing(x) for x in (c,s,p,g)]
    for name,mesh in pf.items():
        assert digest(combined/cf["p_"+name])==digest(orig/mesh),name
    replaced={op["replace"] for op in m["green_mould_replacements"] if "replace" in op}
    removed={op["remove"] for op in m["green_mould_replacements"] if "remove" in op}
    assert not removed.intersection(sf)
    for name in sf:
        assert digest(solo/sf[name])==digest(combined/cf["g_"+name]),name
        if name not in replaced:assert digest(solo/sf[name])==digest(base/gf[name]),name
    assert s["source"]["revision"]==g["source"]["revision"]==c["source"]["green_revision"]["revision"]
    assert sa["events"]==ga["events"] and sa["tracks"]["arm_clip"]==sa["tracks"]["upper"]
    assert all(ga["tracks"][group]==t for group,t in sa["tracks"].items() if group!="arm_clip")
    T=lambda values:np.array(values,dtype=float).reshape(4,4)
    root=T(m["green_upper_to_studio_world"])
    anchor=np.array(m["female_D_head_face"]);tip=np.array(m["male_Pink_face_in_native_ARM"])
    rigid=np.eye(4);rigid[:3,3]=anchor-tip
    max_pose_error=0.
    for v in m["relative_motion"]:
        i=v["frame"]
        shift=rigid.copy();shift[1,3]-=v["remaining_mm"]
        for group,tr in pa["tracks"].items():
            expected=root@shift@T(tr[v["pink_source_frame"]])
            max_pose_error=max(max_pose_error,float(np.abs(expected-T(ca["tracks"]["p_"+group][i])).max()))
    assert max_pose_error<1e-7
    assert len(ca["events"])==9 and ca["events"][-1]["name"]=="空座弹齿回位"
    assert len(m["relative_motion"])==ca["frame_count"]
    result=dict(revision=g["source"]["revision"],combined_groups=len(c["parts"]),combined_meshes=len(cf),
                solo_groups=len(s["parts"]),solo_meshes=len(sf),combined_frames=ca["frame_count"],
                solo_frames=sa["frame_count"],pink_meshes_SHA256_equal_to_original=len(pf),
                green_meshes_SHA256_equal_between_outputs=len(sf),green_meshes_SHA256_equal_to_source=len(sf)-len(replaced),
                solo_clip_relative_to_upper="identity all frames",max_pink_track_error=max_pose_error,
                combined= str(combined),green_alone=str(solo))
    (mating/"published_readback.json").write_text(json.dumps(result,ensure_ascii=False,indent=1),encoding="utf-8")
    print(json.dumps(result,ensure_ascii=True))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mating",type=Path);p.add_argument("combined",type=Path);p.add_argument("solo",type=Path)
    args=p.parse_args()
    verify(args.mating,args.combined,args.solo)
