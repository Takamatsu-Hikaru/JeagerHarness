"""Bake the distant, defocused cargo set for the reverse angle. Run on the saved L6 through tools/bl.sh."""
import sys
sys.path.insert(0,r"D:\Craft\projects\shot-replica")
from pathlib import Path
import bpy,sr

scene=bpy.context.scene
scene.frame_set(2609)
for ob in scene.objects:
    if ob.name.startswith(("end_hull","end_blade","Angled recessed window","Machinery behind near spar","Hull approach shadow bank")):
        ob.animation_data_clear()
        ob.hide_render=True
sr.scene.quality("final")
scene.render.use_compositing=False
scene.render.film_transparent=False
scene.render.image_settings.file_format="OPEN_EXR"
scene.render.image_settings.color_mode="RGB"
scene.render.image_settings.color_depth="16"
scene.render.filepath=str(Path(__file__).resolve().parents[1]/"cargo_backing.exr")
bpy.ops.render.render(write_still=True)
