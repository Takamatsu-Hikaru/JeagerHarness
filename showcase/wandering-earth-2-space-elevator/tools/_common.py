"""Shared helpers for the venv-python tools (not Blender)."""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_MP4 = os.path.join(ROOT, "ref", "source.mp4")
TMP = os.path.join(ROOT, ".agents", "tmp")
os.makedirs(TMP, exist_ok=True)
os.environ["TMP"] = os.environ["TEMP"] = TMP
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def die(msg, code=1):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def shots():
    with open(os.path.join(ROOT, "shots.json"), encoding="utf-8") as f:
        return json.load(f)["shots"]


def shot_range(shot, f0=None, f1=None):
    """(f0, f1): explicit args win, else shots.json; None if unknown."""
    if f0 is not None and f1 is not None:
        return int(f0), int(f1)
    s = shots().get(shot)
    if s:
        return int(s["f0"]), int(s["f1"])
    return None


def parse_frames(text):
    try:
        out = sorted({int(x) for x in str(text).split(",") if x.strip()})
    except ValueError:
        die(f"--frames must look like 660,700,740 (got {text!r})")
    if not out:
        die("--frames is empty")
    return out


def ref_dir(shot):
    return os.path.join(ROOT, "shots", shot, "ref")


def extract_ref_frames(frames, out_dir, quality=2):
    """Extract reference frames (0-based indices) from ref/source.mp4 to out_dir/NNNN.jpg.
    Uses one ffmpeg pass with a select filter, then renames. Returns list of written paths."""
    frames = sorted(set(int(f) for f in frames))
    if not frames:
        return []
    if not os.path.isfile(REF_MP4):
        die(f"reference video missing: {REF_MP4}")
    os.makedirs(out_dir, exist_ok=True)
    import shutil
    if not shutil.which("ffmpeg"):                     # fallback: OpenCV decode (no ffmpeg executable)
        import cv2
        cap = cv2.VideoCapture(REF_MP4)
        out, pos, last = [], 0, None
        want = set(frames)
        while pos <= frames[-1]:
            ok, img = cap.read()
            if not ok:
                die(f"reference video ended before frame {pos}")
            if pos in want:
                dst = os.path.join(out_dir, f"{pos:04d}.jpg")
                cv2.imwrite(dst, img, [cv2.IMWRITE_JPEG_QUALITY, 95])
                out.append(dst)
            pos += 1
        cap.release()
        return out
    tmpd = os.path.join(TMP, f"refx_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    # contiguous runs -> between(), keeps the filter expression short
    runs = []
    for f in frames:
        if runs and f == runs[-1][1] + 1:
            runs[-1][1] = f
        else:
            runs.append([f, f])
    expr = "+".join(f"between(n\\,{a}\\,{b})" for a, b in runs)
    script = os.path.join(tmpd, "filter.txt")
    with open(script, "w") as fh:
        fh.write(f"select='{expr}'")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", REF_MP4, "-filter_script:v", script,
           "-vsync", "0", "-q:v", str(quality), os.path.join(tmpd, "x_%06d.jpg")]
    cmd[6:6] = ["-t", f"{(frames[-1] + 3) / 30.0:.3f}"]     # stop decoding after the last frame
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        die(f"ffmpeg failed: {r.stderr[-800:]}")
    got = sorted(p for p in os.listdir(tmpd) if p.startswith("x_"))
    if len(got) != len(frames):
        die(f"ffmpeg returned {len(got)} frames, expected {len(frames)} (frames beyond the clip end?)")
    out = []
    for f, p in zip(frames, got):
        dst = os.path.join(out_dir, f"{f:04d}.jpg")
        os.replace(os.path.join(tmpd, p), dst)
        out.append(dst)
    try:
        os.remove(script)
        os.rmdir(tmpd)
    except OSError:
        pass
    return out


def ensure_ref(shot, frames):
    """Make sure shots/<shot>/ref/NNNN.jpg exist for frames; extract missing ones."""
    d = ref_dir(shot)
    missing = [f for f in frames if not os.path.isfile(os.path.join(d, f"{f:04d}.jpg"))]
    if missing:
        extract_ref_frames(missing, d)
    return [os.path.join(d, f"{f:04d}.jpg") for f in frames]


def bl_run(script, args, render_lock=False):
    """Run a Blender script through tools/bl.sh; returns (rc, output)."""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    if render_lock:
        env["BL_RENDER_LOCK"] = "1"
    bash = r"C:\Program Files\Git\bin\bash.exe"
    if not os.path.isfile(bash):
        bash = "bash"
    cmd = [bash, os.path.join(ROOT, "tools", "bl.sh").replace("\\", "/"), script.replace("\\", "/"), "--"] + list(args)
    r = subprocess.run(cmd, capture_output=True, cwd=ROOT, env=env)
    out = (r.stdout or b"").decode("utf-8", "replace") + (r.stderr or b"").decode("utf-8", "replace")
    return r.returncode, out
