import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
from pathlib import Path


def install(cam):
    """Replace timing on the original station-relative scaffold camera."""
    keys = sr.cam.load_keys(str(Path(__file__).with_name("cam_dense.json")))
    return sr.cam.set_keys(cam, keys)
