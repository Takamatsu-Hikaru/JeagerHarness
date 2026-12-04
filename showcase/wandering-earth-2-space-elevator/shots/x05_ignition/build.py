"""Rebuild x05 from the traced hardware, per-frame camera and animated launch effects.

Build the library once with: bash tools/bl.sh assets/ignition_hardware/build.py
Then: bash tools/bl.sh shots/x05_ignition/build.py
"""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import atmosphere
import camera_track
import fire

FIRST, LAST = 587, 659
LOOK = (0, 4.695, 8.829)
LENS = 28
ROLL = -8


def build():
    scene = sr.scene.reset('x05_ignition', FIRST, LAST)
    camera = sr.cam.make('Underslung camera', lens=LENS)
    sr.cam.set_keys(camera,[dict(f=FIRST, loc=(0,0,0), look=LOOK, roll=ROLL)])
    hardware = sr.asset.load('ignition_hardware')
    for obj in hardware.children_recursive:
        if 'trace_anchor' in obj:
            obj.name = 'anchor:' + obj['trace_anchor']
    atmosphere.lighting(scene,camera)
    atmosphere.backdrop(camera)
    atmosphere.volumes(camera)
    fire.build(camera)
    camera_track.apply(camera)
    scene.frame_set(FIRST)
    sr.scene.save(HERE/'scene.blend')


if __name__ == '__main__':
    build()
