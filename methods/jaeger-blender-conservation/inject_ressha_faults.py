"""Create a disposable negative fixture from the actual final Ressha scene."""

import sys
from pathlib import Path

import bpy


def keyed_change(obj, data_path, altered_value, restoration):
    for frame, value in ((193, restoration), (194, altered_value), (195, restoration)):
        setattr(obj, data_path, value)
        obj.keyframe_insert(data_path=data_path, frame=frame)


def main():
    source, candidate = [Path(item).resolve() for item in sys.argv[sys.argv.index("--") + 1:]]
    if source == candidate or candidate.exists():
        raise ValueError("the negative fixture must be a fresh file distinct from the delivered asset")
    bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)
    bpy.context.scene.frame_set(188)
    carrier = bpy.data.objects["black rotating door carrier 1"]
    keyed_change(carrier, "hide_render", True, False)
    left_panel = bpy.data.objects["DOOR_panel_frame_-1"]
    saved_location = left_panel.location.copy()
    moved = saved_location.copy()
    moved.x += 0.04
    keyed_change(left_panel, "location", moved, saved_location)
    rib = bpy.data.objects["door leading mould rib -1 0"]
    keyed_change(rib, "scale", rib.scale.copy() * 1.2, rib.scale.copy())
    field = bpy.data.objects["door upper recessed field -1"]
    if field.data.shape_keys is not None:
        raise ValueError("negative fixture expects an unmodified mesh shape key stack")
    field.shape_key_add(name="Basis")
    changed = field.shape_key_add(name="Audit defect")
    changed.data[0].co.z += 0.005
    keyed_change(changed, "value", 1.0, 0.0)
    bpy.data.objects.remove(bpy.data.objects["door leading mould rib 1 0"], do_unlink=True)
    bpy.context.scene.frame_set(188)
    bpy.ops.wm.save_as_mainfile(filepath=str(candidate))


if __name__ == "__main__":
    main()
