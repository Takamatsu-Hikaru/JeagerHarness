import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

def make_camera():
    keys = sr.cam.load_keys(str(HERE / "camera_keys.json"))
    cam = sr.cam.make("Sweep registered to Ark", lens=keys[0]["lens"])
    sr.cam.set_keys(cam, keys)
    cam.data.clip_start, cam.data.clip_end = .5, 200000
    return cam

def add_anchors():
    for name,point in json.loads((HERE / "camera_anchors.json").read_text()).items():
        sr.proj.anchor(name, point)
