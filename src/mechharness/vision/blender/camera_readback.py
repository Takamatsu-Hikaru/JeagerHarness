"""Runs inside Blender: read back camera motion, CONSTANT keys, camera-pinned objects, and hide popping.

Usage::

    blender -b scene.blend --python camera_readback.py -- <out.json> [f0] [f1]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy
import numpy as np


def main() -> None:
    extra = sys.argv[sys.argv.index("--") + 1 :]
    out_path = Path(extra[0])
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        raise RuntimeError("Scene has no active camera")

    f0 = int(extra[1]) if len(extra) > 1 else int(sc.frame_start)
    f1 = int(extra[2]) if len(extra) > 2 else int(sc.frame_end)

    chain = []
    ob = cam
    while ob is not None:
        chain.append(ob)
        ob = ob.parent
    names = {o.name for o in chain}

    const: list[int] = []
    for o in chain:
        ad = o.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                const.extend(int(round(k.co.x)) for k in fc.keyframe_points if k.interpolation == "CONSTANT")

    pinned = sorted(
        {
            o.name
            for o in sc.objects
            if o.parent is not None
            and o.parent.name in names
            and o.name not in names
            and o.type not in {"CAMERA"}
            and not o.name.endswith("_landmarks")
        }
    )

    pops: dict[str, list[int]] = {}
    for o in sc.objects:
        ad = o.animation_data
        if not (ad and ad.action):
            continue
        for fc in ad.action.fcurves:
            if fc.data_path in ("hide_render", "hide_viewport"):
                vals = [(int(round(k.co.x)), k.co.y) for k in fc.keyframe_points]
                for (_fa, a), (fb, b) in zip(vals, vals[1:]):
                    if a != b and f0 < fb <= f1 - 1:
                        pops.setdefault(o.name, []).append(fb)

    P, R = [], []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        M = cam.matrix_world
        P.append(list(M.translation))
        R.append(list(M.to_quaternion()))

    P_arr = np.asarray(P, dtype=np.float64)
    R_arr = np.asarray(R, dtype=np.float64)
    for i in range(1, len(R_arr)):
        if float(np.dot(R_arr[i], R_arr[i - 1])) < 0.0:
            R_arr[i] = -R_arr[i]

    if len(P_arr) >= 2:
        v = np.linalg.norm(np.diff(P_arr, axis=0), axis=1).tolist()
        dots = np.clip(np.abs((R_arr[1:] * R_arr[:-1]).sum(axis=1)), -1.0, 1.0)
        w = np.degrees(2.0 * np.arccos(dots)).tolist()
    else:
        v, w = [], []

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(
            {
                "f0": f0,
                "f1": f1,
                "const": sorted(set(const)),
                "pinned": pinned,
                "pops": pops,
                "v": v,
                "w": w,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("CAMERA_READBACK_OK", f0, f1)


if __name__ == "__main__":
    main()
