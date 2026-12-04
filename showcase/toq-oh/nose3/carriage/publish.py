"""Apply carriage mould revisions to two already verified assemblies and their original tracks."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import numpy as np
import trimesh
import manifold3d as md
import sides

ROOT=Path(__file__).resolve().parents[2]
EXPORT=ROOT.parent/"toq-oh/export"
OUT=ROOT/"notes/nose3/N3C/carriage"
BASE=EXPORT/"scene_green_S_final"
read=lambda path:json.loads(path.read_text(encoding="utf8"))
def write(path,record):
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(record,indent=1,ensure_ascii=False),encoding="utf8");os.replace(tmp,path)
def link(source,target):
    if target.exists():
        if os.path.samefile(source,target) or target.read_bytes()==source.read_bytes():return
        target.unlink()
    try:os.link(source,target)
    except OSError:shutil.copyfile(source,target)
def solid(path):
    obj=trimesh.load_mesh(path)
    m=md.Mesh64(np.ascontiguousarray(obj.vertices,np.float64),np.ascontiguousarray(obj.faces,np.uint64));m.merge()
    s=md.Manifold(m)
    if s.status()!=md.Error.NoError:raise ValueError((str(path),s.status()))
    return s
class Pieces(dict):
    def __init__(self,part):
        super().__init__();self.names={p["name"]:BASE/p["mesh"] for p in part["pieces"]}
    def __missing__(self,name):
        shape=solid(self.names[name]);self[name]=shape;return shape
    def __contains__(self,name):
        return name in self.names or super().__contains__(name)
def export(shape,name,stage):
    if shape.is_empty() or shape.status()!=md.Error.NoError:raise ValueError((name,shape.status()))
    mesh=shape.to_mesh64()
    blob=trimesh.Trimesh(mesh.vert_properties[:,:3],mesh.tri_verts,process=False).export(file_type="stl")
    digest=hashlib.sha256(blob).hexdigest()[:12]
    path=stage/(name+"__C5_"+digest+".stl");path.write_bytes(blob)
    return path
def publish(stage,include_roof=True):
    results={}
    for unit in read(BASE/"scene.json")["parts"]:
        group=unit["id"]
        if group not in ("lower","upper"):continue
        p=Pieces(unit);changes=sides.build(group,p)
        for name,new in changes.items():p[name]=new
        if include_roof:
            import roof
            changes.update(roof.build(group,p))
        for name,shape in changes.items():results[name]=export(shape,name,stage)
        print(group,list(changes),flush=True)
    for pair in (False,True):
        source=(EXPORT/"scene_green_pink_S") if pair else BASE
        dest=EXPORT/("scene_green_pink_C5" if pair else "scene_green_C5")
        (dest/"meshes").mkdir(parents=True,exist_ok=True)
        spec=read(source/"scene.json")
        for p in spec["parts"]:
            for q in p["pieces"]:
                name=q["name"].removeprefix("g_");path=source/q["mesh"]
                if name in results:path=results[name];q["mesh"]="meshes/"+path.name
                link(path,dest/q["mesh"])
        spec["variant"]=spec["variant"]+" | C5 carriage relief"
        spec["source"]["carriage"]={"revision":"C5","base":"S4","moulds":list(results),"roof":include_roof}
        link(source/"animation.json",dest/"animation.json");write(dest/"scene.json",spec)
    OUT.mkdir(parents=True,exist_ok=True);write(OUT/"moulds.json",{k:v.name for k,v in results.items()})
if __name__=="__main__":
    args=argparse.ArgumentParser();args.add_argument("--sides-only",action="store_true");opt=args.parse_args()
    with tempfile.TemporaryDirectory() as stage:publish(Path(stage),not opt.sides_only)
