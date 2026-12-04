"""Pass 10: split surface fill from volume light; fix foreground beam end; exposure."""
p = r"D:\Craft\projects\shot-replica\shots\x01_gantry\build.py"
s = open(p, encoding='utf-8').read()
rep = [
 ('LOOK = dict(key=8.2, haze=0.85, sky_strength=1.55, fog=0.0018,\n            grade_strength=0.82, glow=0.40, vignette=0.17, grain=0.013, exposure=0.10,',
  'LOOK = dict(key=8.0, haze=0.85, sky_strength=0.75, fog=0.0018,\n            grade_strength=0.82, glow=0.40, vignette=0.17, grain=0.013, exposure=0.14,'),
 ('p1 = world_at(150, 430, d0)', 'p1 = world_at(132, 318, d0)'),
 ('q1 = world_at(182, 425, d1)', 'q1 = world_at(155, 312, d1)'),
 # surface fills that do not light the volumes (keeps the steam directional)
 ('''_sun("front_fill", (0.10, 0.90, -0.34), 0.85, (1.0, 0.985, 0.95), 22.0,
     volume=0.10, diffuse=1.0, spec=0.4, shadow=False)''',
  '''_sun("front_fill", (0.10, 0.90, -0.34), 2.6, (1.0, 0.985, 0.95), 22.0,
     volume=0.0, diffuse=1.0, spec=0.4, shadow=False)
_sun("top_fill", (-0.15, 0.55, -0.85), 1.3, (0.94, 0.97, 0.98), 30.0,
     volume=0.0, diffuse=1.0, spec=0.15, shadow=False)
# the key sun contributes only a little volume light, so the steam is shaped mainly by the
# dedicated backlight and by its own shadowing
_lk = bpy.data.objects.get("look_sun")
if _lk:
    _lk.data.volume_factor = 0.8'''),
]
for a, b in rep:
    if a not in s:
        print("MISS:", a[:90].replace("\n", " | "))
    s = s.replace(a, b)
open(p, 'w', encoding='utf-8').write(s)
print("patched")
