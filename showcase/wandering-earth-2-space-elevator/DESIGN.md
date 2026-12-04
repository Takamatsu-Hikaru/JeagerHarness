# shot-replica — master design (lead: Claude)

Goal: rebuild, in Blender 4.5 by Python code only, the exterior shots (and three small interior
inserts) of the reference clip `ref/source.mp4` (1280x564, 30 fps, 3322 frames, 110.7 s — the
space-elevator launch sequence). Target: push likeness as far as possible, frame by frame, against
the reference. No BGM, no subtitles, no watermark. The final title graphic of the Ark station IS in scope.

Everything below is fixed. Workers execute it; they do not redesign it. If something here is wrong or
blocks you, write the problem in your task report — do not silently deviate.

## 1. Paths (all on D:)

```
D:\Craft\projects\shot-replica\
  DESIGN.md  shots.json            <- lead-owned, read-only for workers
  ref\source.mp4                   <- reference clip
  sr\                              <- shared Blender library (import sr)
  tools\                           <- command-line tools (run with the project venv or Blender)
  assets\<asset>\                  <- build.py, SPEC.md, PARTS.md, preview\
  shots\<shot>\                    <- build.py, SPEC.md, ref\, out\, cmp\, scene.blend, REPORT.md
  build\assets\<asset>.blend       <- built asset libraries (generated)
  tasks\<task>.md                  <- task briefs written by the lead
  .agents\                         <- logs, locks, temp (never put deliverables here)
```
Blender: `C:\Program Files\Blender Foundation\Blender 4.5\blender.exe` (4.5.4 LTS). Never call it
directly — always through `tools/bl.sh` (it limits how many Blender processes run at once; the
machine is short on memory). Python for non-Blender tools: `.venv\Scripts\python.exe` (numpy, cv2, PIL, scipy).
C: drive is full: never write temp files, caches or outputs to C:. Shell is Git Bash.

## 2. Frame numbering — one rule

Blender frame number == reference frame index (0-based). Reference frame `f` is at time `f/30` s.
A shot covering reference frames 1595..1757 has `frame_start=1595, frame_end=1757`.
Rendered files and extracted reference files use the same 4-digit number: `0660.png` vs `0660.jpg`.

## 3. World and units

Meters. Z up. The elevator tether runs along +Z. The car's long axis is X, its width is Y.
Each shot is its own scene with its own local origin (no single global world): a shot only has to
look right from its own camera.

## 4. Render standard

- Engine `BLENDER_EEVEE_NEXT`, 1280x564, 30 fps, sRGB display, view transform `AgX`, look per shot.
- World is black. All light comes from lights (sun, area, point, emissive meshes) and, for daylight
  shots only, a sky built by `sr.sky`. No HDRI files.
- Motion blur ON (shutter 0.5) for final quality, OFF for preview.
- Quality presets (set only via `sr.scene.quality`): `preview` = 16 TAA samples, 50% resolution,
  no motion blur, volumetrics low; `final` = 64 samples, 100%, motion blur, volumetrics high.
- Post (glow, grade, vignette, grain) is done in the compositor by `sr.comp.setup` — never bake a
  look into materials.

## 5. Shared library `sr` (interface is fixed)

Every Blender script starts with:
```python
import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
```

```
sr.scene.reset(shot_id=None, f0=1, f1=1) -> scene   # empty file, render standard, black world
sr.scene.quality(level)                             # 'preview' | 'final'
sr.scene.save(path)                                 # save .blend (pack nothing)

sr.cam.make(name="cam", lens=35.0, sensor=36.0) -> camera object (set as scene camera)
sr.cam.set_keys(cam, keys)   # keys: list of dicts, each:
   # {"f": int, "loc": [x,y,z], "look": [x,y,z], "roll": deg (default 0), "lens": mm (optional),
   #  "focus": m (optional), "fstop": float (optional)}       -> keyframes loc/rot/lens/dof
   # or {"f":..., "loc":[...], "rot": [rx,ry,rz] degrees XYZ euler, ...} instead of "look"
   # interpolation: Bezier with auto-clamped handles unless key has "interp": "LINEAR"|"CONSTANT"
sr.cam.shake(cam, f0, f1, amp_loc=0.0, amp_rot_deg=0.0, freq=6.0, seed=0)   # noise modifier
sr.cam.load_keys(json_path) -> keys

sr.geo.box(name, size, loc=(0,0,0), rot=(0,0,0), bevel=0.0, mat=None) -> object   # size = full extents
sr.geo.cyl(name, radius, depth, loc, rot, verts=32, bevel=0.0, mat=None) -> object  # axis Z before rot
sr.geo.tube(name, p0, p1, radius, verts=12, mat=None) -> object          # cylinder between two points
sr.geo.truss(name, p0, p1, width, bays, chord_r=None, mat=None) -> object # square lattice girder
sr.geo.ring(name, radius, minor, loc, rot, segs=64, mat=None) -> object   # torus-like ring
sr.geo.label(text, height, loc, rot, mat=None, font=None, extrude=0.002) -> object  # mesh text decal
sr.geo.join(objs, name) -> object ; sr.geo.collection(name, objs=None) -> collection
sr.geo.array_linear(obj, count, offset) ; sr.geo.array_radial(obj, count, axis='Z', center=(0,0,0))

sr.mat.hull_white(name="hull_white", wear=0.35, panel=1.2)   # painted off-white hull, panel lines, grime
sr.mat.hull_grey(name="hull_grey", value=0.18, wear=0.4)     # dark grey structural paint
sr.mat.metal_dark(name="metal_dark", rough=0.45)             # dark bare metal / machinery
sr.mat.metal_bright(name="metal_bright", rough=0.3)          # brushed aluminium / truss
sr.mat.paint(name, rgb, rough=0.5, wear=0.2)                 # coloured paint (markings, hazard stripes)
sr.mat.emit(name, rgb, strength)                             # emissive
sr.mat.glass_dark(name="glass_dark")                         # dark window glass
sr.mat.foil_gold(name="foil_gold")                           # gold/orange thermal foil & solar panels
sr.mat.image(name, path, emit=0.0, alpha=False)              # image-textured surface (screens, decals)

sr.light.sun(name, rot_deg, strength, rgb=(1,1,1), angle_deg=1.0)
sr.light.area(name, loc, look, size, power, rgb=(1,1,1))
sr.light.point(name, loc, power, rgb=(1,1,1), radius=0.1)
sr.sky.daylight(sun_rot_deg, haze=0.3, strength=1.0)         # physical sky world (daylight shots only)

sr.asset.save(collection, asset_name)        # write build\assets\<asset_name>.blend
sr.asset.load(asset_name, name=None, loc=(0,0,0), rot=(0,0,0), scale=1.0) -> empty parent with the
                                             # asset's objects appended under it (real objects, editable)

sr.fx.plume(name, loc, direction, length, radius, rgb=(1.0,0.55,0.2), strength=40, seed=0) -> object
sr.fx.smoke_volume(name, loc, size, density, rgb=(0.9,0.9,0.9), noise_scale=1.0, drift=(0,0,0)) -> object
sr.fx.sparks / sr.fx.explosion  (added later by the FX owner)

sr.comp.setup(scene, glow=0.3, grade="teal_dark"|"day_haze"|"neutral", vignette=0.25, grain=0.02,
              exposure=0.0, saturation=1.0)
```

## 6. Tools

```
bash tools/bl.sh <script.py> [-- args]        # run a Blender Python script headless (queued, max 2 at once)
bash tools/bl.sh --blend <file.blend> <script.py> [-- args]
.venv/Scripts/python tools/ref_extract.py <shot>            # shots/<shot>/ref/NNNN.jpg for the shot's range
bash tools/render.sh <shot> --frames 660,700,740 [--quality preview|final]
bash tools/render.sh <shot> --range 660 747 [--step 3] [--quality ...]   # -> shots/<shot>/out/<quality>/NNNN.png
.venv/Scripts/python tools/compare.py <shot> --frames 660,700,740 [--quality preview]
        # -> shots/<shot>/cmp/cmp_<quality>.jpg : per frame, reference on top, render below, labelled
        # also prints per-frame numbers (mean abs luminance difference, edge overlap). Numbers are hints only.
.venv/Scripts/python tools/asset_preview.py <asset>   # -> assets/<asset>/preview/sheet.jpg (8 fixed views)
.venv/Scripts/python tools/assemble.py                # final video + side-by-side video
```
Only one render runs at a time (render.sh waits for a lock). Keep preview renders to <= 12 frames per call.

## 7. Shot folder contract

`shots/<shot>/build.py` builds the whole scene from nothing (calls `sr.scene.reset`, builds or loads
assets, lights, camera keys, fx, compositor) and ends with `sr.scene.save(".../shots/<shot>/scene.blend")`.
It must be re-runnable. No hand edits to .blend files. All tunable numbers at the top of the file.

## 8. Asset folder contract

`assets/<asset>/PARTS.md` — part tree written BEFORE modeling: every visible part, its shape kind
(box / cylinder / plate / truss / pipe / text / emissive...), size in metres, position, which reference
frames show it. `assets/<asset>/build.py` builds the asset centred as the SPEC says, puts everything in
one collection named `<asset>`, calls `sr.asset.save`. Every line in PARTS.md must be built by a
named function in build.py. `asset_preview.py` must be run and the sheet looked at before reporting.

## 9. How work is judged

The only thing that counts is how the render looks next to the reference frame, same frame number,
side by side. Workers must look at their own compare sheets (open the JPG) before reporting, and say
plainly what still differs. Reports are short: what was built, which compare sheets to open, what is
still wrong, what was not done. Never report "done" for something you did not render and look at.
Composition and camera first (where things are on screen), then big shapes and silhouette, then
light and colour, then detail. Do not polish detail on a shot whose composition is still off.

## 10. Rules for workers

- Work only inside the folder(s) your task names. Never edit `sr/`, `tools/`, DESIGN.md, shots.json or
  other people's folders unless your task says so. If the library lacks something, write a local
  helper in your own folder and mention it in the report.
- No downloads unless the task says so. No GUI. No questions back — decide, do, and note it.
- Never create people with faces. Human figures, where the SPEC asks for them, are suited/helmeted
  mannequins.
- Do not leave Blender or render processes running when you finish.

## 11. Acceptance gate (the lead decides "like / not like")

No shot is finished because a worker says so. The lead looks at reference-vs-render sheets and at
the moving side-by-side clip and passes or returns each shot on every line below. The target is as
complete a reproduction of the reference as we can reach, not "in the spirit of".

| # | Aspect | Passes when |
|---|---|---|
| 1 | Camera move | Same framing at every checked frame (big shapes within ~3% of frame width), same speed profile, roll, shake and lens feel; played side by side the two clips move together. |
| 2 | Shapes | Silhouettes and proportions of everything larger than ~5% of the frame match; nothing prominent missing or extra. |
| 3 | Light and shadow | Same light direction, shadow shapes and hardness, lit/shadow value ratio, speculars and bounce; ray-traced shadows and reflections on (EEVEE Next raytracing), no flat fill. |
| 4 | Fire | Flames, exhaust trails and explosions have the reference's shape, core/sheath colours, flicker timing, glow and light cast on nearby surfaces. |
| 5 | Particles, smoke, dust | Steam, smoke banks, vapour puffs, sparks, debris and floating dust are present where the reference has them, with the same density, motion and lighting. |
| 6 | Surface | Panel breakup, markings, wear and material response read the same at the shot's distance. |
| 7 | Lens and filter | Depth of field, motion blur, bloom, flares, grain, vignette and the colour grade match (histogram and hue of lit, mid and shadow regions checked against the reference frame). |
| 8 | Continuity | Shot starts and ends line up with its neighbours (long-take stitches invisible at speed). |

Rounds: block-out -> lead fix list -> rebuild -> lead fix list ... until all eight lines pass or the lead
records why a line cannot go further. Fix lists live in `shots/<shot>/FIX_<n>.md`.

## 12. Backlog (everything not yet done — work through it in this order)

| Item | Owner | Needs | State |
|---|---|---|---|
| tools: ref_extract, compare, asset_preview, assemble, sr/README | Opus | — | in progress |
| `sr.look` (space / day look presets), `sr.kit` (kitbash parts) | Opus | tools | in progress |
| asset `car` (SEV-02, hero) | Opus | design sheets, hull SfM | in progress |
| SfM camera + point scaffolds for all 18 exterior shots (`shots/<shot>/sfm/`) | GPT | — | in progress |
| `sr.fx` production versions: flame, vacuum trail, smoke bank, steam, explosion, sparks, stars, clouds, dust motes | GPT | r01 recipes | queued (task g01) |
| asset `ark_disc` + shot l10_ark_reveal incl. Earth and title graphic | GPT | fx, look | queued (task g02) |
| block-outs: x04_clamp, x08_sky | DeepSeek | — | in progress |
| block-outs: x01_gantry, l5_eva, l8_spine | DeepSeek | — | queued |
| shots needing `car`: x02_cargo_gate, x03_platform, x06_liftoff, x07_topdown, l2_ring_sep, l3_ring2, l4_car01 | DeepSeek | car | queued |
| shot l9_sweep | DeepSeek | ark_disc | queued |
| shot l1_pullout (hero close-up, uses hull SfM camera) | Opus | car | queued |
| round 2 of every shot: scaffold camera + kit + look + fx + lead fix list | DeepSeek (Opus for the hardest) | kit, look, sfm, fx | queued |
| lead review rounds against §11 for all 21 shots | lead | renders | continuous |
| stitch alignment across long-take segments l1..l10 | lead + worker | all l-shots | queued |
| full final renders (one at a time), `assemble.py`: ours-only and side-by-side videos | lead | passed shots | queued |

## 13. Two rules from the project owner (2026-12-03) — for the final polish stage

Work in progress continues along its current briefs; nobody changes course mid-task because of this
section. These rules steer the polish rounds that follow once a shot or asset has a complete first
version, and the lead's final acceptance.

**A. The picture comes first.** The target is the 2D image through the shot camera. Only what the
camera sees has to be right; nothing needs to be correct from any other viewpoint. Build for the camera:
per-shot variants of an asset, forced perspective, parts placed at whatever depth makes their projection
match, flat cards for far or blurred elements, detail only on faces the camera sees — all fine. Do not
spend effort on unseen sides or on consistency between shots beyond what a viewer can notice.

**B. Shape likeness is decided by the lead, Opus and GPT — with the line-tracing method (刻线法).**
In the polish stage the shape of hero objects is corrected by them, not by DeepSeek workers. The method (from the
JaegerHarness practice — read `D:\Craft\repo\docs\VISUAL_RECONSTRUCTION_WORKFLOW.md`,
`D:\Craft\repo\docs\MODELING_WORKFLOW_LIBRARY.md`, and the worked example
`D:\Craft\projects\toq-oh-wt-N1A\SPEC_NOSE3.md` steps 2-5):
1. On the reference frames, trace the feature lines of every object that matters: silhouette, part
   seams, fold lines where two faces meet, steps (height changes), edges of markings and paint.
2. Give every line a meaning (seam / fold / step / silhouette / paint edge) and a part it belongs to —
   the part tree. A colour boundary is paint until shown to be geometry.
3. Read proportions and relative relations off the lines: ratios between parts, what aligns with
   what, what is in front of what, angles. Structure and proportion first, detail after.
4. Every traced line must be consumed by a builder (it decides where a part ends, where a face folds,
   where a step sits). Lines are for analysis and construction — never a target to fit point by point.
5. Check against the original frame every round: original | before | candidate, say where it is
   unlike, then measure. Two rounds without visible improvement = stop and change the construction.

## 14. Line sheets — used in the polish stage, the hand-off from shape owners to builders

`shots/<shot>/LINES.json` (pixel coordinates in the 1280x564 reference frame, origin top-left):
```json
{"shot": "l7_dock_a7",
 "frames": {"2740": {
    "anchors": {"drum.top_left": [402, 18], "truss_bottom.left_end": [131, 404]},
    "lines":   {"drum.silhouette_left": {"kind": "silhouette", "pts": [[402,18],[396,120],[410,300]]},
                "truss_bottom.upper_chord": {"kind": "fold", "pts": [[131,404],[960,410]]}}}},
 "parts": {"drum": {"shape": "ribbed cylinder", "notes": "24 ribs visible across the lit half; band at 0.42 of height"}},
 "ratios": ["drum width : frame width = 0.52 at 2740", "truss depth : drum width = 0.07"]}
```
plus `shots/<shot>/LINES.md` (the part tree, each line's meaning, depth order front to back, light
direction, what moves) and `shots/<shot>/lines/NNNN.jpg` (the reference frame with the traced lines and
anchor names drawn on it, so anyone can see the tracing is right). Anchors are named feature points
that also exist in the scene as empties named `anchor:<name>`; `tools/anchors.py <shot>` projects them
through the shot camera and reports the pixel error against LINES.json per frame, and draws both on an
overlay. A shot's layout passes when every anchor is within 2% of frame width (25 px) at every traced frame.
`sr.proj` (screen-space placement helpers) is how builders put things where the lines say:
`sr.proj.unproject(cam, frame, px, depth)`, `sr.proj.project(cam, frame, point)`,
`sr.proj.place_at(obj, cam, frame, px, depth, height_px=None)`, `sr.proj.quad_at(name, cam, frame, corners_px, depths, mat=None)`.

## 15. Rendering is a batch job (owner's rule, 2026-12-03)

Nobody — lead or worker — inspects rendered frames one by one. Judge likeness on compare sheets
(`tools/compare.py`, sampled frames, many per image) and, for motion, on the assembled side-by-side video.
Workers render only what their brief asks (sampled preview frames and a few final frames for one sheet);
full-range final renders are run by the lead as a batch, possibly on a GPU server, and are never reviewed
frame by frame.

## 16. Continuity rules (2026-12-04, binding; override §13 where they conflict)
See `tasks/_FIX_COMMON.md` for the reasoning. Solid objects live in world space (only lens effects may be parented to the
camera); no CONSTANT camera keys or single-frame camera jumps; one object, one motion; no hide_render popping inside a shot;
no stand-ins or film cut-outs for things we have assets for; dark things are darkened with light. Every shot must pass
`tools/continuity_check.py <shot>` (4 checks) in addition to §11.
