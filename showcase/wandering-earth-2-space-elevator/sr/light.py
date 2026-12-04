"""Lights. Each function creates a new light object linked to the active collection and returns it."""
import bpy

from .util import die, vec3, euler_deg, look_quat, link


def _rgb(rgb, fn):
    if len(rgb) != 3:
        die(f"{fn}: rgb must have 3 numbers, got {rgb}")
    return tuple(float(c) for c in rgb)


def sun(name, rot_deg, strength, rgb=(1, 1, 1), angle_deg=1.0):
    """Sun lamp. rot_deg = XYZ euler degrees; the sun shines along its local -Z
    (rot (0,0,0) = straight down). strength in W/m^2 (daylight ~3-6, space ~6-15)."""
    import math
    d = bpy.data.lights.new(name, 'SUN')
    d.energy = float(strength)
    d.color = _rgb(rgb, "sun")
    d.angle = math.radians(float(angle_deg))
    d.use_shadow = True
    o = bpy.data.objects.new(name, d)
    o.rotation_euler = euler_deg(rot_deg, "rot_deg")
    return link(o)


def area(name, loc, look, size, power, rgb=(1, 1, 1)):
    """Square area light of edge `size` m at loc, pointing at `look`; power in W."""
    d = bpy.data.lights.new(name, 'AREA')
    d.shape = 'SQUARE'
    d.size = float(size)
    d.energy = float(power)
    d.color = _rgb(rgb, "area")
    d.use_shadow = True
    o = bpy.data.objects.new(name, d)
    o.location = vec3(loc, "loc")
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = look_quat(loc, look)
    return link(o)


def point(name, loc, power, rgb=(1, 1, 1), radius=0.1):
    """Point light; power in W, radius = soft shadow size in m."""
    d = bpy.data.lights.new(name, 'POINT')
    d.energy = float(power)
    d.color = _rgb(rgb, "point")
    d.shadow_soft_size = float(radius)
    d.use_shadow = True
    o = bpy.data.objects.new(name, d)
    o.location = vec3(loc, "loc")
    return link(o)
