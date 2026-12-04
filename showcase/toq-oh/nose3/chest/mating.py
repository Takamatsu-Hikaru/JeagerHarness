"""Assemble the complete released Pink arm with the Green outer D-side socket."""
from __future__ import annotations

import argparse
import copy
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
import json
import os
from pathlib import Path
import shutil

import manifold3d as md
import numpy as np
from scipy.spatial.transform import Rotation
import trimesh

PROJECT = Path(__file__).resolve().parents[2]
LIVE = PROJECT.parent / "toq-oh" / "export"
DEFAULT_OUT = PROJECT / "notes/nose3/N3C/chest/mating"
M = md.Manifold
TOL = 1e-5
SPRING_MAX = 19.0
HINGE = np.array([6.4, 1.55, 0.0])
SOURCE_PARTS = {"rear_car", "mid_car", "nose_car", "shoulder"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def transform(rotation=None, offset=None):
    matrix = np.eye(4)
    if rotation is not None:
        matrix[:3, :3] = rotation
    if offset is not None:
        matrix[:3, 3] = offset
    return matrix


def trans(vec):
    return transform(offset=np.asarray(vec))


def rotation_about(axis, angle, origin):
    rotation = Rotation.from_rotvec(np.asarray(axis) * np.deg2rad(angle)).as_matrix()
    return transform(rotation, origin - rotation @ origin)


def mat(track, frame):
    return np.asarray(track[frame]).reshape(4, 4)


def pose(shape, matrix):
    return shape.transform(np.ascontiguousarray(matrix[:3, :]))


def box(a, b):
    return M.cube(np.subtract(b, a)).translate(a)


def cylinder_y(radius, y0, y1):
    return M.cylinder(y1-y0, radius, circular_segments=64).rotate((-90, 0, 0)).translate((0, y0, 0))


def union(parts):
    return M.batch_boolean(list(parts), md.OpType.Add)


def feature(name, pieces, group):
    return next(p for p in pieces[group] if p.name == name)


def bounds(corners, matrix):
    points = corners @ matrix[:3, :3].T + matrix[:3, 3]
    return np.array([points.min(0), points.max(0)])


def near(a, b, pad=0.0):
    return np.all(a[0] <= b[1]+pad) and np.all(b[0] <= a[1]+pad)


@lru_cache(maxsize=None)
def read_solid(path):
    mesh = trimesh.load_mesh(path)
    data = md.Mesh64(np.ascontiguousarray(mesh.vertices, dtype=np.float64),
                     np.ascontiguousarray(mesh.faces, dtype=np.uint64))
    data.merge()
    solid = M(data)
    if solid.status() != md.Error.NoError:
        raise ValueError(f"{path}: {solid.status()}")
    return solid


def export_solid(solid, path):
    mesh = solid.to_mesh64()
    trimesh.Trimesh(mesh.vert_properties[:, :3], mesh.tri_verts, process=False).export(path)


@dataclass
class Piece:
    group: str
    name: str
    material: str
    path: Path
    corners: np.ndarray

    @classmethod
    def read(cls, group, name, material, path):
        triangles = np.memmap(path, mode="r", offset=84, dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
        vertices = triangles["v"].reshape(-1, 3)
        corners = np.array(list(product(*zip(vertices.min(0), vertices.max(0)))))
        return cls(group, name, material, path, corners)

    @property
    def solid(self):
        return read_solid(self.path)


def pieces(directory, scene):
    return {part["id"]: [Piece.read(part["id"], p["name"], p["material"], directory/p["mesh"])
                         for p in part["pieces"]] for part in scene["parts"]}


def insert_geometry():
    # Inside the photographed U, the rear web ties the socket to D's recessed floor.
    # Axial entry is positive Y. The head's hollow front face meets the annular stop at Y=0.
    backing = cylinder_y(6.13, 0, 4.7) - cylinder_y(2.25, -.1, 4.8)
    cheek_l = box((-6.42,-4.8,-3.65),(-5.7,.5,4.25))
    cheek_rt = box((5.7,-4.8,2.05),(6.42,.5,4.25))
    cheek_rb = box((5.7,-4.8,-3.65),(6.42,.5,-2.05))
    roof = box((-5.45,-4.8,5.7),(5.45,.5,6.4))
    # Torsion wire is seated in the support on its anchored end, opposite its moving hub.
    spring_post = box((5.65,1.0,3.5),(7.05,4.45,4.7))
    cradle = union([backing, cheek_l, cheek_rt, cheek_rb, roof, spring_post])
    hub = M.cylinder(2.35, .36, circular_segments=36).translate((HINGE[0], HINGE[1], -1.175))
    blade = box((6.19,-6.03,-1.12),(6.60,1.65,1.12))
    # Entrance face is a cam. The flat rear face catches behind the actual octagonal head.
    ramp = md.CrossSection([np.asarray([(6.24,-6.02),(6.44,-6.02),(6.44,-4.15),
                                        (4.76,-4.15),(4.76,-4.55)])]).extrude(2.2).translate((0,0,-1.1))
    pawl = union([hub, blade, ramp])
    shank = M.cylinder(3.5,.21,circular_segments=36).translate((HINGE[0],HINGE[1],1.10))
    return cradle, pawl, shank


def choose_frame(animation, pick):
    if pick is not None:
        return pick
    events = animation["events"]
    for token in ("Hold upright shoulder", "Turn shoulder shell upright"):
        for event in events:
            if event["name"] == token:
                return event["frame"]
    raise ValueError("Supply --green-frame for this scene's assembled robot pose")


def cut_spring_clearance(body, pawl, station):
    # The pocket clears the torsion pawl's swept envelope but keeps the support behind it.
    guard = box((4.05,-6.38,-1.42),(8.85,1.77,1.42))
    cut = pose(guard, trans(station))
    return body-cut, (body^cut).volume()


def spring_pose(station, angle):
    return rotation_about([0.,0.,1.], angle, station + HINGE)


def cam_angles(casting, pawl, station, distances):
    angles = []
    for distance in distances:
        test = casting.translate((0,-distance,0))
        def interference(angle):
            return (test ^ pose(pawl, spring_pose(station, angle))).volume()
        if interference(0) <= TOL:
            angles.append(0.)
            continue
        lo, hi = 0., SPRING_MAX
        if interference(hi)>TOL:
            raise ValueError(f"Insufficient clip travel at {distance:.3f} mm, intersection {interference(hi)}")
        for _ in range(15):
            mid=(lo+hi)*.5
            if interference(mid)>TOL:
                lo=mid
            else:
                hi=mid
        angles.append(hi)
    return angles


def link_or_copy(path, dest):
    if dest.is_file():
        if os.path.samefile(path, dest):
            return
        dest.unlink()
    try:
        os.link(path,dest)
    except OSError:
        shutil.copyfile(path,dest)


def register_replacement(original, station, outdir):
    cradle, spring, shank=insert_geometry()
    cradle=pose(cradle,trans(station))
    spring=pose(spring,trans(station))
    shank=pose(shank,trans(station))
    body=feature("d__body",original,"upper").solid
    original_vol=body.volume()
    body,trim=cut_spring_clearance(body,spring,station)
    # Spring pocket opens the right wall of the insert as well as any original mould beneath it.
    cradle,_=cut_spring_clearance(cradle,spring,station)
    anchor=(body^cradle).volume()
    if anchor <= .1:
        raise ValueError(f"Insufficient shared mould at socket attachment: {anchor}")
    combined=(body+cradle).as_original()
    geom={"d__body":combined,"arm_clip__copper":spring,"arm_clip_shank__copper":shank}
    geom_names={"d__body":"D_socket_body","arm_clip__copper":"D_torsion_pawl","arm_clip_shank__copper":"D_torsion_wire"}
    paths={}
    for name,solid in geom.items():
        if solid.status()!=md.Error.NoError or solid.volume()<=0:
            raise ValueError(name)
        paths[name]=outdir/(geom_names[name]+".stl")
        export_solid(solid,paths[name])
    data=dict(original_body_volume=original_vol,pocket_removed_mm3=trim,receiver_embedded_mm3=anchor,
              stop_y_mm=float(station[1]),root_fixed_axis=(station+HINGE).tolist())
    return paths,geom,cradle,data

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--green-scene",type=Path,default=LIVE/"scene_green_N3C")
    parser.add_argument("--pink-scene",type=Path,default=LIVE/"scene_pink")
    parser.add_argument("--green-frame",type=int)
    parser.add_argument("--out",type=Path,default=DEFAULT_OUT)
    parser.add_argument("--studio-out",type=Path,help="Publish the verified combined Green/Pink Studio scene here")
    args=parser.parse_args()
    manifest, evidence=build(args.green_scene.resolve(),args.pink_scene.resolve(),args.green_frame,args.out.resolve())
    if args.studio_out:
        publish_studio(args.out.resolve()/"scene",args.studio_out.resolve(),evidence)


def build(gdir,pdir,frame,out):
    green=read_json(gdir/"scene.json");pink=read_json(pdir/"scene.json")
    green_anim=read_json(gdir/"animation.json");pink_anim=read_json(pdir/"animation.json")
    gr=pieces(gdir,green);pr=pieces(pdir,pink)
    if set(pr)!=SOURCE_PARTS:
        raise ValueError(f"Expected all four original Pink groups, got {list(pr)}")
    frame=choose_frame(green_anim,frame)
    gmat={k:mat(v,frame) for k,v in green_anim["tracks"].items()}
    upright=gmat["upper"]
    glocal={k:np.linalg.inv(upright)@v for k,v in gmat.items()}
    green_features=read_json(PROJECT/"cad_bg/features.json")
    pink_features=read_json(PROJECT/"cad/features_pink.json")
    pfeat=pink_features["shoulder"]; spec=green_features["interfaces"]["shoulder"]
    headref=np.array([pfeat["head"]["x"][1],pfeat["pivot"][1],pfeat["axis_z"],1.])
    armframe=next(e["frame"] for e in pink_anim["events"] if e["name"]=="ARM")
    pmat={k:mat(v,armframe) for k,v in pink_anim["tracks"].items()}
    head_tip=(pmat["shoulder"]@headref)[:3]
    oldjoint=next(j for j in green["joints"] if j["id"]=="clip_flex")
    tilt=np.radians(spec["tilt_deg"])
    oldsite=np.asarray(oldjoint["origin"])-np.array([7.75,.57*np.sin(tilt),.57*np.cos(tilt)])
    # The head is 4 mm deep. Nest its outside shoulder immediately inside the original U mouth.
    site=oldsite+[0.,pfeat["head"]["x"][1]-pfeat["head"]["x"][0],0.]
    align=trans(site-head_tip)
    out.mkdir(parents=True,exist_ok=True)
    scenedir=out/"scene"; meshdir=scenedir/"meshes";meshdir.mkdir(parents=True,exist_ok=True)
    repl,geoms,cradle,seat_data=register_replacement(gr,site,meshdir)
    casting_p=feature("shoulder_casting__grey_joint",pr,"shoulder")
    casting=pose(casting_p.solid,align@pmat["shoulder"])
    spring=geoms["arm_clip__copper"]; shell=geoms["d__body"]
    # Fine physical cam samples cover first contact, ramp passage, and the return behind the collar.
    depths=np.r_[np.linspace(30,8,23),np.linspace(7.9,0,80)]
    angles=cam_angles(casting,spring,site,depths)
    frames=[]
    for src in np.linspace(0,armframe,47):
        frames.append((30.,0.,int(round(src))))
    first_insertion=len(frames)
    for depth,angle in zip(depths,angles):
        frames.append((float(depth),float(angle),armframe))
    first_seated=len(frames)-1;frames.extend([frames[-1]]*15)
    first_release=len(frames)
    frames.extend((0.,float(a),armframe) for a in np.linspace(0.,SPRING_MAX,17)[1:])
    first_withdraw=len(frames)
    frames.extend((float(d),SPRING_MAX,armframe) for d in depths[::-1][1:])
    arm_out=len(frames)-1
    frames.extend((30.,float(a),armframe) for a in np.linspace(SPRING_MAX,0.,17)[1:])
    reset=len(frames)-1
    frames.extend([frames[-1]]*8)
    def pmatrix(group,state):
        depth,angle,pframe=state
        return trans([0,-depth,0])@align@mat(pink_anim["tracks"][group],pframe)
    def gmatrix(group,state):
        return spring_pose(site,state[1]) if group=="arm_clip" else glocal[group]
    # Full collision audit in the upright Green car's own frame; tests reference precisely the staged STLs.
    effective={}
    for group,items in gr.items():
        effective[group]=[]
        for old in items:
            if old.name=="arm_cradle__body":
                continue
            newmesh=repl.get(old.name)
            effective[group].append(Piece.read(group,old.name,old.material,newmesh) if newmesh else old)
    evidence=check_motion(effective,pr,frames,pmatrix,gmatrix)
    evidence["seat"]=seat_data
    evidence["probe"]=retention(casting,spring,shell,site)
    evidence["spring"]=check_spring_motion(effective,site,angles)
    evidence["old_fixture"]=legacy_control(gr,pr,oldsite,head_tip,pmat,glocal,tilt)
    evidence["motion"]={"frames":len(frames),"distinct_poses_tested":len(set(frames)),"fully_seated_frame":first_seated,"release_start":first_release,"withdraw_start":first_withdraw,"fully_withdrawn":arm_out,"empty_socket_reset":reset,"green_source_frame":frame,
                      "pink_source_arm_frame":armframe,"stroke_mm":30.,"clip_open_peak_deg":max(angles),
                      "contact_stroke_first_mm_left":max((d for d,a in zip(depths,angles) if a>.005),default=None),
                      "contact_stroke_last_mm_left":min((d for d,a in zip(depths,angles) if a>.005),default=None)}
    scene=copy.deepcopy(green);scene["parts"]=[]
    scene["materials"]=copy.deepcopy(green["materials"])
    scene["materials"].update({"pink_"+k:v for k,v in pink["materials"].items()})
    scene["variant"]="Green D + complete Pink arm"
    scene["warnings"]=["Internal spring and socket are an engineering reconstruction; original photographs and the manual establish the location and lateral pressing action."]
    scene["source"]={"green":str(gdir),"green_revision":green.get("source",{}),"pink":str(pdir),
                     "construction":"nose3/chest/mating.py","units":"mm"}
    scene.pop("joints",None)
    tracks={}
    for tag,groups,callback in [("g",effective,gmatrix),("p",pr,pmatrix)]:
        for key,items in groups.items():
            gid=tag+"_"+key;oldgroup=next(x for x in (green if tag=="g" else pink)["parts"] if x["id"]==key)
            group={k:v for k,v in oldgroup.items() if k not in ("pieces","id","hidden","matrix")}
            group.update(id=gid,pieces=[])
            for pc in items:
                if tag=="g" and pc.name in repl:
                    dest=pc.path
                else:
                    dest=meshdir/(tag+"_"+pc.path.name)
                    link_or_copy(pc.path,dest)
                group["pieces"].append({"name":tag+"_"+pc.name,"material":pc.material if tag=="g" else "pink_"+pc.material,
                                       "mesh":"meshes/"+dest.name})
            scene["parts"].append(group)
            tracks[gid]=[np.round(upright@callback(key,state),10).ravel().tolist() for state in frames]
    events=[{"name":"独立肩扣收在粉车右侧舱","frame":0},
            {"name":"粉车肩扣翻出","frame":next(i for i,v in enumerate(frames) if v[2]>=65)},
            {"name":"整臂沿绿 D 侧面压入","frame":first_insertion},
            {"name":"八角头倒角撑开弹片","frame":first_insertion+next(i for i,x in enumerate(angles) if x>.1)},
            {"name":"越过台肩，弹片回扣","frame":first_seated},
            {"name":"打开弹齿释放整臂","frame":first_release},
            {"name":"整臂侧向退出","frame":first_withdraw},
            {"name":"粉臂完全脱离绿座","frame":arm_out},
            {"name":"空座弹齿回位","frame":reset}]
    write_json(scenedir/"scene.json",scene)
    write_json(scenedir/"animation.json",{"fps":24,"frame_count":len(frames),"events":events,"tracks":tracks})
    manifest={"units":"mm","matrix_convention":"row-major 4x4, column vectors; quantities below in the unposed Green upper car frame unless marked world",
              "input_green_scene":str(gdir),"input_pink_scene":str(pdir),"input_green_frame":frame,
              "green_upper_to_studio_world":upright.tolist(),"female_D_head_face":site.tolist(),
              "male_Pink_face_in_native_ARM":head_tip.tolist(),"insertion_axis":[0.,1.,0.],"travel_mm":30,
              "unchanged_green_socket_reference":"native D cavity and primitive U rim","green_mould_replacements":[
                {"group":"upper","replace":"d__body","file":"scene/meshes/"+repl["d__body"].name,"includes":"new integral U guide and stop"},
                {"group":"upper","remove":"arm_cradle__body","reason":"new socket moulded on D"},
                {"group":"upper","replace":"arm_clip_shank__copper","file":"scene/meshes/"+repl["arm_clip_shank__copper"].name},
                {"group":"arm_clip","replace":"arm_clip__copper","file":"scene/meshes/"+repl["arm_clip__copper"].name}],
              "pink_final_local_matrices":{k:(align@v).tolist() for k,v in pmat.items()},
              "clip_pivot":(site+HINGE).tolist(),"clip_rotation_axis":[0,0,1],"events":events,
              "relative_motion":[{"frame":i,"pink_source_frame":p,"remaining_mm":d,"clip_deg":a} for i,(d,a,p) in enumerate(frames)],
              "frame_tracks":"scene/animation.json","pose_collision_report":"checks.json"}
    write_json(out/"assembly_manifest.json",manifest)
    write_json(out/"checks.json",evidence)
    print(json.dumps({k:v for k,v in evidence.items() if k not in ("closest","old_fixture","spring")},ensure_ascii=True,default=float)[:4200],flush=True)
    return manifest,evidence

def check_motion(green,pink,frames,pmatrix,gmatrix):
    # Deduplicate the hold frames and discard part pairs whose swept AABBs are disjoint.
    unique={}
    for i,state in enumerate(frames):
        unique.setdefault(state,i)
    drivers={}
    for tag,source,callback in [("g",green,gmatrix),("p",pink,pmatrix)]:
        for group,items in source.items():
            matrices=np.stack([callback(group,s) for s in unique])
            for pc in items:
                xyz=np.einsum("tij,kj->tki",matrices[:,:3,:3],pc.corners)+matrices[:,None,:3,3]
                low,high=xyz.min(axis=1),xyz.max(axis=1)
                drivers[tag,pc.name]=(pc,matrices,low,high)
    hits=[];closest={};tested=0;filtered=0;allpairs=0;chest_bound=np.inf
    frame_idx=list(unique.values())
    for (tg,n1),(a,ma,lo,hi) in drivers.items():
        if tg!="p":continue
        for (tt,n2),(b,mb,lb,hb) in drivers.items():
            if tt!="g":continue
            allpairs+=1
            if b.group=="s_nose":
                lower_bound=np.maximum(np.maximum(lb-hi,lo-hb),0.)
                chest_bound=min(chest_bound,float(np.linalg.norm(lower_bound,axis=1).min()))
            where=np.flatnonzero(np.all(lo<=hb+.5,axis=1)&np.all(lb<=hi+.5,axis=1))
            if not len(where):continue
            filtered+=1
            # Near pair's obstacle can be a whole car including features far from the moving part.
            # Trim fixed obstacles only when they stay stationary and the swept study cube is smaller.
            bstatic=np.allclose(mb,mb[0])
            if bstatic:
                peer=pose(b.solid,mb[0]) ^ box(lo[where].min(0)-1.,hi[where].max(0)+1.)
                if peer.is_empty():continue
            key=n1+" / "+n2;best=.5
            for j in where:
                opp=peer if bstatic else pose(b.solid,mb[j])
                moving=pose(a.solid,ma[j]); tested+=1
                gap=moving.min_gap(opp,.5)
                if gap<best:
                    best=gap;closest[key]={"gap_mm":float(gap),"frame":frame_idx[j]}
                if gap<1e-6:
                    v=(moving^opp).volume()
                    if v>.002:
                        hits.append({"pink":n1,"green":n2,"frame":frame_idx[j],"volume_mm3":round(v,5)})
    return {"pink_mesh_count":sum(map(len,pink.values())),"green_mesh_count":sum(map(len,green.values())),
            "minimum_pink_to_moving_chest_lower_bound_mm":chest_bound,"all_cross_train_piece_pairs":allpairs,"pairs_reaching_swept_AABB":filtered,
            "pose_pairs_tested":tested,"unexpected_intersections":hits,"closest":closest,
            "scope":"Every generated frame including complete-arm withdrawal and empty-socket reset is checked with the complete two trains. Rigid unexpected volume >0.002 mm3 is flagged. Shared contact surfaces can have zero clearance."}


def retention(casting,spring,shell,site):
    # Closed cam allows approach under forward pressure via its ramp. A reverse stroke meets its square shoulder.
    rows=[]
    opened=pose(spring,spring_pose(site,SPRING_MAX))
    for dx in [0,.15,.35,.75,1.,1.5,2.5,4.,6.,8.]:
        a=casting.translate((0,-dx,0))
        rows.append({"reverse_mm":dx,"locked_tooth_mm3":round((a^spring).volume(),6),
                     "released_tooth_mm3":round((a^opened).volume(),6),
                     "fixed_housing_mm3":round((a^shell).volume(),6)})
    overtravel=(casting.translate((0,.35,0)) ^ shell).volume()
    return {"reverse_samples":rows,"forward_stop_overtravel_0p35_mm3":round(overtravel,6),
            "seat_head_to_hard_stop_mm":float(casting.min_gap(shell,.6)),
            "seat_casting_to_tooth_mm":float(casting.min_gap(spring,.6)),
            "locked_reverse_control_mm3":max(r["locked_tooth_mm3"] for r in rows),
            "released_reverse_control_mm3":max(r["released_tooth_mm3"] for r in rows),
            "no_pawl_reverse_max_housing_mm3":max(r["fixed_housing_mm3"] for r in rows)}


def check_spring_motion(groups,site,cam_angles):
    frameangles=np.unique(np.round(np.r_[np.linspace(0,SPRING_MAX,24), cam_angles],3))
    blade=feature("arm_clip__copper",groups,"arm_clip")
    nearparts=[p for g in ("upper",) for p in groups[g] if p.name in {
        "d__body","d__black","d__grey","d__white","arm_clip_shank__copper"}]
    record={}
    for p in nearparts:
        if not near(np.array([site+[-7.,-7.,-3.],site+[9.,4.,3.]]),
                    np.array([p.corners.min(0),p.corners.max(0)])):continue
        peer=p.solid ^ box(site+[-8,-8,-4],site+[10,6,4])
        value=max((pose(blade.solid,spring_pose(site,a))^peer).volume() for a in frameangles)
        record[p.name]=round(value,6)
    return {"angles_checked":len(frameangles),"max_contact_by_part_mm3":record,
            "intentional":"Coaxial hub-to-torsion-wire overlap. Elastic force and service life require a physical test."}


def legacy_control(groups,pink,site,tip,pink_pose,green_pose,tilt):
    # Old coupon has its bore aimed mostly towards the roof. Align the photographed complete Pink arm on that axis.
    angle=np.pi/2-tilt
    rot=Rotation.from_rotvec([angle,0,0]).as_matrix()
    placement=transform(rot,site-rot@tip)
    bad=[]
    for g,items in pink.items():
        pp=placement@pink_pose[g]
        for pc in items:
            a=bounds(pc.corners,pp)
            for gg,others in groups.items():
                q=green_pose[gg]
                for other in others:
                    if not near(a,bounds(other.corners,q)):continue
                    v=(pose(pc.solid,pp)^pose(other.solid,q)).volume()
                    if v>.002:bad.append({"pink":pc.name,"green":other.name,"mm3":round(v,5)})
    return {"actual_full_pink_in_old_pose":bad,
            "orientation":"Pink car length parallel to Green upper car; turned about pink length until the head matches the old tilted socket axis."}


def publish_studio(source, target, checks):
    failures=checks["unexpected_intersections"]
    probe=checks["probe"]
    if failures or probe["locked_reverse_control_mm3"]<.1 or probe["released_reverse_control_mm3"]>.002 or probe["forward_stop_overtravel_0p35_mm3"]<.1:
        raise ValueError("The complete published pose must clear, seat, and resist backward extraction before publishing.")
    (target/"meshes").mkdir(parents=True,exist_ok=True)
    spec=read_json(source/"scene.json")
    for group in spec["parts"]:
        for part in group["pieces"]:
            link_or_copy(source/part["mesh"],target/part["mesh"])
    for name in ("scene.json","animation.json"):
        temp=(target/name).with_suffix(".tmp")
        shutil.copyfile(source/name,temp)
        os.replace(temp,target/name)


if __name__=="__main__":
    main()


