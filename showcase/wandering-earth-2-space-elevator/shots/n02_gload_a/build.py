"""n02_gload_a - cabin monitor, G-LOAD 07.2 -> 08.2 (ref frames 931-972), round 2.
Build: bash tools/bl.sh shots/n02_gload_a/build.py
Textures must exist: .venv/Scripts/python shots/n02_gload_a/gload_common.py
"""
import os, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
sys.path.insert(0, r"D:\Craft\projects\shot-replica\shots\n02_gload_a")
import sr                      # noqa: E402
import gload_scene as G        # noqa: E402

SHOT = "n02_gload_a"
F0, F1 = 931, 972

# ---- tunables
DIST = 1.22          # camera distance to screen (m)
CAM_X = 0.0
LOOK_X = 0.0
LOOK_Z = -0.011      # base look target; per-frame shake comes from the reference track
CAM_Z = -0.035
YAW = 2.0            # monitor right side turned away
PITCH = -1.0
LENS = 40.0
FSTOP = 2.8
ROLL = 0.7
EXPOSURE = 0.05
GLOW = 0.65
VIGNETTE = 0.30
GRAIN = 0.025
SAT = 0.95

VALUES = {931: "07.2", 935: "07.3", 938: "07.4", 941: "07.5", 945: "07.6",
          949: "07.7", 952: "07.8", 957: "07.9", 961: "08.0", 966: "08.1",
          968: "08.2"}

TEX = os.path.join(os.path.dirname(__file__), "tex")
TRACK = os.path.join(os.path.dirname(__file__), "cmp", "tile_track.json")


def ranges():
    keys = sorted(VALUES)
    return [(max(F0, f), min(F1, keys[i + 1] - 1) if i + 1 < len(keys) else F1, VALUES[f])
            for i, f in enumerate(keys)]


def main():
    G.build(SHOT, F0, F1, DIST, TEX, ranges(), track_path=TRACK, window_emit=3.6, screen_emit=1.68, cam_x=CAM_X, look_x=LOOK_X,
            yaw=YAW, pitch=PITCH, look_z=LOOK_Z, cam_z=CAM_Z, lens=LENS, fstop=FSTOP,
            exposure=EXPOSURE, glow=GLOW, vignette=VIGNETTE, grain=GRAIN, sat=SAT, roll=ROLL)


main()
