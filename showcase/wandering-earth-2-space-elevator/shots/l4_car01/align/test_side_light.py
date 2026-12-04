"""Block-out check of the moving shaft illumination on the round-one car."""
from pathlib import Path
import sys
import bpy
here=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(here),str(here.parents[1])]
import sr, lighting_r2
sc=bpy.context.scene
for o in list(sc.objects):
    if o.type == 'LIGHT' or o.name in ('moon_dot','column') or o.name.startswith('col_rib_'):
        bpy.data.objects.remove(o,do_unlink=True)
sc.animation_data_clear()
sc.view_settings.exposure=0.
lighting_r2.lighting(sc)
lighting_r2.soft_point(sc,sc.camera)
sr.scene.save(here/'align'/'side_light_test.blend')

