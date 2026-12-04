"""Assemble the five published trains and both functioning shoulder catches."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
LIVE = ROOT.parent / "toq-oh/export"
CORE = LIVE / "scene_triple_RGB"
OUT = LIVE / "scene_five_ToQOh"
RECORD = ROOT / "notes/five"
COUNT = 632
ARMS = (
    ("p", "g", LIVE / "scene_green_pink_C5", -1, 260, 316, 310, 341, 343, 395),
    ("y", "b", LIVE / "scene_blue_yellow_B1", +1, 286, 342, 366, 405, 407, 459),
)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def write(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    os.replace(tmp, path)


def tracks(animation):
    return {k: np.asarray(v).reshape(-1,4,4) for k,v in animation["tracks"].items()}


def smooth(t, first, last):
    v = float(np.clip((t-first)/(last-first), 0, 1))
    return v*v*(3-2*v)


def ramp(t, a, b, first, last):
    return int(round(first + (last-first)*np.clip((t-a)/(b-a), 0, 1)))


def core_frame(t):
    if t <= 315:
        return t
    if t < 464:
        return 315
    return min(463, t-144)


def shoulder_frame(t, first, last, entry, lock):
    if t <= last:
        return ramp(t, first, last, 0, 46)
    if t < entry:
        return 46
    return ramp(t, entry, lock, 47, 149)


def store(src, dst):
    if dst.exists():
        if os.path.samefile(src, dst) or src.read_bytes() == dst.read_bytes():
            return
        raise ValueError(f"Different meshes claim {dst}")
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def add_geometry(part, source, lane, dest):
    part = deepcopy(part)
    for piece in part["pieces"]:
        for attr in ("mesh", "smooth_mesh"):
            if attr not in piece:
                continue
            src = source / piece[attr]
            name = lane + "_" + src.name
            store(src, dest/"meshes"/name)
            piece[attr] = "meshes/" + name
    return part


def train_base(t, side, start, end, upright, wheel_floor):
    """Tip the entire train from track level before its octagonal shank enters."""
    h = smooth(t, start, end)
    angle = -np.pi*.5*h
    cs, sn = np.cos(angle), np.sin(angle)
    m = np.eye(4)
    m[:3,:3] = [[cs, 0, sn], [0, 1, 0], [-sn, 0, cs]]
    drift = smooth(t, 0, 57)
    parked = np.array([48.*side*(1-drift)+11., side*224., wheel_floor])
    m[:3,3] = parked*(1-h) + upright[:3,3]*h
    return m


def publish():
    (OUT/"meshes").mkdir(exist_ok=True, parents=True)
    RECORD.mkdir(exist_ok=True, parents=True)
    spec = read(CORE/"scene.json")
    anim = read(CORE/"animation.json")
    parents = tracks(anim)
    indices = [core_frame(t) for t in range(COUNT)]
    all_tracks = {k: v[indices].copy() for k,v in parents.items()}
    parts = [add_geometry(g, CORE, "core", OUT) for g in spec["parts"]]
    materials = dict(spec["materials"])
    source = {"core": CORE.name, "core_scene_sha256": sha256((CORE/"scene.json").read_bytes()).hexdigest()}
    registrations = {}
    dt = np.dtype([("n","<f4",3), ("v","<f4",(3,3)), ("attr","<u2")])
    for arm, leg, path, side, a, b, fold_a, fold_b, entry, lock in ARMS:
        pair = read(path/"scene.json")
        pair_tracks = tracks(read(path/"animation.json"))
        receiver = leg+"_upper"
        spring = leg+"_arm_clip"
        root = arm+"_rear_car"
        registration = parents[receiver][315] @ np.linalg.inv(pair_tracks[receiver][0])
        registered_root = registration @ pair_tracks[root][0]
        inverse_start = np.linalg.inv(registered_root)
        assert np.allclose(registered_root[:3,:3], [[0,0,-1],[0,1,0],[1,0,0]])
        assert np.allclose(registration@pair_tracks[spring][0], parents[spring][315])
        # The five-car front photograph places the black undersides towards the
        # legs. The real axle is circular and runs longitudinally through an
        # annular disc. Reverse its original single-train quarter-turn here.
        mid_key, nose_key = arm+"_mid_car", arm+"_nose_car"
        wrist_local = np.linalg.inv(pair_tracks[mid_key]) @ pair_tracks[nose_key]
        pair_tracks[nose_key] = pair_tracks[mid_key] @ np.linalg.inv(wrist_local)
        source[arm] = path.name
        full_arm = [g for g in pair["parts"] if g["id"].startswith(arm+"_")]
        assert len(full_arm) == 4
        wheel_floor = -min(float(np.memmap(path/q["mesh"],mode="r",offset=84,dtype=dt)["v"][:,:,2].min())
                           for g in full_arm for q in g["pieces"])
        for group in full_arm:
            parts.append(add_geometry(group, path, arm, OUT))
            for q in group["pieces"]:
                materials[q["material"]] = pair["materials"][q["material"]]
        src_frames = [shoulder_frame(t,fold_a,fold_b,entry,lock) for t in range(COUNT)]
        for group in full_arm:
            key = group["id"]
            placed = [train_base(t,side,a,b,registered_root,wheel_floor) @ inverse_start @
                      registration @ pair_tracks[key][idx] for t,idx in enumerate(src_frames)]
            all_tracks[key] = np.asarray(placed)
        for t in range(entry, COUNT):
            all_tracks[spring][t] = registration @ pair_tracks[spring][src_frames[t]]
        registrations[arm] = dict(pair=path.name, registration=registration.tolist(), pair_frames=src_frames,
                                  wrist_rotation="inverse of source nose relative to middle; same circular axle",
                                  rise=[a,b], press=[entry,lock], start_ground_offset_mm=wheel_floor)
    events = [dict(e) for e in anim["events"] if 0 < e["frame"] <= 315]
    supplied = [(0,"五列烈车"),(260,"粉车起身"),(286,"黄车起身"),(310,"粉车翻出肩扣"),
                (343,"粉臂对准绿肩侧压"),(366,"黄车翻出肩扣"),(395,"粉臂止退"),
                (407,"黄臂对准蓝肩侧压"),(459,"黄臂止退"),(464,"红车头架翻出"),
                (514,"头部立起"),(545,"红车面门展开"),(567,"五车合体")]
    events.extend(dict(frame=t,name=s) for t,s in supplied)
    events.sort(key=lambda e:e["frame"])
    write(OUT/"animation.json", dict(fps=24,frame_count=COUNT,events=events,
                                    tracks={k:v.round(10).reshape(COUNT,16).tolist() for k,v in all_tracks.items()}))
    write(OUT/"scene.json", dict(unit="mm",up="+Z",front="-X",variant="烈车合体 · 五车",materials=materials,
                                parts=parts,source=source))
    write(RECORD/"registration.json", dict(core_frames=indices, arms=registrations))
    print(OUT, COUNT, len(parts), sum(len(g["pieces"]) for g in parts), flush=True)


if __name__ == "__main__":
    publish()
