"""Build a shot revision and render a bounded set of comparison frames."""
import argparse
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASH = r"C:\Program Files\Git\bin\bash.exe"
PYTHON = str(ROOT / ".venv/Scripts/python.exe")

def run(command):
    subprocess.run(command,cwd=ROOT,check=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("frames")
    parser.add_argument("--parts", nargs="+", choices=["rings","slabs","cables"])
    parser.add_argument("--quality", default="final", choices=["preview","final"])
    parser.add_argument("--use-scene",action="store_true")
    a = parser.parse_args()
    if not a.use_scene:
        run([BASH,"tools/bl.sh","assets/spine/build.py"]+(["--",*a.parts] if a.parts else []))
        run([BASH,"tools/bl.sh","shots/l8_spine/build.py"])
    frames = a.frames.split(",")
    for n in range(0,len(frames),12):
        group = ",".join(frames[n:n+12])
        run([BASH,"tools/render.sh","l8_spine","--frames",group,"--quality",a.quality])
        label = a.name if len(frames)<=12 else f"{a.name}_{n+1:03}"
        run([PYTHON,"-B","tools/compare.py","l8_spine","--frames",group,"--quality",a.quality,"--out",label])

if __name__=="__main__":
    main()
