"""Render or verify the x04 fix using the shared tools, from the project venv."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from unittest.mock import patch

import cv2


SHOT = Path(__file__).resolve().parent
ROOT = SHOT.parents[1]
TOOLS = ROOT / "tools"
SCENE = SHOT / "scene.blend"
BASH = r"C:\Program Files\Git\bin\bash.exe"
TRACED = (296, 305, 318, 330, 340)
PREVIEWS = range(294, 342)
STRIP = range(296, 341, 4)


def frame_path(quality, frame):
    return SHOT / "out" / quality / f"{frame:04}.png"


def stale(quality, frames):
    scene_time = SCENE.stat().st_mtime_ns
    result = []
    for frame in frames:
        path = frame_path(quality, frame)
        if not path.is_file() or path.stat().st_mtime_ns < scene_time:
            result.append(frame)
    return result


def require(quality, frames):
    missing = stale(quality, frames)
    if missing:
        raise SystemExit(f"Missing or older than scene.blend: {quality} {missing}")


def render():
    for quality, frames in (("preview", PREVIEWS), ("final", TRACED)):
        todo = stale(quality, frames)
        for i in range(0, len(todo), 12):
            values = ",".join(map(str, todo[i:i + 12]))
            subprocess.run([BASH, "tools/render.sh", SHOT.name, "--quality", quality,
                            "--frames", values], cwd=ROOT, check=True)
        require(quality, frames)


def comparison():
    require("final", TRACED)
    subprocess.run([sys.executable, TOOLS / "compare.py", SHOT.name, "--frames",
                    ",".join(map(str, TRACED)), "--quality", "final", "--out", "cmp_fix"],
                   cwd=ROOT, check=True)


def strip():
    require("preview", STRIP)
    # ref_strip normally prioritizes the previous production batch. Use one fresh
    # preview sequence for the entire strip while retaining its film reader and layout.
    script = TOOLS / "ref_strip.py"
    output = SHOT / "cmp" / "strip_fix.jpg"
    args = [str(script), ";".join(f"{SHOT.name}:{f}" for f in STRIP), str(output)]
    read = cv2.imread

    def read_preview(filename, *args, **kwargs):
        path = Path(filename)
        if path.parent == SHOT / "out" / "final_graded":
            path = frame_path("preview", int(path.stem))
        return read(str(path), *args, **kwargs)

    with patch.object(sys, "argv", args), patch.object(cv2, "imread", read_preview):
        runpy.run_path(str(script), run_name="__main__")


def continuity():
    require("preview", PREVIEWS)
    script = TOOLS / "continuity_check.py"
    run = subprocess.run

    def queued_probe(command, **kwargs):
        # The stock checker calls Blender directly for one read-only scene probe.
        # Run the identical script and arguments under the shared Blender lock.
        blender, background, blend, python, probe, separator, output = command
        assert Path(blender).name.lower() == "blender.exe"
        assert (background, python, separator) == ("-b", "--python", "--")
        return run([BASH, "tools/bl.sh", "--blend", Path(blend).as_posix(),
                    Path(probe).as_posix(), "--", Path(output).as_posix()],
                   cwd=ROOT, check=True, **kwargs)

    with tempfile.TemporaryDirectory(dir=SHOT / "cmp", prefix="probe_") as temp:
        with patch.object(tempfile, "gettempdir", return_value=temp), \
                patch.object(subprocess, "run", queued_probe), \
                patch.object(sys, "argv", [str(script), SHOT.name, "--quality", "preview"]):
            runpy.run_path(str(script), run_name="__main__")
    if "RESULT: PASS" not in (SHOT / "continuity.txt").read_text(encoding="utf-8"):
        raise SystemExit("Continuity failed; see continuity.txt")


def anchors():
    result = subprocess.run([sys.executable, TOOLS / "anchors.py", SHOT.name],
                            cwd=ROOT, capture_output=True, check=True, encoding="utf-8")
    print(result.stdout)
    if "[anchors] layout PASS" not in result.stdout:
        raise SystemExit("Projected anchors failed; see cmp/anchors_*.jpg")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("render", "check", "anchors", "compare", "strip", "continuity"))
    action = parser.parse_args().action
    (SHOT / "cmp").mkdir(exist_ok=True)
    os.chdir(ROOT)
    checks = {"render": render, "anchors": anchors, "compare": comparison, "strip": strip,
              "continuity": continuity}
    if action == "check":
        for test in (comparison, strip, anchors, continuity):
            test()
    else:
        checks[action]()
