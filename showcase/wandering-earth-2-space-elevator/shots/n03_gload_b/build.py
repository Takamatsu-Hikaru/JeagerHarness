"""n03_gload_b - cabin monitor, G-LOAD 08.7 -> 09.4 (ref frames 1147-1184), round 2.
Same set/UI as n02_gload_a, camera closer and framed left of the monitor centre.
Build: bash tools/bl.sh shots/n03_gload_b/build.py
Textures are shared (shots/n02_gload_a/tex).
"""
import os, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
sys.path.insert(0, r"D:\Craft\projects\shot-replica\shots\n02_gload_a")
import sr                      # noqa: E402
import gload_scene as G        # noqa: E402

SHOT = "n03_gload_b"
F0, F1 = 1147, 1184

# ---- tunables
DIST = 0.93          # closer than round 1: reference content ~12% larger than ours was
CAM_X = 0.0
LOOK_X = -0.0278
LOOK_Z = -0.0171
CAM_Z = -0.035
YAW = 2.0
PITCH = -1.0
LENS = 40.0
FSTOP = 2.8
ROLL = 0.7
EXPOSURE = 0.05
GLOW = 0.65
VIGNETTE = 0.30
GRAIN = 0.025
SAT = 0.95

VALUES = {1147: "08.7", 1152: "08.8", 1157: "08.9", 1161: "09.0", 1168: "09.1",
          1171: "09.2", 1177: "09.3", 1182: "09.4"}

TEX = os.path.join(os.path.dirname(__file__), "..", "n02_gload_a", "tex")
TRACK = os.path.join(os.path.dirname(__file__), "cmp", "tile_track.json")


def ranges():
    keys = sorted(VALUES)
    return [(max(F0, f), min(F1, keys[i + 1] - 1) if i + 1 < len(keys) else F1, VALUES[f])
            for i, f in enumerate(keys)]


def main():
    G.build(SHOT, F0, F1, DIST, TEX, ranges(), track_path=TRACK, window_emit=5.5, screen_emit=2.0, cam_x=CAM_X, look_x=LOOK_X,
            yaw=YAW, pitch=PITCH, look_z=LOOK_Z, cam_z=CAM_Z, lens=LENS, fstop=FSTOP,
            exposure=EXPOSURE, glow=GLOW, vignette=VIGNETTE, grain=GRAIN, sat=SAT, roll=ROLL)


main()
