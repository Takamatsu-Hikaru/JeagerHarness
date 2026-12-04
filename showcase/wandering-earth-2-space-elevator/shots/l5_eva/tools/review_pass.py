"""Run an L5 review pass with the project Blender queue, then make its contact sheet."""
import argparse,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
SHOT=ROOT/'shots/l5_eva'
BASH='C:/Program Files/Git/bin/bash.exe'
PY=str(ROOT/'.venv/Scripts/python.exe')
os.chdir(ROOT)
os.environ.update({k:str(SHOT/'tools') for k in ('TEMP','TMP','TMPDIR')})
os.environ['PYTHONDONTWRITEBYTECODE']='1'
def run(cmd):
    subprocess.run([str(c) for c in cmd],check=True)
ap=argparse.ArgumentParser()
ap.add_argument('label');ap.add_argument('frames');ap.add_argument('--asset',action='store_true');ap.add_argument('--scene',action='store_true')
ap.add_argument('--quality',choices=['preview','final'],default='preview')
ap.add_argument('--checks',action='store_true')
ap.add_argument('--structure-study',action='store_true')
a=ap.parse_args()
study=['--','--structure-study'] if a.structure_study else []
if a.asset:run([BASH,'tools/bl.sh','assets/eva_rig/build.py',*study])
if a.asset or a.scene:run([BASH,'tools/bl.sh','shots/l5_eva/build.py',*study])
run([BASH,'tools/render.sh','l5_eva','--frames',a.frames,'--quality',a.quality])
run([PY,'-B','tools/compare.py','l5_eva','--frames',a.frames,'--quality',a.quality,'--out',a.label])
if a.checks:
    with (SHOT/'cmp/anchor_errors.txt').open('w',encoding='utf8') as log:
        subprocess.run([PY,'-B','tools/anchors.py','l5_eva'],stdout=log,check=True)
    run([PY,'-B','tools/asset_preview.py','eva_rig'])