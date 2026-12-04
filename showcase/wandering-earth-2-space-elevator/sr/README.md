# sr — shared Blender 4.5 library (shot-replica)

```python
import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
```
Run scripts with `bash tools/bl.sh my_script.py [-- args]` (never call blender.exe directly).
Rotations are XYZ euler **degrees**, units metres, Z up. Every function raises `RuntimeError("[sr] ...")`
with a plain message on bad input. Self-test: `shots/_selftest/build.py`, `assets/_selftest_box/build.py`.

## scene / cam
| call | example |
|---|---|
| `sr.scene.reset(shot_id, f0, f1)` | `sc = sr.scene.reset("l6_cargo")` (range from shots.json if f0/f1 omitted) |
| `sr.scene.quality(level)` | `sr.scene.quality("final")` (render.sh does this for you) |
| `sr.scene.save(path)` | `sr.scene.save(r"D:\...\shots\l6_cargo\scene.blend")` |
| `sr.cam.make(name, lens, sensor)` | `cam = sr.cam.make("cam", lens=35)` (becomes scene camera, clip 0.05..20000 m) |
| `sr.cam.set_keys(cam, keys)` | `sr.cam.set_keys(cam, [{"f":660,"loc":[0,-30,5],"look":[0,0,5]}, {"f":700,"loc":[0,-25,9],"look":[0,0,12],"roll":3,"lens":40,"interp":"LINEAR"}])` |
| `sr.cam.shake(cam, f0, f1, amp_loc, amp_rot_deg, freq, seed)` | `sr.cam.shake(cam, 600, 659, amp_loc=0.03, amp_rot_deg=0.3, freq=8)` — call AFTER set_keys |
| `sr.cam.load_keys(path)` | `sr.cam.set_keys(cam, sr.cam.load_keys("keys.json"))` |

Key extras: `"rot":[rx,ry,rz]` instead of `look`; `"up":[x,y,z]` (default +Z) for look-at keys looking
straight up/down; `"focus"`/`"fstop"` enable DOF. Rotation is keyed as quaternions in one hemisphere:
no flips, but keys >150 deg apart turn the short way — add an intermediate key for big turns/rolls.

## geo (mesh objects; scale baked, loc/rot kept as object transform)
| call | example |
|---|---|
| `box(name, size, loc, rot, bevel, mat)` | `sr.geo.box("hull", (12,4,3), loc=(0,0,1.5), bevel=0.05, mat=sr.mat.hull_white())` |
| `cyl(name, radius, depth, loc, rot, verts, bevel, mat)` | `sr.geo.cyl("drum", 6, 10, rot=(0,0,0), verts=64)` (axis Z) |
| `tube(name, p0, p1, radius, verts, mat)` | `sr.geo.tube("pipe", (0,0,0), (5,0,2), 0.1)` (origin = p0) |
| `truss(name, p0, p1, width, bays, chord_r, mat)` | `sr.geo.truss("mast", (0,0,0), (0,0,30), 1.5, 20, mat=sr.mat.metal_bright())` |
| `ring(name, radius, minor, loc, rot, segs, mat)` | `sr.geo.ring("ring", 40, 1.2, segs=128)` (torus in local XY) |
| `label(text, height, loc, rot, mat, font, extrude)` | `sr.geo.label("UEG 02", 0.8, loc=(0,-2.01,2), rot=(90,0,0))` — height = capital height; faces +Z, rot (90,0,0) faces -Y; Chinese: `font=r"C:\Windows\Fonts\msyhbd.ttc"` |
| `join(objs, name)` | `sr.geo.join([a,b,c], "legs")` (keeps first object's transform) |
| `collection(name, objs)` | `coll = sr.geo.collection("car", parts)` (moves objs into it) |
| `array_linear(obj, count, offset)` | `sr.geo.array_linear(lamp, 8, (1,0,0))` (bakes copies into the mesh, world offset) |
| `array_radial(obj, count, axis, center)` | `sr.geo.array_radial(spoke, 12, 'Z', (0,0,0))` |

## mat (cached by name: same name -> same datablock, other args ignored)
`hull_white(name, wear, panel)`, `hull_grey(name, value, wear)`, `metal_dark(name, rough)`, `metal_bright(name, rough)`,
`paint(name, rgb, rough, wear)`, `emit(name, rgb, strength)`, `glass_dark(name)`, `foil_gold(name)`,
`image(name, path, emit, alpha, coords="generated"|"uv")`.
Example: `sr.mat.paint("stripe_yellow", (0.8,0.55,0.02))`. Panel lines / grime are object-space
(metres), so they need no UVs and stay the same size on big and small parts. `image` with
`coords="generated"` fills the object's local XY box — use a thin `geo.box` lying in XY, then rotate.

## light / sky
`sr.light.sun("sun", (50,0,30), 5.0, rgb=(1,.97,.92), angle_deg=0.5)` — shines along local -Z.
`sr.light.area("key", loc, look, size, power_W)`, `sr.light.point("lamp", loc, power_W, radius=0.1)`.
`sr.sky.daylight(sun_rot_deg, haze=0.3, strength=1.0)` — Nishita sky matched to the sun lamp's rotation
(pass the same rot); strength 1 is calibrated for a sun lamp of ~4. Daylight shots only.

## asset
`sr.asset.save(coll, "car")` -> `build/assets/car.blend`. `root = sr.asset.load("car", loc=(0,0,10), rot=(0,0,90), scale=1)`
returns an empty; the asset's objects are copies parented to it, in a new collection. Loading twice
works (meshes/materials are shared between copies: `obj.data = obj.data.copy()` before editing one).

## fx (owned by the FX worker from now on)
`sr.fx.plume(name, loc, direction, length, radius, rgb, strength, seed)` — emissive animated cone + child point light `<name>_glow`.
`sr.fx.smoke_volume(name, loc, size, density, rgb, noise_scale, drift, ms=None)` — noisy ellipsoid volume; create lights first (fake multiple scattering is derived from them).
v2 (see `sr/fx_README.md`): `sr.fx.jet` (3D booster flame, `plume(kind="jet")`), `smoke_volume(kind="billow"|"jet")`, `sr.fx.streaks` + `edge_points` + `screen_path` (ascent airflow), `sr.fx.fireball`, `sr.fx.flash`.

## comp
`sr.comp.setup(sc, glow=0.3, grade="teal_dark"|"day_haze"|"neutral", vignette=0.25, grain=0.02, exposure=0.0, saturation=1.0)`
Rebuilds the compositor: exposure -> fog glow (threshold 1.0) -> lift/gamma/gain grade -> saturation ->
radial vignette -> animated multiplicative grain. Verified to change the written PNGs in headless renders.

## proj / anchors / lines (DESIGN.md section 14)
Pixels are in the 1280x564 reference frame (origin top-left, y down) whatever the render %; depth = metres
along the camera view axis. The camera is evaluated at the given frame (animated loc/rot/shake/lens/shift).
| call | example |
|---|---|
| `sr.proj.project(cam, frame, point) -> (px, py, depth)` | `x, y, d = sr.proj.project(cam, 2740, (0, 0, 16))` (depth < 0 = behind camera) |
| `sr.proj.unproject(cam, frame, px, depth) -> Vector` | `p = sr.proj.unproject(cam, 2740, (402, 18), 85.0)` |
| `sr.proj.place_at(obj, cam, frame, px, depth, height_px=None)` | `sr.proj.place_at(tank, cam, 2740, (900, 300), 60, height_px=80)` (scales about the origin) |
| `sr.proj.quad_at(name, cam, frame, corners_px, depths, mat=None)` | `sr.proj.quad_at("far_card", cam, 3100, [(0,564),(1280,564),(1280,300),(0,300)], 900, mat=m)` (has UVs: `sr.mat.image(..., coords="uv")`) |
| `sr.proj.box_at(name, cam, frame, rect_px, depth, thickness, mat=None)` | `sr.proj.box_at("slab", cam, 2610, (700,100,900,250), 40, 5)` (front face covers the rect) |
| `sr.proj.anchor(name, world_point_or_obj, parent=None)` | `sr.proj.anchor("drum.top_left", (-12, 0, 16), parent=drum)` -> empty `anchor:drum.top_left` |

Checked against real renders: a projected point lands within 0.7 px of where EEVEE draws it (3 frames,
animated lens 30->60 mm, shift_x, roll). Gotcha: a freshly created/moved object has a stale `matrix_world`
until `bpy.context.view_layer.update()` (project/unproject call frame_set, which updates it).

Tools:
- `.venv/Scripts/python tools/lines_draw.py <shot> [--frames a,b]` -> `shots/<shot>/lines/NNNN.jpg`: reference frame,
  every traced line coloured by kind (silhouette yellow, fold blue, seam orange, step magenta, paint green), anchors red.
- `.venv/Scripts/python tools/anchors.py <shot> [--frames a,b] [--threshold 25]` -> table (anchor, frame, ref px, ours px, err)
  + PASS/FAIL per anchor + `shots/<shot>/cmp/anchors_NNNN.jpg` (yellow = traced, cyan = ours, red = error). Anchors missing
  from the scene or behind the camera FAIL. Example: `shots/_selftest/LINES.json`.

## look (film looks in one call; tuned against reference frames, see docs/look_match.jpg)
| call | example |
|---|---|
| `sr.look.space(sc, sun_rot_deg, key=5, fill=0.05, grade_strength=1, rim=0.1, glow=0.35, vignette=0.3, grain=0.015, exposure=0)` | `sr.look.space(sc, sun_rot_deg=(50,0,-55))` |
| `sr.look.day(sc, sun_rot_deg, key=6.5, haze=0.6, sky_strength=0.45, fog=0.0006, grade_strength=1, ..., haze_rgb=(.45,.56,.58))` | `sr.look.day(sc, sun_rot_deg=(40,0,-150), fog=0.001)` |

`space`: one hard sun + shadowless cool bounce (fill x key) + faint cool rim (rim x key), black world,
AgX High Contrast, bloom, teal-grey grade with crushed blacks. `day`: soft sun, Nishita sky, depth-based
compositor haze (fog per metre), AgX Medium High Contrast, lifted teal grade. Both add lights named
`look_*` (re-calling replaces them) and rebuild the compositor - call them instead of / after
`sr.comp.setup`. Measured on the test scenes: space lit areas RGB ~195,199,194 and median ~31 (ref 2740:
192,204,193 / 33); day backlit scene median 99 (ref 80: 109). Pick `sun_rot_deg` per shot so the sun
grazes the main surfaces - flat frontal sun makes everything uniformly white.

## kit (film-style parts; each returns ONE joined mesh object; all take name=, and most loc=, rot=)
| call | example |
|---|---|
| `hull_block(size, seed, plating=True, label=None, markings=True, dirty=False)` | `sr.kit.hull_block((12,5,4), seed=3, label="UEG 02", loc=(0,0,2))` |
| `module_cyl(radius, length, seed)` (axis Z) | `sr.kit.module_cyl(2.5, 14, seed=2, rot=(0,90,0))` |
| `drum(radius, height, seed)` (base at z=0) | `sr.kit.drum(12, 16, seed=1)` |
| `truss_beam(p0, p1, width, seed, bays=None)` | `sr.kit.truss_beam((-30,0,4), (30,0,4), 2.0, seed=4)` |
| `ring_truss(radius, width, seed, gaps=0|[idx...])` | `sr.kit.ring_truss(17, 1.6, seed=2, gaps=2, loc=(0,0,1))` |
| `deck_stack(radius, levels, arc_deg, seed, level_h=3.5, depth=3)` | `sr.kit.deck_stack(12.2, 3, 70, seed=7, rot=(0,0,-120))` |
| `panel_roof(size, nx, ny, seed)` (XY plane) | `sr.kit.panel_roof((56,10), 14, 3, seed=22, loc=(0,0,4.75))` |
| `solar_wing(size, seed)` | `sr.kit.solar_wing((10,4), seed=12, rot=(70,0,10))` |
| `cable_forest(bounds, count, seed)` | `sr.kit.cable_forest(((-26,-6,-20),(26,20,50)), 40, seed=8)` |
| `cargo_cube(size, seed, text=None)` | `sr.kit.cargo_cube((2.2,2.2,2.2), seed=13)` |
| `greebles(obj_or_bounds, density, seed, scale=1)` | `sr.kit.greebles(hull_obj, 0.4, seed=5)` or `sr.kit.greebles(((-29,-5,4.6),(29,5,4.8)), 0.15)` |
| `tank(radius, length, seed)` (axis X, saddles below) | `sr.kit.tank(1.2, 5, loc=(10,3,7.5))` |
| `antenna(height, seed)` | `sr.kit.antenna(5, seed=14, loc=(24,-4,14.5))` |
| `railing(path_points, height=1.1)` | `sr.kit.railing([(-5,0,0),(0,2,0),(5,0,0)])` |
| `mats()` | the palette dict: hull, hull_dirty, dark, truss, foil, solar, red, yellow, lit, glass, ink, cable |

Sizes in metres; parts are 100-5000 verts and build in < 0.3 s. Same seed -> same part.
Contact sheet of every part under `sr.look.space`: `docs/kit_sheet.jpg` (rebuild: `bash tools/bl.sh docs/kit/kit_sheet.py`
then `.venv/Scripts/python docs/kit/tile.py`). Example scenes: `docs/look/look_test.py` (modes space_kit, space_cargo, day).
Gotcha: fully metallic materials (`foil_gold`, `metal_bright`) reflect the black world in space and render
near-black except in highlights - the kit uses painted / semi-metal materials for that reason.

## Tools (see DESIGN.md section 6)
`bash tools/render.sh <shot> --frames a,b | --range a b [--step n] [--quality preview|final]` (log in `.agents/logs/`, retries after a Blender crash)
`.venv/Scripts/python tools/compare.py <shot> --frames a,b [--quality q] [--out name] | --all`
`.venv/Scripts/python tools/ref_extract.py <shot> [--f0 a --f1 b] [--step n]`
`.venv/Scripts/python tools/asset_preview.py <asset>` · `.venv/Scripts/python tools/assemble.py [--quality preview] [--keep-timeline] [--extra shot:f0:f1]`
(assemble writes `ours.mp4`/`side_by_side.mp4`, or `ours_preview.mp4`/`side_by_side_preview.mp4` for preview.)

## Gotchas found while building this (Blender 4.5.4)
- Engine id is still `BLENDER_EEVEE_NEXT`. EEVEE settings that exist: `taa_render_samples`, `use_raytracing`,
  `ray_tracing_method` ('SCREEN'/'PROBE'), `ray_tracing_options.resolution_scale` (string enum '1','2',...),
  `volumetric_tile_size` (string '1'..'16'), `volumetric_samples`, `use_volumetric_shadows`, `shadow_resolution_scale`,
  `use_fast_gi`, `use_gtao`, `motion_blur_steps`. Gone: `use_ssr`, `use_bloom`, `shadow_cube_size`.
  Bloom is compositor-only now. Material transparency: `surface_render_method` ('DITHERED'/'BLENDED'), not `blend_method`.
- Objects: `obj.visible_shadow = False` stops casting shadows (used for plumes).
- Compositor in background renders works (scene.use_nodes + render.use_compositing); the Viewer image stays empty
  in background, so to read pixel values render to OPEN_EXR and load it. Glare/ColorBalance options are now input
  sockets (`gl.inputs["Strength"]`, `cb.inputs["Color Lift"]`). `CompositorNodeImageCoordinates` gives normalized coords.
- Nishita sky: sun direction = (cos el sin rot, cos el cos rot, sin el) — checked by render; raw radiance ~1-6, so it
  is scaled by 0.3 next to a sun lamp.
- Objects made with `bpy.data.objects.new` have a stale `matrix_world` until the depsgraph updates; appended objects
  keep it stale -> use `matrix_basis` (fixed in `sr.asset.load`; assets built before 13:10 load correctly now).
- `blender` exits 0 even if the script raises unless `--python-exit-code 1` (bl.sh passes it). Blender ignores
  PYTHON* env vars. Occasional `EXCEPTION_ACCESS_VIOLATION` crashes under memory/GPU pressure: re-run (render.sh retries).
- tasklist output is localized (GBK Chinese); console is GBK — tools print ASCII only / force utf-8.
