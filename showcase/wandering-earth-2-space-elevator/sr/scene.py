"""Scene reset / quality presets / save. DESIGN.md section 4 render standard."""
import os

import bpy

from .util import die, shot_range

W, H, FPS = 1280, 564, 30

QUALITY = {
    #          samples  res%  mblur  vol_tile vol_samples vol_shadow shadow_res  rt_scale
    "preview": dict(samples=16, pct=50, mblur=False, tile='16', vsamp=32, vshadow=8, shadow_scale=0.5, rt_scale='2'),
    "final":   dict(samples=64, pct=100, mblur=True, tile='4', vsamp=96, vshadow=16, shadow_scale=1.0, rt_scale='1'),
}


def reset(shot_id=None, f0=1, f1=1):
    """Empty file with the render standard: EEVEE Next, 1280x564, 30 fps, AgX, black world.
    If shot_id is listed in shots.json and f0/f1 are left at their defaults (1, 1), the shot's
    frame range is taken from shots.json. Quality starts at 'preview'."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    if shot_id and (f0, f1) == (1, 1):
        r = shot_range(shot_id)
        if r:
            f0, f1 = r
    f0, f1 = int(f0), int(f1)
    if f1 < f0:
        die(f"reset: f1 ({f1}) < f0 ({f0})")
    sc.name = shot_id or "Scene"
    sc["sr_shot"] = shot_id or ""

    r = sc.render
    r.engine = 'BLENDER_EEVEE_NEXT'
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    r.pixel_aspect_x = r.pixel_aspect_y = 1.0
    r.fps, r.fps_base = FPS, 1.0
    sc.frame_start, sc.frame_end = f0, f1
    sc.frame_current = f0
    r.film_transparent = False
    r.use_compositing = True
    r.use_sequencer = False
    r.motion_blur_shutter = 0.5
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '8'
    r.image_settings.compression = 15
    r.use_file_extension = True

    vs = sc.view_settings
    sc.display_settings.display_device = 'sRGB'
    vs.view_transform = 'AgX'
    vs.look = 'None'
    vs.exposure = 0.0
    vs.gamma = 1.0
    sc.sequencer_colorspace_settings.name = 'sRGB'

    us = sc.unit_settings
    us.system, us.scale_length, us.length_unit = 'METRIC', 1.0, 'METERS'

    e = sc.eevee
    e.use_raytracing = True
    e.ray_tracing_method = 'SCREEN'
    e.ray_tracing_options.use_denoise = True
    e.ray_tracing_options.trace_max_roughness = 0.5
    e.use_fast_gi = True
    e.fast_gi_method = 'GLOBAL_ILLUMINATION'
    e.use_shadows = True
    e.shadow_ray_count = 1
    e.shadow_step_count = 6
    e.use_volumetric_shadows = True
    e.volumetric_light_clamp = 0.0
    e.volumetric_sample_distribution = 0.8
    e.volumetric_ray_depth = 16
    e.clamp_surface_indirect = 10.0
    e.motion_blur_steps = 1
    e.motion_blur_max = 32
    e.light_threshold = 0.01

    w = bpy.data.worlds.new("world_black")
    w.use_nodes = False
    w.color = (0.0, 0.0, 0.0)
    sc.world = w

    quality("preview")
    return sc


def quality(level):
    """Apply 'preview' or 'final' (DESIGN.md section 4) to the current scene."""
    if level not in QUALITY:
        die(f"quality: level must be one of {list(QUALITY)}, got {level!r}")
    q = QUALITY[level]
    sc = bpy.context.scene
    e = sc.eevee
    e.taa_render_samples = q["samples"]
    e.taa_samples = min(16, q["samples"])
    sc.render.resolution_percentage = q["pct"]
    sc.render.use_motion_blur = q["mblur"]
    sc.render.motion_blur_shutter = 0.5
    e.volumetric_tile_size = q["tile"]
    e.volumetric_samples = q["vsamp"]
    e.volumetric_shadow_samples = q["vshadow"]
    e.shadow_resolution_scale = q["shadow_scale"]
    e.ray_tracing_options.resolution_scale = q["rt_scale"]
    sc["sr_quality"] = level
    return level


def save(path):
    """Save the current file as .blend (nothing packed). Creates the folder if needed."""
    path = os.path.abspath(bpy.path.abspath(str(path)))
    if not path.lower().endswith(".blend"):
        die(f"save: path must end with .blend, got {path}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        bpy.context.preferences.filepaths.save_version = 0   # no .blend1 backups
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False, compress=False, relative_remap=False)
    print(f"[sr] saved {path}")
    return path
