"""Check the shipped shoulder shell through its complete E5 fold, roll and return.

Run with --baseline-only to inspect the original mechanism. The default compares
the candidate's physical solids and exported triangles against the R9 train.
All distances and volumes are in final assembly coordinates (mm and mm³).
"""
import argparse
from functools import cached_property
import hashlib
from itertools import product
import json
from pathlib import Path

import manifold3d as md
import numpy as np
import trimesh


PROJECT = Path(__file__).resolve().parents[2]
R9 = PROJECT.parent / "toq-oh/export/scene_green_N3C"
DOCK = PROJECT.parent / "toq-oh-wt-E5/export/scene_green_dock"
PUBLISHED = PROJECT.parent / "toq-oh/export/scene_green_S"
WORK = PROJECT / "notes/nose3/N3C/chest"
GAP = .35
VOLUME_TOL = 1e-5
STL = np.dtype([("normal","<f4",3), ("vertices","<f4",(3,3)), ("attr","<u2")])


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def triangles(path):
    return np.memmap(path, mode="r", offset=84, dtype=STL)["vertices"]


def manifold(vertices, faces):
    mesh = md.Mesh(np.ascontiguousarray(vertices, dtype=np.float32),
                   np.ascontiguousarray(faces, dtype=np.uint32))
    mesh.merge()
    shape = md.Manifold(mesh)
    if shape.status() != md.Error.NoError or shape.is_empty() or shape.volume() <= 0:
        raise ValueError(f"Expected positive closed solid, got {shape.status()}")
    return shape


class Part:
    def __init__(self, name, group, path):
        self.name, self.group, self.path = name, group, path

    @cached_property
    def shape(self):
        if self.path.suffix == ".npz":
            with np.load(self.path) as data:
                return manifold(data["v"], data["f"])
        mesh = trimesh.load_mesh(self.path)
        return manifold(mesh.vertices, mesh.faces)

    @cached_property
    def bounds(self):
        if self.path.suffix == ".npz":
            return np.asarray(self.shape.bounding_box()).reshape(2,3)
        points = triangles(self.path).reshape(-1,3)
        return np.stack((points.min(0),points.max(0)))

    @cached_property
    def corners(self):
        return np.array(list(product(*self.bounds.T)))


def registry(folder):
    return [Part(piece["name"], group["id"], folder/piece["mesh"])
            for group in read(folder/"scene.json")["parts"] for piece in group["pieces"]]


def tracks(animation):
    return {k:np.asarray(v).reshape(-1,4,4) for k,v in animation["tracks"].items()}


def triangle_digest(facets):
    # STL export may reorder facets, but preserves the vertex order of each triangle
    # up to cyclic rotation. Normalise cyclic start without reversing its winding.
    t = np.ascontiguousarray(np.concatenate(facets),dtype="<f4")
    t[t==0] = 0
    vertex_order = np.lexsort((t[:,:,2],t[:,:,1],t[:,:,0]),axis=1)
    cycle = (vertex_order[:,:1] + np.arange(3)[None,:]) % 3
    t = t[np.arange(len(t))[:,None],cycle]
    rows = t.reshape(len(t),9).view("V36").ravel().copy()
    rows.sort()
    return hashlib.sha256(rows.tobytes()).hexdigest()


def candidate_solids(folder, published):
    result = []
    pieces = [p for p in published if p.group == "s_nose"]
    disk_facets, source_facets = [], []
    for p in pieces:
        disk_facets.append(triangles(p.path))
    for entry in read(folder/"parts.json"):
        name = entry["name"] if isinstance(entry,dict) else entry
        part = Part(name,"s_nose",folder/(name+".npz"))
        with np.load(part.path) as data:
            source_facets.append(data["v"][data["f"]])
        result.append(part)
    signature = triangle_digest(source_facets)
    if signature != triangle_digest(disk_facets):
        raise ValueError("Published shoulder STL triangles differ from the tested solids")
    return result, signature


def unique_poses(track, moving, fixed):
    relative = np.linalg.inv(track[fixed]) @ track[moving]
    groups = {}
    for i,mat in enumerate(relative):
        # Normalise +/- zero in physically identical return poses.
        a = mat[:3].round(8)
        a[a==0] = 0
        key = a.tobytes()
        if key not in groups:
            groups[key] = (mat, [])
        groups[key][1].append(i)
    return groups.values()


def boxes_close(a,b,limit):
    return (a[:,1,:]+limit>=b[0]).all(1) & (a[:,0,:]-limit<=b[1]).all(1)


def poses_of_box(corners, mats):
    points = (corners @ mats[:,:3,:3].transpose(0,2,1)) + mats[:,None,:3,3]
    return np.stack((points.min(1), points.max(1)),axis=1)


def contact_scan(label, moving, peers, track, gap=GAP):
    counts = {"evaluated_solid_pairs":0, "pose_equivalent_frame_pairs":0}
    closest, hits = {}, []
    pose_cache = {}
    for fixed in peers:
        if fixed.group not in pose_cache:
            records = list(unique_poses(track,moving[0].group,fixed.group))
            pose_cache[fixed.group] = [np.stack([x[0] for x in records]), [x[1] for x in records]]
        mats, frame_groups = pose_cache[fixed.group]
        for item in moving:
            boxes = poses_of_box(item.corners, mats)
            nearby = np.flatnonzero(boxes_close(boxes,fixed.bounds,gap))
            if not len(nearby):
                continue
            # Trim long car panels well outside this piece's motion envelope.
            lo = boxes[nearby,0].min(0)-gap-1
            hi = boxes[nearby,1].max(0)+gap+1
            obstacle = fixed.shape
            if (fixed.bounds[0]<lo).any() or (fixed.bounds[1]>hi).any():
                obstacle = obstacle ^ md.Manifold.cube(tuple(hi-lo)).translate(tuple(lo))
            if obstacle.is_empty():
                continue
            for index in nearby:
                pos = item.shape.transform(mats[index,:3])
                dist = pos.min_gap(obstacle,gap)
                counts["evaluated_solid_pairs"] += 1
                frames = frame_groups[index]
                counts["pose_equivalent_frame_pairs"] += len(frames)
                if dist >= gap:
                    continue
                if fixed.name not in closest or dist < closest[fixed.name]["gap_mm"]:
                    closest[fixed.name] = dict(part=item.name,frame=frames[0],gap_mm=dist)
                if dist <= 2e-6:
                    overlap = pos ^ obstacle
                    vol = max(0.,overlap.volume())
                    hits.append(dict(part=item.name,peer=fixed.name,frames=frames,volume_mm3=vol,
                                     kind="penetration" if vol>VOLUME_TOL else "touch"))
    return dict(label=label,frames=len(next(iter(track.values()))),counts=counts,
                closest_by_peer=closest,contacts=hits)


def kinematics(anim,spec):
    t = tracks(anim)
    j = {v["id"]:v for v in spec["joints"]}
    fold = np.linalg.inv(t["upper"])@t["s_core"]
    roll = np.linalg.inv(t["s_core"])@t["s_nose"]
    f = np.degrees(np.arctan2(fold[:,2,0],fold[:,0,0]))
    r = np.degrees(np.arctan2(roll[:,2,1],roll[:,1,1]))
    r[r<-.0001] += 360
    key_frames = [0,90,105,120,144,168,183,198,223,247,271,286,301,391]
    latch = np.linalg.inv(t["upper"])@t["latch"]
    for mat, joint in [(fold,"cap_fold"),(roll,"cap_roll")]:
        pole=np.r_[j[joint]["origin"],1.]
        if np.linalg.norm(mat@pole-pole,axis=1).max()>1e-4:
            raise ValueError(f"Measured axis drift for {joint}")
    expected = {"fold":(f[[0,120,271,301,391]], [0,90,90,0,0]),
                "roll":(r[[0,120,168,223,271,391]], [0,0,180,180,0,0]),
                "latch":(latch[[0,168,183,198,391],1,3], [0,0,-2.6,0,0])}
    for name,(actual,values) in expected.items():
        if not np.allclose(actual,values,rtol=0,atol=.001):
            raise ValueError(f"Unexpected {name} stroke {actual}")
    return {str(i):dict(fold_deg=round(float(f[i]),4),roll_deg=round(float(r[i]),4),
                        latch_y_mm=round(float(latch[i,1,3]),5)) for i in key_frames}


def early_roll(moving, fixed, spec):
    key=next(p for p in fixed if p.name=="d_cap_key__body")
    axis=next(j for j in spec["joints"] if j["id"]=="cap_roll")
    xyz=np.asarray(axis["origin"])
    result={}
    for angle in [0,7,15,-7,-15]:
        overlaps=[]
        for item in moving:
            pose=item.shape.translate(-xyz).rotate((angle,0,0)).translate(xyz)
            overlap=pose ^ key.shape
            if not overlap.is_empty():
                overlaps.append(overlap)
        result[str(angle)]=sum(v.volume() for v in overlaps) if len(overlaps)<2 else md.Manifold.batch_boolean(overlaps,md.OpType.Add).volume()
    return result


def control_motion(train, dock, spec):
    """The train package exercises the latch, while its clip stays in its closed pose."""
    clip_joint = next(j for j in spec["joints"] if j["id"] == "clip_flex")
    axis_point = np.r_[clip_joint["origin"], 1.]
    clip = np.linalg.inv(dock["upper"]) @ dock["arm_clip"]
    angle = np.degrees(np.arccos(np.clip((np.trace(clip[:,:3,:3],axis1=1,axis2=2)-1)/2, -1, 1)))
    train_clip = np.linalg.inv(train["upper"]) @ train["arm_clip"]
    latch = np.linalg.inv(dock["upper"]) @ dock["latch"]
    spring = np.linalg.inv(dock["upper"]) @ dock["latch_spring"]
    if not np.allclose(train_clip, np.eye(4), atol=1e-5):
        raise ValueError("Train package moved the independent arm clip")
    if np.linalg.norm(clip @ axis_point-axis_point,axis=1).max()>1e-4:
        raise ValueError("Clip flexure anchor moved")
    if not np.allclose(angle[[168,220,257,294,331,450,487]], [0,12,0,12,0,12,0],atol=.001):
        raise ValueError("Clip never performed the full lift/return")
    if not np.allclose(latch[[0,346,398],1,3], [0,-2.6,0],atol=.0001):
        raise ValueError("Independent latch did not release and reset")
    if not np.allclose(spring[[0,346,398],1,1], [1,.896,1],atol=.0001):
        raise ValueError("Spring did not compress and return with the latch")
    return {str(i):dict(clip_degrees=round(float(angle[i]),4),latch_y_mm=round(float(latch[i,1,3]),4),
                        spring_axial_ratio=round(float(spring[i,1,1]),4))
            for i in [0,168,192,208,220,257,294,331,346,398,450,487]}


def self_intersections(parts):
    """All shoulder pieces have one rigid parent, so their mutual arrangement is constant."""
    overlaps=[]
    for i,first in enumerate(parts):
        for second in parts[i+1:]:
            if not boxes_close(first.bounds[None],second.bounds,0.)[0]:
                continue
            intersection=first.shape ^ second.shape
            volume=intersection.volume()
            if volume>VOLUME_TOL:
                overlaps.append(dict(parts=[first.name,second.name],volume_mm3=volume,
                                     bounds_mm=list(intersection.bounding_box())))
    return overlaps


def counterpart_intersection(items, peer, track, frame):
    mat = (np.linalg.inv(track[peer.group][frame])@track["s_nose"][frame])[:3]
    intersects=[]
    for item in items:
        if boxes_close(poses_of_box(item.corners,mat[None]),peer.bounds,0)[0]:
            overlap=item.shape.transform(mat)^peer.shape
            if not overlap.is_empty() and overlap.volume()>0:
                intersects.append(overlap)
    return md.Manifold.batch_boolean(intersects,md.OpType.Add)


def increased_contacts(result, original, candidate, peers, track):
    fixed={p.name:p for p in peers}
    flagged={(row["peer"],row["frames"][0]) for row in result["contacts"] if row["kind"]=="penetration"}
    new=[]
    for name,i in sorted(flagged):
        peer=fixed[name]
        old=counterpart_intersection(original,peer,track,i)
        now=counterpart_intersection(candidate,peer,track,i)
        delta=(now-old).volume()
        if delta>VOLUME_TOL:
            new.append(dict(peer=name,frame=i,new_region_mm3=delta,baseline_mm3=old.volume(),
                            candidate_mm3=now.volume()))
    return new


def verify_final_socket(final, solids, output):
    """Recheck the three replacement meshes in the standalone and docking builds."""
    spec = read(final/"scene.json")
    manifest = Path(spec["source"]["pink_mating_socket"]["source_manifest"])
    mating = manifest.parent/"scene"
    reference = registry(PUBLISHED)
    released = registry(final)
    shell, signature = candidate_solids(solids, released)
    by_name = lambda parts: {(p.group,p.name): digest(p.path) for p in parts}
    old, new = by_name(reference), by_name(released)
    changed = [p for p in released if old.get((p.group,p.name)) != new[p.group,p.name]]
    removed = sorted(old.keys()-new.keys())
    changes = read(manifest)["green_mould_replacements"]
    expected = {(c["group"],c["replace"]) for c in changes if "replace" in c}
    if expected != {(p.group,p.name) for p in changed} or removed != sorted(
            (c["group"],c["remove"]) for c in changes if "remove" in c):
        raise ValueError("Final release mesh changes do not match the socket manifest")
    combined = [Part(p.name[2:],p.group[2:],p.path) for p in registry(mating)
                if p.group.startswith("g_")]
    if by_name(combined) != new:
        raise ValueError("Combined and standalone green meshes differ")
    anim = read(final/"animation.json")
    train = tracks(anim)
    reference_tracks = tracks(read(PUBLISHED/"animation.json"))
    if train.keys() != reference_tracks.keys() or not all(
            np.array_equal(v,reference_tracks[k]) for k,v in train.items()):
        raise ValueError("Final release changed green transformation poses")
    kinematics(anim,spec)
    dock = {k[2:]:v for k,v in tracks(read(mating/"animation.json")).items() if k.startswith("g_")}
    clip_joint = next(j for j in spec["joints"] if j["id"]=="clip_flex")
    rel = np.linalg.inv(dock["upper"]) @ dock["arm_clip"]
    peak = np.degrees(np.arccos(np.clip((np.trace(rel[:,:3,:3],axis1=1,axis2=2)-1)/2,-1,1))).max()
    err = np.linalg.norm(rel @ np.r_[clip_joint["origin"],1] - np.r_[clip_joint["origin"],1],axis=1).max()
    if err>1e-4 or abs(peak-clip_joint["limits_deg"][1])>.001:
        raise ValueError("Docking tracks do not follow the final blade axis and travel")
    report = dict(scene=str(final), combined_scene=str(mating), revision=spec["source"]["revision"],
                  parts=len(shell), shell_triangles_sha256=signature, clip_peak_deg=float(peak),
                  replaced=sorted(expected), removed=removed, unchanged_pieces=len(new)-len(expected),
                  volume_tolerance_mm3=VOLUME_TOL)
    for label,track in [("standalone",train),("docking",dock)]:
        result = {}
        for peer in changed:
            # Find each peer's actual closest approach, increasing the search radius only as needed.
            for radius in (GAP,3.,10.,30.,100.):
                scan = contact_scan(label,shell,[peer],track,gap=radius)
                if scan["closest_by_peer"]:
                    break
            if not scan["closest_by_peer"]:
                raise ValueError("No clearance measured for "+peer.name)
            result[peer.name] = dict(closest=scan["closest_by_peer"][peer.name],contacts=scan["contacts"])
        report[label] = dict(frames=len(next(iter(track.values()))),peers=result)
    report["passed"] = not any(
        c["kind"]=="penetration" for label in ("standalone","docking")
        for peer in report[label]["peers"].values() for c in peer["contacts"])
    path = output/(report["revision"]+"_final_socket.json")
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    print(path,report["passed"])
    if not report["passed"]:
        raise SystemExit(1)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-only",action="store_true")
    parser.add_argument("--candidate",type=Path,default=PUBLISHED)
    parser.add_argument("--solids",type=Path,default=WORK/"solids")
    parser.add_argument("--output",type=Path,default=WORK/"motion")
    parser.add_argument("--final-socket",type=Path,help="Verify the assembled green and companion mating-scene trajectories")
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if args.final_socket:
        verify_final_socket(args.final_socket,args.solids,args.output)
        return
    spec=read(R9/"scene.json")
    anim=read(R9/"animation.json")
    train=tracks(anim)
    reference=registry(R9)
    peers=[p for p in reference if p.group!="s_nose"]
    old=[p for p in reference if p.group=="s_nose"]
    dock=tracks(read(DOCK/"animation.json"))
    clip=[p for p in peers if p.group=="arm_clip"]
    latch=[p for p in peers if p.group in ("latch","latch_spring")]
    report=dict(base=str(R9),base_revision=spec["source"],animation_sha256=digest(R9/"animation.json"),
                unit="mm",volume_tolerance_mm3=VOLUME_TOL,gap_search_mm=GAP,
                scope="Discrete published poses; the dock clip and latch are exercised independently of the mating train.",
                poses=kinematics(anim,spec),events=anim["events"],dock_control_motion=control_motion(train,dock,spec))
    if args.baseline_only:
        shell=old
    else:
        current=registry(args.candidate)
        ref_hash={(p.group,p.name):digest(p.path) for p in peers}
        cur_hash={(p.group,p.name):digest(p.path) for p in current if p.group!="s_nose"}
        if ref_hash!=cur_hash or digest(args.candidate/"animation.json")!=report["animation_sha256"]:
            raise ValueError("Non-shoulder geometry or published motion changed from the R9 train")
        if read(args.candidate/"scene.json")["joints"]!=spec["joints"]:
            raise ValueError("Published joint definitions changed")
        shell,signature=candidate_solids(args.solids,current)
        report.update(candidate=str(args.candidate),candidate_source=read(args.candidate/"scene.json")["source"],
                      export_triangles_sha256=signature,unchanged_meshes=len(cur_hash))
    report["shell_vs_train"]=contact_scan("s_nose vs all other train pieces",shell,peers,train)
    report["shell_vs_dock_controls"]=contact_scan("s_nose vs clip/latch/spring during independent docking actions",shell,clip+latch,dock)
    report["early_roll_key_overlap_mm3"]=early_roll(shell,peers,spec)
    report["rigid_shell_internal_overlaps"]=self_intersections(shell)
    if args.baseline_only:
        upper=[p for p in peers if p.group=="upper"]
        core=[p for p in peers if p.group=="s_core"]
        report["carrier_vs_D"]=contact_scan("s_core vs fixed car",core,upper,train)
        report["clip_vs_D"]=contact_scan("arm_clip vs its fixed neighbours",clip,upper,dock)
        report["latch_vs_D"]=contact_scan("latch slider vs fixed car",latch[:1],upper,dock)
        report["spring_seats"]=contact_scan("spring vs slider and fixed pilot",[next(p for p in latch if p.group=="latch_spring")],
                                         [next(p for p in latch if p.group=="latch"),next(p for p in upper if p.name=="latch_spring_pilot__pin")],dock)
        output="baseline.json"
    else:
        report["new_intersections"]=increased_contacts(report["shell_vs_train"],old,shell,peers,train)
        report["new_dock_control_intersections"]=increased_contacts(report["shell_vs_dock_controls"],old,shell,peers,dock)
        output=report["candidate_source"]["revision"]+".json"
    report["key_blocks_early_roll"]=report["early_roll_key_overlap_mm3"]["15"]>VOLUME_TOL
    report["motion_passed"]=report["key_blocks_early_roll"] and not (report.get("new_intersections") or report.get("new_dock_control_intersections"))
    report["rigid_shell_has_measurable_overlap"]=bool(report["rigid_shell_internal_overlaps"])
    path=args.output/output
    path.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print(path, "key",report["early_roll_key_overlap_mm3"],"motion passed",report["motion_passed"])
    for name,item in report.items():
        if isinstance(item,dict) and "contacts" in item:
            print(name, item["counts"],"positive",sum(h["kind"]=="penetration" for h in item["contacts"]))
    if not report["motion_passed"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
