import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
from pathlib import Path
import bpy
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from foreground import build_subjects
from rail import build_rail

scene=sr.scene.reset('l5_eva')
build_subjects()
build_rail()
if '--structure-study' not in sys.argv:
    from atmosphere import spindle
    spindle()
scene.frame_set(2380)
collection=sr.geo.collection('eva_rig',list(scene.objects))
sr.asset.save(collection,'eva_rig')