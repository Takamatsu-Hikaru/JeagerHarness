"""Shot continuity checks (DESIGN §16): picture jumps, camera spikes/CONSTANT keys,
camera-pinned solid objects, and mid-shot hide_render/hide_viewport popping.

All thresholds match the original ``continuity_check.py`` verbatim:
- Picture jumps: ``> 2.5 * median(4 neighbours each side) + 1.0`` where reference does not jump.
- Camera turn spike: ``> 3.0 * median(neighbours) + 1.0 deg``;
  camera move spike: ``> 3.0 * median(neighbours)`` AND ``> 5 * percentile(v, 90)``.
- Camera-pinned allowlist: ``LENS_WORDS``.
- Popping: any ``hide_render`` / ``hide_viewport`` key value change in ``(f0, f1 - 1]``.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .. import render_views

# Exact constants from sr_tools/continuity_check.py (unchanged)
LENS_WORDS: tuple[str, ...] = (
    "lens",
    "flare",
    "glare",
    "optics",
    "vignette",
    "dust",
    "grain",
    "bloom",
    "airlight",
    "haze",
    "fog",
)
SAMPLE_W = 320
SAMPLE_H = 141
SUBTITLE_KEEP = 0.82
JUMP_K = 2.5
JUMP_ADD = 1.0
CAM_TURN_K = 3.0
CAM_TURN_ADD = 1.0
CAM_MOVE_K = 3.0
CAM_MOVE_P90_MULT = 5.0


def neigh_spikes(x: np.ndarray | Sequence[float], k: float, add: float) -> list[int]:
    """Return indices where ``x[i] > k * median(up to 4 neighbours on each side) + add``."""
    arr = np.asarray(x, dtype=np.float64)
    out: list[int] = []
    for i in range(len(arr)):
        nb = np.r_[arr[max(0, i - 4) : i], arr[i + 1 : i + 5]]
        if len(nb) and float(arr[i]) > k * float(np.median(nb)) + add:
            out.append(i)
    return out


def _to_gray_cropped(frame: str | Path | Image.Image | np.ndarray) -> np.ndarray:
    if isinstance(frame, (str, Path)):
        im = Image.open(frame).convert("L")
    elif isinstance(frame, Image.Image):
        im = frame.convert("L")
    else:
        arr = np.asarray(frame)
        if arr.ndim == 3:
            # Handle RGB/BGR uint8 or float consistently via PIL L
            im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("L")
        else:
            im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    resized = np.asarray(im.resize((SAMPLE_W, SAMPLE_H), Image.Resampling.BOX), dtype=np.float32)
    return resized[: int(SAMPLE_H * SUBTITLE_KEEP)]


def check_picture_jumps(
    ours_frames: Sequence[str | Path | Image.Image | np.ndarray],
    ref_frames: Sequence[str | Path | Image.Image | np.ndarray],
    *,
    f0: int = 0,
) -> dict[str, Any]:
    """Check 1: frame-to-frame luminance jumps in ``ours`` not matched by ``ref``."""
    if len(ours_frames) != len(ref_frames):
        raise ValueError(f"Frame sequence lengths differ: ours={len(ours_frames)} vs ref={len(ref_frames)}")
    if len(ours_frames) < 3:
        raise ValueError(f"Need at least 3 frames to check picture jumps, got {len(ours_frames)}")

    ours = [_to_gray_cropped(f) for f in ours_frames]
    ref = [_to_gray_cropped(f) for f in ref_frames]
    do = np.array([float(np.abs(ours[i] - ours[i - 1]).mean()) for i in range(1, len(ours))], dtype=np.float64)
    dr = np.array([float(np.abs(ref[i] - ref[i - 1]).mean()) for i in range(1, len(ref))], dtype=np.float64)

    so = set(neigh_spikes(do, JUMP_K, JUMP_ADD))
    sr = set(neigh_spikes(dr, JUMP_K, JUMP_ADD))
    jumps = [int(f0 + 1 + i) for i in sorted(so - sr)]
    return {
        "ok": len(jumps) == 0,
        "jumps": jumps,
        "ours_spikes": [int(f0 + 1 + i) for i in sorted(so)],
        "ref_spikes": [int(f0 + 1 + i) for i in sorted(sr)],
    }


def check_camera(
    v: Sequence[float],
    w: Sequence[float],
    const_keys: Sequence[int] = (),
    *,
    f0: int = 0,
) -> dict[str, Any]:
    """Check 2: single-frame camera rotation/translation spikes and CONSTANT step keys."""
    v_arr = np.asarray(v, dtype=np.float64)
    w_arr = np.asarray(w, dtype=np.float64)
    if len(v_arr) != len(w_arr):
        raise ValueError(f"Camera v and w lengths differ: {len(v_arr)} vs {len(w_arr)}")
    if len(v_arr) > 0:
        p90_v = float(np.percentile(v_arr, 90))
        big_move = {i for i in neigh_spikes(v_arr, CAM_MOVE_K, 0.0) if float(v_arr[i]) > CAM_MOVE_P90_MULT * p90_v}
        turn_spikes = set(neigh_spikes(w_arr, CAM_TURN_K, CAM_TURN_ADD))
        cs = sorted(turn_spikes | big_move)
        median_turn = float(np.median(w_arr))
    else:
        cs = []
        median_turn = 0.0
    cam_bad = [f"{f0 + i}->{f0 + i + 1} ({w_arr[i]:.1f} deg)" for i in cs]
    const_sorted = sorted({int(c) for c in const_keys})
    return {
        "ok": (len(cam_bad) == 0) and (len(const_sorted) == 0),
        "jumps": cam_bad,
        "spike_indices": [int(f0 + i) for i in cs],
        "const_keys": const_sorted,
        "median_turn_deg": round(median_turn, 4),
    }


def check_camera_pinned(pinned_names: Sequence[str]) -> dict[str, Any]:
    """Check 3: solid objects parented to the camera (lens-effect names in ``LENS_WORDS`` allowed)."""
    bad = [n for n in pinned_names if not any(k in n.lower() for k in LENS_WORDS)]
    allowed = [n for n in pinned_names if n not in bad]
    return {"ok": len(bad) == 0, "solid_pinned": bad, "allowed_lens": allowed}


def check_popping(pops: dict[str, Sequence[int]]) -> dict[str, Any]:
    """Check 4: objects with ``hide_render`` / ``hide_viewport`` switches inside the shot."""
    clean = {str(k): [int(f) for f in v] for k, v in pops.items() if v}
    return {"ok": len(clean) == 0, "pops": clean}


def readback_blend(
    blend_path: str | Path,
    *,
    f0: int | None = None,
    f1: int | None = None,
    blender: str | Path | None = None,
    timeout: int = 180,
) -> dict[str, Any]:
    """Run ``blender/camera_readback.py`` on a ``.blend`` file and return its JSON payload."""
    src = Path(blend_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Blend file not found: {src}")
    exe = render_views.find_blender(blender)
    if exe is None:
        raise FileNotFoundError("Blender executable not found")
    script = render_views.BLENDER_SCRIPTS_DIR / "camera_readback.py"
    with tempfile.TemporaryDirectory() as tmp:
        out_json = Path(tmp) / "readback.json"
        extra = [str(out_json)]
        if f0 is not None and f1 is not None:
            extra.extend([str(int(f0)), str(int(f1))])
        cmd = [str(exe), "-b", str(src), "--python-exit-code", "1", "--python", str(script), "--", *extra]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if res.returncode != 0 or "CAMERA_READBACK_OK" not in res.stdout:
            raise RuntimeError(
                f"camera_readback.py failed (rc={res.returncode}):\n"
                f"STDOUT: {res.stdout[-1000:]}\nSTDERR: {res.stderr[-1000:]}"
            )
        return json.loads(out_json.read_text(encoding="utf-8"))


def run_continuity_check(
    ours_frames: Sequence[str | Path | Image.Image | np.ndarray],
    ref_frames: Sequence[str | Path | Image.Image | np.ndarray],
    *,
    blend_path: str | Path | None = None,
    readback: dict[str, Any] | None = None,
    f0: int = 0,
    blender: str | Path | None = None,
) -> dict[str, Any]:
    """Run all 4 continuity checks (picture jumps + scene camera/pinned/popping)."""
    c1 = check_picture_jumps(ours_frames, ref_frames, f0=f0)
    rb = readback
    if rb is None and blend_path is not None:
        rb = readback_blend(blend_path, f0=f0, f1=f0 + len(ours_frames) - 1, blender=blender)

    if rb is not None:
        cam_f0 = int(rb.get("f0", f0))
        c2 = check_camera(rb.get("v", []), rb.get("w", []), rb.get("const", []), f0=cam_f0)
        c3 = check_camera_pinned(rb.get("pinned", []))
        c4 = check_popping(rb.get("pops", {}))
    else:
        c2 = {"ok": True, "jumps": [], "spike_indices": [], "const_keys": [], "median_turn_deg": 0.0, "skipped": True}
        c3 = {"ok": True, "solid_pinned": [], "allowed_lens": [], "skipped": True}
        c4 = {"ok": True, "pops": {}, "skipped": True}

    checks = {"picture_jumps": c1, "camera": c2, "camera_pinned": c3, "popping": c4}
    failed = [name for name, item in checks.items() if not item["ok"]]
    return {
        "ok": len(failed) == 0,
        "failed_checks": failed,
        "checks": checks,
    }


def _load_frame_dir(path: Path) -> list[Path]:
    files = sorted(
        p for p in path.iterdir() if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp")
    )
    if not files:
        raise FileNotFoundError(f"No image frames found in {path}")
    return files


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mechharness.vision continuity", description="Shot continuity 4-check suite")
    parser.add_argument("ours_dir", help="Directory of rendered frames")
    parser.add_argument("ref_dir", help="Directory of matching reference frames")
    parser.add_argument("--blend", default=None, help="Optional .blend file for camera/pinned/popping checks")
    parser.add_argument("--f0", type=int, default=0, help="Starting frame number")
    parser.add_argument("--blender", default=None)
    parser.add_argument("--out", default=None, help="Write JSON report to this path")
    args = parser.parse_args(argv)

    ours = _load_frame_dir(Path(args.ours_dir))
    ref = _load_frame_dir(Path(args.ref_dir))
    res = run_continuity_check(ours, ref, blend_path=args.blend, f0=args.f0, blender=args.blender)
    text = json.dumps(res, indent=2)
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
