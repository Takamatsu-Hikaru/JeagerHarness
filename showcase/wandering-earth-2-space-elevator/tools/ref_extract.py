"""Extract a shot's reference frames: shots/<shot>/ref/NNNN.jpg (NNNN = 0-based frame index).
usage: .venv/Scripts/python tools/ref_extract.py <shot> [--f0 A --f1 B] [--step N] [--force]
Range comes from shots.json unless --f0/--f1 are given (needed for shots not in shots.json)."""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import shot_range, ref_dir, extract_ref_frames, die  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("shot")
ap.add_argument("--f0", type=int)
ap.add_argument("--f1", type=int)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--force", action="store_true", help="re-extract frames that already exist")
a = ap.parse_args()
r = shot_range(a.shot, a.f0, a.f1)
if r is None:
    die(f"shot '{a.shot}' is not in shots.json - pass --f0 and --f1")
f0, f1 = r
if f1 < f0 or a.step < 1:
    die("bad range/step")
frames = list(range(f0, f1 + 1, a.step))
d = ref_dir(a.shot)
todo = frames if a.force else [f for f in frames if not os.path.isfile(os.path.join(d, f"{f:04d}.jpg"))]
if todo:
    extract_ref_frames(todo, d)
print(f"[ref] {a.shot}: frames {f0}..{f1} step {a.step}: {len(todo)} extracted, "
      f"{len(frames) - len(todo)} already present -> {d}")
