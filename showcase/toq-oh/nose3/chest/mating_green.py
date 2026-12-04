"""Apply a verified complete-arm interface back to a Green-only Studio scene."""
import argparse
import copy
import json
import os
from pathlib import Path
import shutil


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding="utf-8")
    os.replace(temp,path)


def stage(path,dest):
    if dest.exists():
        if os.path.samefile(path,dest):return
        dest.unlink()
    try:os.link(path,dest)
    except OSError:shutil.copyfile(path,dest)


def apply(green,mating,dest):
    spec=read(green/"scene.json")
    anim=read(green/"animation.json")
    manifest=read(mating/"assembly_manifest.json")
    if Path(manifest["input_green_scene"]).resolve()!=green.resolve():
        raise ValueError("Rebuild mating using this Green source, then apply its verified replacement parts.")
    if dest.resolve()==green.resolve():
        raise ValueError("Use a separate Green output; the source remains available for rebuilding.")
    ops={(x["group"],x.get("replace",x.get("remove"))):x for x in manifest["green_mould_replacements"]}
    seen=set()
    (dest/"meshes").mkdir(parents=True,exist_ok=True)
    for p in spec["parts"]:
        output=[]
        for q in p["pieces"]:
            tag=(p["id"],q["name"])
            change=ops.get(tag)
            if change:seen.add(tag)
            if change and "remove" in change:continue
            path=mating/change["file"] if change else green/q["mesh"]
            new=copy.deepcopy(q)
            new["mesh"]="meshes/"+path.name
            stage(path,dest/new["mesh"])
            output.append(new)
        p["pieces"]=output
    if seen!=set(ops):
        raise ValueError(f"Missing replacement sources: {set(ops)-seen}")
    # The original animation stores world matrices. In the standalone Green the
    # blade has zero flex relative to D, even during the stand-up movement.
    anim["tracks"]["arm_clip"]=copy.deepcopy(anim["tracks"]["upper"])
    for joint in spec.get("joints",[]):
        if joint["id"]=="clip_flex":
            joint.update(axis=manifest["clip_rotation_axis"], origin=manifest["clip_pivot"], limits_deg=[0.,19.])
    source=spec.setdefault("source",{})
    source["pink_mating_socket"]={"source_manifest":str(mating/"assembly_manifest.json"),
                                  "female_head_face":manifest["female_D_head_face"]}
    write(dest/"scene.json",spec)
    write(dest/"animation.json",anim)
    print(dest)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--green-scene",required=True,type=Path)
    p.add_argument("--mating",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    apply(a.green_scene.resolve(),a.mating.resolve(),a.out.resolve())
