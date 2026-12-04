"""Publish the blue train and its yellow arm in the Studio coordinate system."""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import os
import sys

import manifold3d as md
import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXPORT = ROOT.parent / "toq-oh/export"
GREEN = EXPORT / "scene_green_C5"
BLUE = EXPORT / "scene_blue_B1"
PAIR = EXPORT / "scene_blue_yellow_B1"
STUDY = ROOT / "notes/nose3/Blue"
BUILD = STUDY / "build"
BUILD.mkdir(parents=True, exist_ok=True)
sys.path.append(str(HERE.parent / "carriage"))
import publish as car

read = car.read
write = car.write
R = np.diag([1., -1., 1., 1.])
DT = np.dtype([("normal","<f4",3),("v","<f4",(3,3)),("attr","<u2")])
GREEN_SPEC = read(GREEN / "scene.json")
MATS = list(GREEN_SPEC["materials"])

def store_bytes(folder, name, data):
    tag = hashlib.sha256(data).hexdigest()[:12]
    path = folder / (name + "__" + tag + ".stl")
    if not path.exists():
        path.write_bytes(data)
    return path

def export_mesh(folder, name, v, f):
    data = trimesh.Trimesh(v, f, process=False).export(file_type="stl")
    return store_bytes(folder, name, data)

def mirror_stl(path, folder):
    data = path.read_bytes()
    triangles = np.frombuffer(data, dtype=DT, offset=84).copy()
    triangles["v"][:,:,1] *= -1
    triangles["v"][:,[1,2]] = triangles["v"][:,[2,1]]
    triangles["normal"][:,1] *= -1
    return store_bytes(folder, path.stem.split("__C5_")[0], data[:84] + triangles.tobytes())

def restore_a_hole(shape, name):
    import roof
    # Exchange the complete pane, its draft and grain together, before the next
    # window. The back of the grey mould under the new bore is left intact.
    tool = md.Manifold.cube((23,8,11.8)).translate((38,12,20.0))
    region = tool + tool.mirror((0,1,0))
    if name=="a__grey":
        shape=roof.physical(shape)
    swapped=(shape-region)+(shape.mirror((0,1,0)) ^ region)
    if name=="a__grey":
        bore=md.Manifold.cylinder(12,2.66*1.16,2.66*1.16,96).rotate((90,0,0)).translate((48.31*1.16,27,23.24*1.16))
        swapped-=bore
    return swapped

def build_body():
    import roof
    import sides
    output = BUILD / "body"
    output.mkdir(exist_ok=True)
    raw = {p["id"]:p for p in read(car.BASE/"scene.json")["parts"]}
    manifest = {}
    for unit in GREEN_SPEC["parts"]:
        group = unit["id"]
        if group in ("f_nose","s_nose"):
            continue
        changes = {}
        if group in ("lower","upper"):
            p = car.Pieces(raw[group])
            mirrored = {}
            for letter in ("ab" if group=="lower" else "cd"):
                body = letter+"__body"
                black = letter+"__black"
                mirrored[body] = sides.windows(letter,p)[body].mirror((0,1,0))
                mirrored[black] = sides.skirt(letter,p[black]).mirror((0,1,0))
            if group=="lower":
                mirrored["b__grey_light"] = p["b__grey_light"].mirror((0,1,0))
            changes.update(roof.build(group,mirrored,mirrored_carriage=True))
            # On blue the inspection opening is on the same flank as the knee.
            # The visible screw belongs to the trunnion turning inside it.
            x,z=168.05*1.16,32.02*1.16
            def along_y(depth, bottom, radius):
                return md.Manifold.cylinder(depth,radius,radius,48).rotate((-90,0,0)).translate((x,bottom,z))
            if group=="lower":
                changes["b__black"]-=along_y(1.0,7.6,2.2)
                # n07 shows a recessed dark cross at the bottom of the rear
                # foot well. Retain the full bearing land on the concealed side.
                pin=p["foot_pin__pin"].mirror((0,1,0))
                tip=md.Manifold.cube((5,5,5)).translate((23.5,17.53,20))
                tip_x,tip_z=26.0188,22.4924
                drive=md.Manifold.cube((1.84,1.18,.43),center=True)+md.Manifold.cube((.43,1.18,1.84),center=True)
                changes["foot_pin__pin"]=(pin-tip)-drive.rotate((0,19,0)).translate((tip_x,17.70,tip_z))
            else:
                knee=p["knee_upper__body"].mirror((0,1,0))
                clearance=along_y(9,14.8,1.84)
                changes["knee_upper__body"]=knee-clearance
                head=along_y(.36,14.8,1.16) ^ knee
                slit=md.Manifold.cube((1.42,1,.24)).translate((x-.71,14.98,z-.12))
                changes["knee_upper__pin"]=p["knee_upper__pin"].mirror((0,1,0))+(head-slit)
        manifest[group] = []
        for piece in unit["pieces"]:
            name,material = piece["name"],piece["material"]
            path = GREEN / piece["mesh"]
            baseline = mirror_stl(path,output)
            change = changes.get(name)
            if name in ("a__grey","a__grey_pebble","a_texture__grey_pebble"):
                change = restore_a_hole(change if change is not None else car.solid(path).mirror((0,1,0)),name)
            physical = baseline
            if change is not None:
                if change.status()!=md.Error.NoError or change.is_empty():
                    raise ValueError(name)
                mesh = change.to_mesh64()
                physical = export_mesh(output,name,mesh.vert_properties[:,:3],mesh.tri_verts)
            manifest[group].append(dict(name=name, material=material, file=physical.name, baseline=baseline.name))
        print("body",group,flush=True)
    write(output/"manifest.json",manifest)

def build_end(end):
    if end=="F":
        import foot as model
    else:
        import chest as model
    folder = BUILD / end
    folder.mkdir(exist_ok=True)
    parts,patches = [],[]
    for name,solid,material in model.build():
        if solid.status()!=md.Error.NoError or solid.is_empty():
            raise ValueError((name,solid.status()))
        name=end+"_"+name
        mesh=solid.to_mesh64()
        v=np.asarray(mesh.vert_properties[:,:3])
        f=np.asarray(mesh.tri_verts)
        raw=np.asarray(mesh.face_id).astype(int)-50000
        ids=np.where((raw>=0)&(raw<len(MATS)), raw, MATS.index(material))
        np.savez_compressed(folder/(name+".npz"),v=v,f=f,mat=ids.astype(np.uint8))
        used = []
        for index in np.unique(ids):
            mat=MATS[index]
            label=name+"__"+mat
            path=export_mesh(folder,label,v,f[ids==index])
            patches.append(dict(name=label,material=mat,file=path.name))
            used.append(mat)
        parts.append(dict(name=name,file=name+".npz",volume=solid.volume(),materials=used))
    write(folder/"manifest.json",dict(solids=parts,patches=patches))
    print(end,len(parts),len(patches),flush=True)

def reflected_tracks(original, rename):
    anim=copy.deepcopy(original)
    anim["tracks"]={rename(k):(R@np.reshape(v,(-1,4,4))@R).reshape(-1,16).tolist() for k,v in original["tracks"].items()}
    for event in anim["events"]:
        event["name"]=event["name"].replace("绿","蓝").replace("粉","黄").replace("黄车右侧舱","黄车侧舱")
    return anim

def publish_scene():
    spec=copy.deepcopy(GREEN_SPEC)
    body=read(BUILD/"body/manifest.json")
    material_blue=read(ROOT.parent/"toq-oh-wt-E5/export/scene_blue/scene.json")["materials"]
    for key in ("body","lamp"):
        spec["materials"][key]=material_blue[key]
    # In daylight the blue plastic is saturated cobalt. The collector and
    # the thin silver strip establish neutral highlights across the same view.
    spec["materials"]["body"].update(color=[.011,.058,.36],roughness=.265)
    spec["materials"]["axle_steel"]=dict(color=[.039,.036,.034],metallic=.73,roughness=.37)
    spec["variant"]="Blue Ressha B1"
    spec["source"]={"carriage":"C5, reflected with blue roof moulding and right-hand A front bore","noses":"nose3/blue","revision":"B1"}
    spec["reflected"]=True
    for joint in spec["joints"]:
        if "origin" in joint:
            joint["origin"]=(R[:3,:3]@joint["origin"]).tolist()
        if "axis" in joint:
            axis=R[:3,:3]@joint["axis"]
            joint["axis"]=(axis if joint["type"]=="prismatic" else -axis).tolist()
    (BLUE/"meshes").mkdir(parents=True,exist_ok=True)
    bounds=[]
    for group in spec["parts"]:
        key=group["id"]
        if key in body:
            recs,folder=body[key],BUILD/"body"
        else:
            folder=BUILD/("F" if key=="f_nose" else "S")
            recs=read(folder/"manifest.json")["patches"]
        group["pieces"]=[]
        for rec in recs:
            path=folder/rec["file"]
            car.link(path,BLUE/"meshes"/path.name)
            mesh=np.fromfile(path,dtype=DT,offset=84)["v"]
            bounds.append([mesh.min(axis=(0,1)),mesh.max(axis=(0,1))])
            mat="axle_steel" if rec["name"]=="foot_pin__pin" else rec["material"]
            group["pieces"].append(dict(name=rec["name"],material=mat,mesh="meshes/"+path.name))
    bb=np.asarray(bounds)
    spec["train_bounds_mm"]=[bb[:,0,:].min(0).tolist(),bb[:,1,:].max(0).tolist()]
    write(BLUE/"animation.json",reflected_tracks(read(GREEN/"animation.json"),lambda k:k))
    write(BLUE/"scene.json",spec)
    yellow=EXPORT/"scene"
    ys=read(yellow/"scene.json")
    pair=copy.deepcopy(spec)
    pair.pop("joints",None)
    pair["variant"]="Blue D + complete Yellow arm | B1"
    pair["source"]={"blue":BLUE.name,"yellow":yellow.name,"motion":"paired C5 trajectory reflected to blue side"}
    pair["materials"].update({"yellow_"+k:v for k,v in ys["materials"].items()})
    pair["parts"]=[]
    (PAIR/"meshes").mkdir(parents=True,exist_ok=True)
    for source,assembly,prefix in ((BLUE,spec,"b_"),(yellow,ys,"y_")):
        for g in assembly["parts"]:
            pieces=[]
            for q in g["pieces"]:
                path=source/q["mesh"]
                target=PAIR/"meshes"/(prefix+path.name)
                car.link(path,target)
                rec={"name":prefix+q["name"],"material":("yellow_" if prefix=="y_" else "")+q["material"],"mesh":"meshes/"+target.name}
                if q.get("smooth_mesh"):
                    extra=source/q["smooth_mesh"]
                    to=PAIR/"meshes"/(prefix+extra.name)
                    car.link(extra,to)
                    rec["smooth_mesh"]="meshes/"+to.name
                pieces.append(rec)
            pair["parts"].append(dict(id=prefix+g["id"],pieces=pieces))
    rename=lambda k:("b_" if k.startswith("g_") else "y_")+k[2:]
    combined=reflected_tracks(read(EXPORT/"scene_green_pink_C5/animation.json"),rename)
    write(PAIR/"animation.json",combined)
    write(PAIR/"scene.json",pair)
    print(BLUE,PAIR,flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("operations",nargs="+",choices=["body","F","S","publish"])
    for op in ap.parse_args().operations:
        if op=="body":build_body()
        elif op=="publish":publish_scene()
        else:build_end(op)
