"""Read actual E5 parts, generate the rotary occupancy and publish a separate Studio scene."""
from pathlib import Path
import json
import os
import shutil
import numpy as np
import manifold3d as md
import trimesh
from geometry import M, CS, PIN, box

PROJECT=Path(__file__).resolve().parents[2]
BASE=PROJECT.parent/"toq-oh-wt-E5/export/scene_green"
LIVE=PROJECT.parent/"toq-oh/export/scene_green_N3C"
OUT=PROJECT/"notes/nose3/N3C/assembly"
OUT.mkdir(parents=True,exist_ok=True)
SPEC=json.loads((BASE/"scene.json").read_text())
SPEC["materials"]["pane_recess"]={"color":[.018,.019,.022],"metallic":.14,"roughness":.24}
MATERIALS=list(SPEC["materials"])
ID={name:50000+i for i,name in enumerate(MATERIALS)}

def tag(shape,name):
    m=shape.to_mesh()
    if len(m.tri_verts)==0:return shape
    fid=ID[name] if isinstance(name,str) else name
    ids=np.broadcast_to(fid,(len(m.tri_verts),)).astype("uint32").copy()
    return M(md.Mesh(m.vert_properties[:,:3].copy(order="C"),m.tri_verts.copy(order="C"),
                     face_id=ids))

def from_stl(path):
    tri=trimesh.load_mesh(path)
    mesh=md.Mesh(tri.vertices.astype("float32"),tri.faces.astype("uint32"))
    mesh.merge()
    obj=M(mesh)
    if obj.status()!=md.Error.NoError:
        raise ValueError(f"{path.name}: {obj.status()}")
    return obj

def all_fixed():
    lower=next(i for i in SPEC["parts"] if i["id"]=="lower")
    return {i["name"]:from_stl(BASE/i["mesh"]) for i in lower["pieces"]
            if i["name"].startswith(("fixed_block","foot_pin","a__","a_texture"))}

def unite(parts):
    return M.batch_boolean([s for s in parts if not s.is_empty()],md.OpType.Add)

def sweep_cutter(fixed):
    """Conservative y-slab projection of actual fixed geometry in the inverse fold.

    The step allowance bounds motion to the nearest sampled angle. Y is invariant.
    Thin layers preserve the pocket beside the door and the fixed tongue.
    """
    obstacles=unite([s for name,s in fixed.items() if name!="foot_pin__pin"])
    obstacles=obstacles ^ box((-50,-23,-8),(89,23,65))
    layers=[]
    widths=[0,6,8,9,9.24,10.5,12.25,12.53,14,16,18,19.1,19.7,22]
    bands=[-v for v in reversed(widths[1:])]+widths
    for lo,hi in zip(bands,bands[1:]):
        part=obstacles ^ box((-51,lo-.25,-9),(90,hi+.25,66))
        if part.is_empty():continue
        section=part.rotate((-90,0,0)).project().translate((-PIN[0],-PIN[2]))
        # Within 77 mm, the nearest half-degree sample differs by at most .34 mm.
        expanded=section.offset(.58,md.JoinType.Round,2,24)
        motion=CS.batch_boolean([expanded.rotate(float(a)) for a in np.linspace(0,90,181)],md.OpType.Add)
        motion=motion.translate((PIN[0],PIN[2]))
        layers.append(motion.extrude(hi-lo).rotate((90,0,0)).translate((0,hi,0)))
    return unite(layers)

def hardlink(source,dest):
    if dest.exists():return
    try:os.link(source,dest)
    except OSError:shutil.copyfile(source,dest)

def write_json(path,data):
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding="utf-8");os.replace(tmp,path)

def publish(parts,version):
    from copy import deepcopy
    dest=LIVE/"meshes";dest.mkdir(exist_ok=True,parents=True)
    s=deepcopy(SPEC);moving=next(p for p in s["parts"] if p["id"]=="f_nose")
    for pt in s["parts"]:
        if pt is not moving:
            for piece in pt["pieces"]:hardlink(BASE/piece["mesh"],LIVE/piece["mesh"])
    moving["pieces"]=[]
    physical=[]
    local=OUT/"solids";local.mkdir(exist_ok=True)
    for name,shape,material in parts:
        if shape.is_empty():continue
        mesh=shape.to_mesh();v=mesh.vert_properties[:,:3];f=mesh.tri_verts
        faces=np.asarray(mesh.face_id)
        colors=np.where((faces>=50000)&(faces<50000+len(MATERIALS)),faces-50000,MATERIALS.index(material)).astype(int)
        np.savez_compressed(local/(name+".npz"),v=v,f=f,mat=colors)
        physical.append(dict(name=name,material=material,volume=shape.volume(),triangles=len(f)))
        for i in np.unique(colors):
            mat=MATERIALS[i];leaf=f"{name}__{mat}__{version}.stl";path=dest/leaf
            out=trimesh.Trimesh(vertices=v,faces=f[colors==i],process=False)
            path.write_bytes(out.export(file_type="stl"))
            moving["pieces"].append(dict(name=name+"__"+mat,material=mat,mesh="meshes/"+leaf))
    s.update(variant="N3C Green F • "+version,source=dict(base="E5 green 1.16",cad="nose3/assembled/build.py",revision=version),warnings=[])
    anim=BASE/"animation.json";shutil.copyfile(anim,LIVE/"animation.json")
    write_json(local/"parts.json",physical);write_json(LIVE/"scene.json",s)
    print(f"published {version}: {len(physical)} physical parts, {len(moving['pieces'])} material meshes",flush=True)
