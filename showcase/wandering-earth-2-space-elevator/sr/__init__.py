"""shot-replica shared Blender library. See sr/README.md and DESIGN.md section 5.

    import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
"""
import os as _os

ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))

from . import util, scene, cam, geo, mat, light, sky, asset, fx, comp, look, kit, proj  # noqa: E402,F401
