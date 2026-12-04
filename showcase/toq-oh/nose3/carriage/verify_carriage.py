"""Verify the two published carriage packages against their Green S4 baselines.

Run with the project CAD Python (numpy, trimesh, scipy, manifold3d and libigl).
The --baseline-only mode reads the baseline meshes, verifies both published
tracks and measures the hard stop and release with the original Pink casting.
"""
import argparse
from functools import cached_property, lru_cache
import json
from pathlib import Path
import sys

import manifold3d as md
import numpy as np
from igl.copyleft.cgal import mesh_boolean

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "nose3/chest"))
import mating
import verify_motion as motion

EXPORT = PROJECT.parent/"toq-oh/export"
NOTES = PROJECT/"notes/nose3/N3C"
TOL = motion.VOLUME_TOL


class StlPart(motion.Part):
    @cached_property
    def shape(self):
        return mating.read_solid(self.path)

    @cached_property
    def constituent_solids(self):
        # Older material STLs contain intersecting closed components. Boolean
        # differences require the physical union, unlike a mere triangle soup.
        shells = self.shape.decompose()
        if len(shells)==1:
            return shells
        positive = [s for s in shells if s.volume()>0]
        for inner in (s for s in shells if s.volume()<0):
            mesh = inner.to_mesh64()
            reversed_mesh = md.Mesh64(np.array(mesh.vert_properties[:,:3],dtype=np.float64,order="C",copy=True),
                                      np.array(mesh.tri_verts[:,::-1],dtype=np.uint64,order="C",copy=True))
            cavity = md.Manifold(reversed_mesh)
            cb = np.array(cavity.bounding_box()).reshape(2,3)
            for index in sorted(range(len(positive)),key=lambda i:positive[i].volume()):
                outer = positive[index]
                bb = np.array(outer.bounding_box()).reshape(2,3)
                if (bb[0]<=cb[0]).all() and (bb[1]>=cb[1]).all() and (cavity-outer).volume()<TOL:
                    positive[index] = outer-cavity
                    break
            else:
                raise ValueError("Unassigned internal cavity in "+self.name)
        return positive


def canonical(name):
    return name.removeprefix("g_")


def scene(folder):
    parts = {canonical(p.name): StlPart(canonical(p.name),canonical(p.group),p.path)
             for p in motion.registry(folder)}
    animation = motion.read(folder/"animation.json")
    track = {canonical(g):v for g,v in motion.tracks(animation).items()}
    return parts, animation, track


def hashes(parts):
    return {name:motion.digest(p.path) for name,p in parts.items()}


def scene_layout(folder):
    spec = motion.read(folder/"scene.json")
    for field in ("variant","source"):
        spec.pop(field)
    for group in spec["parts"]:
        for piece in group["pieces"]:
            piece.pop("mesh")
    return spec


def physical_parts(parts):
    # F/R9 and S/S4 were exported into open material patches. Their original
    # closed mould parts have exactly the same oriented triangles in aggregate.
    out = {k:p for k,p in parts.items() if p.group not in ("s_nose","f_nose")}
    for group,branch in [("s_nose","chest"),("f_nose","assembly")]:
        root = NOTES/branch/"solids"
        facets = []
        for entry in motion.read(root/"parts.json"):
            part = motion.Part(entry["name"],group,root/(entry["name"]+".npz"))
            with np.load(part.path) as f:
                facets.append(f["v"][f["f"]])
            out[group+"/"+part.name] = part
        shipped = [motion.triangles(p.path) for p in parts.values() if p.group==group]
        if motion.triangle_digest(shipped) != motion.triangle_digest(facets):
            raise ValueError(group+" physical mould triangles differ from published surfaces")
    return out


@lru_cache(maxsize=None)
def component_boxes(part):
    solids = part.constituent_solids if isinstance(part,StlPart) else [part.shape]
    return solids,np.array([s.bounding_box() for s in solids]).reshape(-1,2,3)


def local_intersection(first, second, to_first):
    # Union the local overlaps, so overlapping shells of a legacy material
    # cannot cancel one another or double-count a contact.
    first_solids,first_bounds = component_boxes(first)
    second_solids,_ = component_boxes(second)
    hits = []
    for solid in second_solids:
        posed = solid.transform(to_first[:3])
        bounds = np.array(posed.bounding_box()).reshape(2,3)
        for i in np.flatnonzero(motion.boxes_close(first_bounds,bounds,0)):
            peer = first_solids[i]
            if posed.min_gap(peer,.0001)>2e-6:
                continue
            hit = posed ^ peer
            if hit.volume() < -TOL:
                # Coplanar mirrored mould faces can produce a negative-volume
                # sliver. Re-evaluate that pair with an exact predicate.
                pa,pb=posed.to_mesh64(),peer.to_mesh64()
                v,f,_=mesh_boolean(np.array(pa.vert_properties[:,:3]),np.array(pa.tri_verts,dtype=np.int64),
                                   np.array(pb.vert_properties[:,:3]),np.array(pb.tri_verts,dtype=np.int64),"intersect")
                if not len(f):
                    continue
                mesh=md.Mesh64(np.ascontiguousarray(v,np.float64),np.ascontiguousarray(f,np.uint64))
                mesh.merge()
                hit=md.Manifold(mesh)
                if hit.status()!=md.Error.NoError or hit.volume() < -TOL:
                    raise ValueError("Invalid exact overlap on "+first.name+" / "+second.name)
            if hit.volume()>1e-12:
                hits.append(hit)
    return md.Manifold.batch_boolean(hits,md.OpType.Add)


def added_overlap(now, before):
    if before.is_empty():
        return now
    added = now-before
    if -TOL<=added.volume()<=TOL and added.status()==md.Error.NoError:
        return added
    # Resolve coincident triangles and winding in the small local intersections.
    # CGAL is applied after intersection, never to entire overlapping car moulds.
    def arrays(s):
        m = s.to_mesh64()
        return np.array(m.vert_properties[:,:3],dtype=float),np.array(m.tri_verts,dtype=np.int64)
    v,f,_ = mesh_boolean(*arrays(now),*arrays(before),"minus")
    if not len(f):
        return md.Manifold()
    m = md.Mesh64(v,np.array(f,dtype=np.uint64,order="C",copy=True))
    m.merge()
    result = md.Manifold(m)
    if result.status()!=md.Error.NoError or result.volume() < -TOL:
        raise ValueError("Could not resolve the local penetration region")
    return result


def check_seat(parts, track):
    verified = NOTES/"chest/mating"
    reference = motion.read(verified/"checks.json")
    interface = motion.read(verified/"assembly_manifest.json")
    frame = reference["motion"]["fully_seated_frame"]
    placement = np.linalg.inv(track["upper"][frame]) @ track["p_shoulder"][frame]
    casting = parts["p_shoulder_casting__grey_joint"].shape.transform(placement[:3])
    probe = mating.retention(casting,parts["arm_clip__copper"].shape,parts["d__body"].shape,
                             np.array(interface["female_D_head_face"]))
    return dict(seated_frame=frame, probe=probe)


def seat_matches(a,b):
    if isinstance(a, dict):
        return a.keys()==b.keys() and all(seat_matches(x,b[k]) for k,x in a.items())
    if isinstance(a,list):
        return len(a)==len(b) and all(seat_matches(x,y) for x,y in zip(a,b))
    return bool(np.isclose(a,b,rtol=0.,atol=TOL))


def scan(changed, peers, original, track, cache):
    counts = {"distinct_pose_pairs_tested":0,"frame_pairs_tested":0,"local_overlap_tests":0}
    collisions, existing = [], set()
    by_name = {p.name:k for k,p in peers.items()}
    relative = {}
    checked = {}
    for name in changed:
        piece = peers[name]
        targets = [p for key,p in peers.items() if key!=name and (key not in changed or key>name)]
        checked[name] = {"same_group":sum(p.group==piece.group for p in targets),
                         "other_groups":sum(p.group!=piece.group for p in targets),
                         "pink":sum(p.group.startswith("p_") for p in targets)}
        locations = []
        for other in targets:
            groups = (other.group,piece.group)
            if groups not in relative:
                all_poses = list(motion.unique_poses(track,*groups))
                relative[groups] = (np.stack([x[0] for x in all_poses]),[x[1] for x in all_poses])
            matrices,frames = relative[groups]
            boxes = motion.poses_of_box(other.corners,matrices)
            for i in np.flatnonzero(motion.boxes_close(boxes,piece.bounds,.00001)):
                locations.append((other,matrices[i],frames[i]))
        counts["distinct_pose_pairs_tested"] += len(locations)
        counts["frame_pairs_tested"] += sum(len(frames) for _,_,frames in locations)
        for other,to_first,frames in locations:
            key = by_name[other.name]
            pose = to_first[:3].round(8)
            pose[pose==0] = 0
            tag = (name,key,pose.tobytes())
            if tag not in cache:
                now = local_intersection(piece,other,to_first)
                entry = dict(candidate_mm3=max(0.,now.volume()),volume_mm3=0.)
                if now.volume()>TOL:
                    before = local_intersection(original[name],original[key],to_first)
                    extra = added_overlap(now,before)
                    entry.update(baseline_mm3=max(0.,before.volume()),volume_mm3=max(0.,extra.volume()))
                    if extra.volume()>TOL:
                        entry["bounds_changed_car_mm"] = extra.bounding_box()
                cache[tag] = entry
                counts["local_overlap_tests"] += 1
            entry = cache[tag]
            if entry["volume_mm3"]>TOL:
                collisions.append(dict(part=name,peer=key,frames=frames,
                    relation="same_group" if piece.group==other.group else "moving_groups",**entry))
            elif entry["candidate_mm3"]>TOL:
                existing.add((name,key))
        print(name,"checked",len(targets),"peers; new locations",len(collisions),flush=True)
    return dict(frames=len(next(iter(track.values()))),checked=checked,counts=counts,
                positive_intersections=collisions,preexisting_overlap_pairs=sorted(existing))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline-only",action="store_true")
    p.add_argument("--green",type=Path,default=EXPORT/"scene_green_C5")
    p.add_argument("--combined",type=Path,default=EXPORT/"scene_green_pink_C5")
    p.add_argument("--out",type=Path,default=NOTES/"carriage/checks")
    args = p.parse_args()
    green_base, arm_base = EXPORT/"scene_green_S_final", EXPORT/"scene_green_pink_S"
    scenes = {"green":(green_base,args.green),"combined":(arm_base,args.combined)}
    report = dict(volume_tolerance_mm3=TOL, scope="For all changed pairs at every discrete published pose: (candidate A intersect candidate B) minus (original A intersect original B). Includes siblings on the same rigid body.")
    changes, green_hash, cache = {}, None, {}
    snapshots = {k:(scene(b if args.baseline_only else c), motion.digest((b if args.baseline_only else c)/"scene.json")) for k,(b,c) in scenes.items()}
    for label,(base,current) in scenes.items():
        if args.baseline_only:
            current = base
        original,_,_ = scene(base)
        (candidate,anim,track),scene_sha = snapshots[label]
        old_hash,cur_hash = hashes(original),hashes(candidate)
        if old_hash.keys()!=cur_hash.keys():
            raise ValueError("Unexpected piece inventory change in "+label)
        if scene_layout(base)!=scene_layout(current):
            raise ValueError("Published scene hierarchy, joints, materials or geometry placement changed in "+label)
        if motion.digest(base/"animation.json")!=motion.digest(current/"animation.json"):
            raise ValueError("Published animation differs in "+label)
        if green_hash is not None and {k:v for k,v in cur_hash.items() if not k.startswith("p_")}!=green_hash:
            raise ValueError("Green solids differ between standalone and complete arm packages")
        if label=="green":
            green_hash = cur_hash
        changed = sorted(k for k in cur_hash if cur_hash[k]!=old_hash[k])
        if any(candidate[k].group not in ("upper","lower") for k in changed):
            raise ValueError("Changes outside carriage groups")
        if label=="green":
            for name in changed:
                changes[name] = dict(old_sha256=old_hash[name],sha256=cur_hash[name])
        elif list(changes)!=changed:
            raise ValueError("Different changes staged in Green and full arm")
        peers = physical_parts(candidate)
        run = dict(scene=str(current),baseline=str(base),pieces=len(candidate),changed=changed,
                   sha256_animation=motion.digest(current/"animation.json"),
                   sha256_scene=scene_sha)
        old_peers = dict(peers)
        old_peers.update({k:original[k] for k in changed})
        run.update(scan(changed,peers,old_peers,track,cache))
        if label=="combined":
            run["seat"] = check_seat(candidate,track)
            original_probe = (run["seat"] if args.baseline_only else check_seat(original,track))
            run["same_seat_probe_as_baseline"] = seat_matches(original_probe,run["seat"])
            if not run["same_seat_probe_as_baseline"]:
                run["baseline_seat"] = original_probe
        report[label] = run
        print(label,"frames",anim["frame_count"],"changed",changed,
              "new intersections",len(run["positive_intersections"]),flush=True)
    report["changes"] = changes
    report["passed"] = (report["combined"]["same_seat_probe_as_baseline"]
                        and not any(report[label]["positive_intersections"] for label in scenes))
    args.out.mkdir(parents=True,exist_ok=True)
    path = args.out/("baseline.json" if args.baseline_only else args.green.name+".json")
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    print(path,report["passed"],flush=True)
    if not report["passed"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
