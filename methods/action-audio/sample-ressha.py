"""Read the delivered Blender joint animation and mark motion onset and settled pose."""

import hashlib
import json
import math
from pathlib import Path
import sys

import bpy


def main():
    output = Path(sys.argv[sys.argv.index("--") + 1])
    scene = bpy.context.scene
    start, end = scene.frame_start, scene.frame_end
    fps = scene.render.fps / scene.render.fps_base
    joints = [bpy.data.objects[name] for name in ("HEAD_door_L", "HEAD_door_R")]
    angles = []
    for frame in range(start, end + 1):
        scene.frame_set(frame)
        angles.append(tuple(math.degrees(joint.rotation_euler.z) for joint in joints))

    def changed(a, b):
        return any(abs(left - right) > 0.05 for left, right in zip(a, b))

    moving = next(index for index, row in enumerate(angles) if changed(row, angles[0]))
    last_outside = max(index for index, row in enumerate(angles) if changed(row, angles[-1]))
    settled = last_outside + 1
    if settled <= moving or settled + 2 >= len(angles):
        raise ValueError("Door sample requires an observed motion followed by a hold.")

    def cue(event, index, name, gain, rate):
        return {
            "event": event, "frame": start + index, "at": index / fps,
            "degrees": angles[index], "name": name, "gain": gain, "rate": rate,
        }

    blend = Path(bpy.data.filepath)
    trace = {
        "source": {
            "kind": "blender-joint-samples", "path": str(blend), "fps": fps,
            "sha256": hashlib.sha256(blend.read_bytes()).hexdigest(),
            "joints": [joint.name for joint in joints], "tolerance_degrees": 0.05,
            "initial_degrees": angles[0], "final_degrees": angles[-1],
        },
        "duration": len(angles) / fps,
        "cues": [
            cue("door_motion_onset", moving, "fx/release", 0.20, 0.85),
            cue("door_open_settled", settled, "fx/metal", 0.55, 0.85),
        ],
    }
    output.write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
