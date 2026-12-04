"""Render and verify the L5 continuity pass using the project tools from the project root."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import cv2

SHOT = Path(__file__).resolve().parents[1]
ROOT = SHOT.parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import grade_match
import continuity_check

BASH = r'C:\Program Files\Git\bin\bash.exe'
FRAMES = (2316,2340,2355,2356,2385,2420,2457,2472)
ENTRY = tuple(range(2310,2323))
SEAM = tuple(range(2350,2363))
OUT = SHOT/'out'
CMP = SHOT/'cmp'
os.environ['TMP'] = os.environ['TEMP'] = os.environ['TMPDIR'] = str(ROOT/'.agents/tmp')
tempfile.tempdir = os.environ['TMP']
os.environ['PYTHONUTF8'] = '1'
os.chdir(ROOT)


def run(args, **kwargs):
    return subprocess.run(list(map(str,args)), check=True, **kwargs)


def rendered(frames, quality):
    scene_time = (SHOT/'scene.blend').stat().st_mtime
    for f in frames:
        image = OUT/quality/f'{f}.png'
        if not image.is_file() or image.stat().st_mtime < scene_time:
            raise RuntimeError(f'{image} needs a new render')


def render(frames, quality):
    saved = (SHOT/'scene.blend').stat().st_mtime
    pending = [f for f in frames if not (OUT/quality/f'{f}.png').exists()
               or (OUT/quality/f'{f}.png').stat().st_mtime < saved]
    for i in range(0,len(pending),12):
        batch = pending[i:i+12]
        run([BASH,'tools/render.sh','l5_eva','--quality',quality,'--frames',','.join(map(str,batch))])
    rendered(frames,quality)


def compare(quality,name):
    run([sys.executable,'tools/compare.py','l5_eva','--frames',','.join(map(str,FRAMES)),
         '--quality',quality,'--out',name])


def anchors():
    result = run([sys.executable,'tools/anchors.py','l5_eva'],stdout=subprocess.PIPE)
    (CMP/'anchors_fix.txt').write_bytes(result.stdout)
    print(result.stdout.decode('utf8','replace').splitlines()[-1],flush=True)


def strips():
    cut = [('l5_eva',f) for f in range(2472,2475)]+[('l6_cargo',f) for f in range(2475,2478)]
    frames = sorted(set(ENTRY+SEAM+(2472,2473,2474)))
    rendered(frames,'final')
    luts = grade_match.luts_of(json.loads((SHOT/'grade.json').read_text()))
    for f in set(frames).union(FRAMES):
        rgb = cv2.imread(str(OUT/'final'/f'{f}.png'))
        out = OUT/'final_graded'/f'{f}.png'
        out.parent.mkdir(exist_ok=True)
        if not cv2.imwrite(str(out),grade_match.apply_luts(rgb,luts)):
            raise OSError(out)
    for name,pairs in [('strip_entry_fix',[('l5_eva',f) for f in ENTRY]),
                       ('strip_fix',[('l5_eva',f) for f in SEAM]),('stitch_fix',cut)]:
        run([sys.executable,'tools/ref_strip.py',';'.join(f'{s}:{f}' for s,f in pairs),CMP/(name+'.jpg')])


def continuity():
    # The stock checker launches Blender directly. Route only its scene probe
    # through the project's queue; the checker, images and tolerances are unchanged.
    rendered(range(2310,2475),'preview')
    original = subprocess.run
    def queued(args, **kwargs):
        if args[0] == continuity_check.BLENDER:
            args = [BASH,'tools/bl.sh','--blend',args[2],args[4],*args[5:]]
            kwargs['check'] = True
        return original(args,**kwargs)
    with patch.object(sys,'argv',['continuity_check.py','l5_eva','--quality','preview']), \
         patch.object(subprocess,'run',queued):
        continuity_check.main()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage',choices=('sample','preview','final','anchors','continuity','strips'))
    stage = parser.parse_args().stage
    if stage=='sample':
        render(FRAMES,'preview')
        compare('preview','cmp_fix_study')
    elif stage=='preview':
        render(list(range(2310,2475)),'preview')
        continuity()
    elif stage=='final':
        render(sorted(set(ENTRY+SEAM+FRAMES+(2473,2474))),'final')
        compare('final','cmp_fix')
        strips()
    elif stage=='anchors':
        anchors()
    elif stage=='continuity':
        continuity()
    else:
        strips()
