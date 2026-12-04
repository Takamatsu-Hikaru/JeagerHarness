"""Physical daylight sky (Nishita) as the world. Daylight shots only (DESIGN.md section 4)."""
import math

import bpy
from mathutils import Vector

from .util import euler_deg


def daylight(sun_rot_deg, haze=0.3, strength=1.0):
    """Replace the scene world with a Nishita sky whose sun position matches a sun lamp with
    rotation sun_rot_deg (pass the same rot_deg you gave sr.light.sun). The sky's own sun disc is
    off - the sun lamp does the direct light. haze 0..1 (more dust = whiter, hazier horizon),
    strength scales the whole sky (1.0 is calibrated for a sun lamp of strength ~4). Returns the world."""
    sc = bpy.context.scene
    to_sun = euler_deg(sun_rot_deg, "sun_rot_deg").to_matrix() @ Vector((0.0, 0.0, 1.0))
    el = math.asin(max(-1.0, min(1.0, to_sun.z)))
    rot = math.atan2(to_sun.x, to_sun.y)      # Nishita: dir = (cos el sin rot, cos el cos rot, sin el) (checked by render)
    w = bpy.data.worlds.get("world_sky") or bpy.data.worlds.new("world_sky")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'NISHITA'
    sky.sun_disc = False
    sky.sun_elevation = max(el, math.radians(0.5))
    sky.sun_rotation = rot
    sky.altitude = 100.0
    sky.air_density = 1.0
    h = max(0.0, float(haze))
    sky.dust_density = 0.3 + 3.0 * h
    sky.ozone_density = 1.0
    bg = nt.nodes.new("ShaderNodeBackground")
    # raw Nishita radiance is ~1-6 (zenith..horizon); x0.3 puts a strength=1 sky at the right level
    # next to a sun lamp of strength ~4 (sunlit white paint ~1.0, blue zenith ~0.3-0.7)
    bg.inputs["Strength"].default_value = 0.3 * float(strength)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    sky.location, bg.location, out.location = (-300, 0), (0, 0), (250, 0)
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    w["sr_sky"] = True
    sc.world = w
    return w
