"""Create an editable G1 candidate with both removed fists visible."""

import sys
from pathlib import Path

import bpy


def main():
    source, candidate = [Path(item).resolve() for item in sys.argv[sys.argv.index("--") + 1:]]
    if source == candidate or candidate.exists():
        raise ValueError("choose a fresh candidate file distinct from the delivered scene")
    bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)
    fists = {obj.get("Rigid part ID"): obj for obj in bpy.context.scene.objects
             if obj.type == "MESH" and obj.get("Rigid part ID", "").startswith("fist_")}
    if fists.keys() != {"fist_L", "fist_R"}:
        raise ValueError("expected the two removable exterior fists")
    for obj in fists.values():
        action = obj.animation_data.action
        if {curve.data_path for curve in action.fcurves} != {"hide_render", "hide_viewport"}:
            raise ValueError(f"{obj.name}: visibility repair expects only two visibility-only channels")
        obj.animation_data.action = None
        obj.hide_render = False
        obj.hide_viewport = False
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(candidate))


if __name__ == "__main__":
    main()
