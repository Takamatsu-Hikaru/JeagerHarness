"""Publish complete green train while preserving the foot revision and E5 joint tracks."""
import json
import shutil
import sys
import numpy as np
import trimesh
from chest_shell import build,io

base=io.LIVE
out=io.PROJECT/"notes/nose3/N3C/chest"
live=base.with_name("scene_green_S")
def publish(ver):
    scene=json.loads((base/"scene.json").read_text(encoding="utf8"))
    moving=next(p for p in scene["parts"] if p["id"]=="s_nose")
    local=out/"solids";local.mkdir(parents=True,exist_ok=True)
    (live/"meshes").mkdir(parents=True,exist_ok=True)
    for p in scene["parts"]:
        if p!=moving:
            for piece in p["pieces"]:io.hardlink(base/piece["mesh"],live/piece["mesh"])
    moving["pieces"]=[]
    records=[]
    for name,shape,mat in build():
        if shape.volume()<=0 or str(shape.status()).split(".")[-1]!="NoError":
            raise ValueError((name,shape.status(),shape.volume()))
        mesh=shape.to_mesh();v=mesh.vert_properties[:,:3];f=mesh.tri_verts
        ids=np.asarray(mesh.face_id,dtype=np.int64)-50000
        ids=np.where((ids>=0)&(ids<len(io.MATERIALS)),ids,io.MATERIALS.index(mat))
        np.savez_compressed(local/(name+".npz"),v=v,f=f,mat=ids)
        records.append(dict(name=name,material=mat,volume=shape.volume(),triangles=len(f)))
        for ix in np.unique(ids):
            material=io.MATERIALS[ix];fn=f"s_{name}__{material}__{ver}.stl"
            (live/"meshes"/fn).write_bytes(trimesh.Trimesh(v,f[ids==ix],process=False).export(file_type="stl"))
            moving["pieces"].append(dict(name=name+"__"+material,mesh="meshes/"+fn,material=material))
    io.write_json(local/"parts.json",records)
    scene.update(variant="Green S chest and R9 foot | "+ver,source=dict(base="Green F R9, E5 green",cad="nose3/chest/publish_chest.py",revision=ver))
    shutil.copyfile(base/"animation.json",live/"animation.json")
    io.write_json(live/"scene.json",scene)
    print(ver,len(records),"closed parts;",len(moving["pieces"]),"surface meshes")
if __name__=="__main__":publish(sys.argv[1])
