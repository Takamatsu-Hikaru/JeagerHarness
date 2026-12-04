"""Film looks in one call (lights + world + view transform look + compositor grade).

    sr.look.space(sc, sun_rot_deg=(60, 0, 40))      # hard single sun, deep black shadows, teal-grey grade
    sr.look.day(sc, sun_rot_deg=(50, 0, -30))       # hazy daylight launch look, pale teal sky, lifted blacks

Both are tuned against reference frames (space: 2535 2590 2700 2740 1730; day: 80 270 700); see
docs/look_match.jpg. They add lights named look_* (re-calling replaces them) and rebuild the
compositor (call them AFTER sr.comp.setup if you used it, or instead of it).
"""
import math

import bpy
from mathutils import Vector

from .util import die, euler_deg, look_quat, link
from . import comp as _comp
from . import sky as _sky

# grade values (lift, gamma, gain colours, saturation) at grade_strength = 1
_SPACE = dict(lift=(0.965, 1.003, 0.985), gamma=(0.94, 1.07, 1.0), gain=(0.93, 0.97, 0.94), sat=0.75)
_DAY = dict(lift=(0.99, 1.003, 1.0), gamma=(0.93, 1.06, 0.99), gain=(0.95, 1.02, 0.97), sat=0.85)


def _clear_look_lights():
    for o in list(bpy.data.objects):
        if o.name.startswith("look_") and o.type == 'LIGHT':
            d = o.data
            bpy.data.objects.remove(o)
            if d.users == 0:
                bpy.data.lights.remove(d)


def _sun(name, direction, strength, rgb, angle_deg, shadow=True):
    """Sun lamp shining ALONG `direction` (world vector)."""
    d = bpy.data.lights.new(name, 'SUN')
    d.energy = float(strength)
    d.color = rgb
    d.angle = math.radians(angle_deg)
    d.use_shadow = shadow
    o = bpy.data.objects.new(name, d)
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = look_quat((0, 0, 0), Vector(direction))
    link(o, bpy.context.scene.collection)
    return o


def _mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def _grade(sc, preset, strength, glow, vignette, grain, exposure, saturation):
    nt = _comp.setup(sc, glow=glow, grade="neutral", vignette=vignette, grain=grain,
                     exposure=exposure, saturation=saturation)
    cb = nt.nodes.get("grade_neutral")
    hs = nt.nodes.get("saturation")
    s = max(0.0, float(strength))
    for key, ident in (("lift", "Color Lift"), ("gamma", "Color Gamma"), ("gain", "Color Gain")):
        cb.inputs[ident].default_value = (*_mix((1.0, 1.0, 1.0), preset[key], s), 1.0)
    hs.inputs["Saturation"].default_value = float(saturation) * (1.0 + (preset["sat"] - 1.0) * s)
    return nt


def space(scene=None, sun_rot_deg=(60.0, 0.0, 40.0), key=5.0, fill=0.05, grade_strength=1.0,
          rim=0.1, glow=0.35, vignette=0.3, grain=0.015, exposure=0.0):
    """Space look: one hard sun (strength `key`, rot like sr.light.sun), a cool shadowless bounce from
    the opposite side (`fill` x key) and a faint cool rim from behind-below (`rim` x key) so shadow
    sides read dark teal instead of pure black, black world, AgX high contrast, fog-glow bloom,
    teal-grey low-saturation grade with crushed blacks. grade_strength 0 = neutral, 1 = film."""
    sc = scene or bpy.context.scene
    _clear_look_lights()
    shine = euler_deg(sun_rot_deg, "sun_rot_deg").to_matrix() @ Vector((0.0, 0.0, -1.0))
    _sun("look_sun", shine, key, (1.0, 0.985, 0.96), 0.3)
    if fill > 0:
        _sun("look_bounce", -shine + Vector((0, 0, 0.3)), key * fill, (0.68, 0.82, 0.84), 8.0, shadow=False)
    if rim > 0:
        side = Vector((-shine.y, shine.x, 0.0))
        if side.length < 1e-3:
            side = Vector((1.0, 0.0, 0.0))
        _sun("look_rim", side.normalized() + Vector((0, 0, 0.6)), key * rim, (0.7, 0.86, 0.9), 3.0, shadow=True)
    w = bpy.data.worlds.get("world_black") or bpy.data.worlds.new("world_black")
    w.use_nodes = False
    w.color = (0.0, 0.0, 0.0)
    sc.world = w
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - High Contrast'
    sc["sr_look"] = "space"
    return _grade(sc, _SPACE, grade_strength, glow, vignette, grain, exposure, 1.0)


def day(scene=None, sun_rot_deg=(50.0, 0.0, -30.0), key=6.5, haze=0.6, sky_strength=0.45,
        fog=0.0006, grade_strength=1.0, glow=0.25, vignette=0.2, grain=0.015, exposure=0.0,
        haze_rgb=(0.45, 0.56, 0.58)):
    """Hazy daylight launch look: soft sun (`key`), Nishita sky (`haze`, `sky_strength`), pale teal
    distance haze (compositor, from depth: `fog` per metre, 0.0006 ~ half-gone at ~1.1 km, colour
    `haze_rgb` scene-linear), lifted blacks,
    low-saturation teal grade, AgX base contrast."""
    sc = scene or bpy.context.scene
    _clear_look_lights()
    shine = euler_deg(sun_rot_deg, "sun_rot_deg").to_matrix() @ Vector((0.0, 0.0, -1.0))
    _sun("look_sun", shine, key, (1.0, 0.96, 0.9), 3.0)
    _sky.daylight(sun_rot_deg, haze=haze, strength=sky_strength)
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc["sr_look"] = "day"
    nt = _grade(sc, _DAY, grade_strength, glow, vignette, grain, exposure, 1.0)
    if fog > 0:
        _depth_haze(sc, nt, fog, haze_rgb)
    return nt


def _depth_haze(sc, nt, fog, rgb, cap=0.92):
    """Compositor distance haze: mix toward `rgb` by 1-exp(-depth*fog) (capped), before the grade.
    (A world volume would also extinguish the sun over the whole clip range - unusable.)"""
    sc.view_layers[0].use_pass_z = True
    rl = nt.nodes.get("render")
    ex = nt.nodes.get("exposure")

    def m(op, a, b=None, x=0, y=-400):
        n = nt.nodes.new("CompositorNodeMath")
        n.operation = op
        n.location = (x, y)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if hasattr(v, "is_output"):
                nt.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = float(v)
        return n.outputs[0]
    f = m('MINIMUM', m('SUBTRACT', 1.0, m('EXPONENT', m('MULTIPLY', rl.outputs["Depth"], -float(fog)))), cap)
    mix = nt.nodes.new("CompositorNodeMixRGB")
    mix.name = mix.label = "haze"
    mix.location = (120, -150)
    nt.links.new(f, mix.inputs[0])
    nt.links.new(rl.outputs["Image"], mix.inputs[1])
    mix.inputs[2].default_value = (*rgb, 1.0)
    nt.links.new(mix.outputs[0], ex.inputs["Image"])
