# Shot FX in EEVEE 4.5

The effects use ordinary Blender objects, shader drivers and keyframes. They scrub by absolute scene frame and travel with their returned object. Dimensions are metres, RGB is scene-linear and each seed is repeatable. The numbered film/render pairs and nine editable scenes are in [fx_tests/final](../docs/research/fx_tests/final/). [Comparison sheet](../docs/research/fx_tests/final/overview.jpg)

| Effect | One-line example | Starting range for these shots | Warm s/frame |
|---|---|---|---:|
| Launch flame | `sr.fx.plume("Flame", (0,0,2), (0,0,-1), 8.6, .83, (1,.27,.082), 19, 2)` | Nozzle radius 0.3–0.9 m, length 6–9 m, strength 18–30. The test uses a warm sheath, luminous bore and moving white streaks. | 3.88 launch / 2.30 orbital |
| Vacuum trail | `sr.fx.plume("Wake", (0,0,2), (.10,0,-1), 35, .46, (1,.43,.13), 24, 3, kind="trail")` | Radius 0.35–0.5 m, length 30–40 m, strength 18–28. Strength controls the hot near-nozzle component. | 0.53 |
| Launch bank | `sr.fx.smoke_volume("Bank", (10,2,4), (16,14,13), .34, noise_scale=1.22, drift=(1.6,0,.62), ms=.31)` | Density 0.19–0.40 for 9–24 m lobes, 0.4–0.65 for a 2–4 m engine wash. Noise scale 0.95–1.4. | 3.87 |
| Vent steam | `sr.fx.smoke_volume("Vent", (7,1,2), (9.8,5.2,6.6), .77, drift=(3.75,0,.48), ms=.62, kind="steam", seed=9)` | Density 0.45–0.80, length 7–10 m, axial drift 3–5 m/s. Rotate the returned object to aim the local +X jet. | 1.21 |
| Explosion | `sr.fx.explosion("Burst", (0,0,.22), 1894, 32, 2.75, 8)` | Size 2–3.5 m is the main pocket radius. Duration 24–36 frames includes ignition, flash, sparks and dissipating soot. | 0.49 |
| Sparks | `sr.fx.sparks("Ejecta", (0,0,0), 1897, 34, 4.5, 72, count=42, spread=.27)` | Size 3–6 m is maximum travel. Use 24–56 streaks over 20–36 frames. Optional `direction` aims the fan and `spread` 0.2–0.45 sets the directional scatter. | 0.26 |
| World stars | `sr.fx.stars(scene, .85, 23)` | Density 0.5–1.2 at 35 mm. Density 1 is the nominal count and 0 clears the sky. Place this call after the shot's compositor or look setup. | 0.31 |
| Daylight cumulus | `sr.fx.clouds("Cumulus", (-10.4,9,13.6), (15,7,6.3), .31, seed=21, ms=.48)` | Full cluster extents 14–22 m across and 5–11 m high in the sky fixture. Density 0.20–0.35, noise scale 0.9–1.3. | 1.30 |

**Placement and lighting.** Give the scene its active camera before making a plume. Its origin is the nozzle and local +Z follows the specified exhaust direction. The strip turns about this axis to face that camera. A flame also has a luminous throat visible along the axis. Use `sr.comp.setup(scene, glow=.3)` or a shot look for lens glow. A single strip loses projected length when viewed end-on. [Full wake profile](../docs/research/fx_tests/final/trail_profile.png)

Smoke and steam take full XYZ extents about their centre, with unit object scale. Drift transports the density pattern in local metres per second. Position wider volumes farther down the flow to set its path. Side light picks out ridges and a lower foreground bank obscures their bases. Create the sun and sky before using the automatic multiple-scattering fill. Pass `ms=0` for direct scattering alone or use approximately 0.25–0.65 to lift shadowed folds in the daylight fixtures. The clouds helper returns a parent with four overlapping volumes. The fireball and sparks each return a movable parent. [Ignition, ejecta and dispersal](../docs/research/fx_tests/final/event_sequence.jpg)

**Moving-camera stars.** The field uses the native World shader. EEVEE's Environment pass supplies the sharp sky, and the transparent Combined pass supplies foreground motion blur. The helper merges them upstream of the shot grade. Reapply `stars` after rebuilding the compositor. In the 35 mm pan at frame 3200, 18 resolved points in the clear-sky crop had a maximum footprint of 4 × 4 pixels at both shutter 0.5 and shutter off (luminance threshold 10/255). [Same-star enlargement](../docs/research/fx_tests/final/star_shutter.png)

**Timing.** Blender 4.5.4, EEVEE Next, RTX 5060 Laptop GPU (8,151 MiB), project final preset at 1280 × 564 and 64 samples. Each value is the mean of the two consecutive frames after the comparison frame, including PNG writes, for the complete fixture. The smoke timing includes 37 smoke volumes and two flames. The trail fixture has four wakes, the steam fixture four jets, and the cloud fixture two clusters. The two flame timings cover a pair of daylight nozzles in lit steam and four nozzles against space. [Per-frame measurements](../docs/research/fx_tests/final/times.jsonl)

From the project root, rebuild and render all fixtures through the project queue, or append stage names such as `smoke trail` to the first command. Each final scene opens at its comparison frame. The earlier comparison sheets record the two visual passes that preceded the final corrections. [First pass](../docs/research/fx_tests/first/overview.jpg) · [Second pass](../docs/research/fx_tests/second/overview.jpg)

```sh
.venv/Scripts/python -B docs/research/fx_tests/run.py final
.venv/Scripts/python -B docs/research/fx_tests/verify.py
```

---

# v2 additions (FX owner, 2026-12-03)

Everything above is unchanged: all v1 functions, kinds and defaults render pixel-identically to
the v1 module (checked: `docs/research/fx2/compat.py`, max pixel difference 0). The new functions
and kinds below were tuned against the film on matched frames; test scenes, scripts and sheets are
in `docs/research/fx2/` (sheets: `docs/research/fx2/sheets/FINAL_*.jpg`, reference on top).
Costs are final-preset seconds per frame on the 8 GB laptop GPU (busy machine, ±1 s noise).

| Effect | One-line example | Ranges that look right | Cost |
|---|---|---|---|
| 3D booster flame (round 2) | `sr.fx.jet("J", nozzle, (0,0,-1), 10, 1.4, spread=.2, tail=7, seed=3)` | radius = nozzle radius; length = the SHORT orange flame only (l1: 10 m, about a third of the pod); the grey exhaust column comes from `tail` (in flame lengths; 5-8 reaches the frame bottom in l1), `tail_spread` 1-1.5 (widening), `tail_density` .3-.5; strength 1.4-2 (default 1.7 = saturated orange body; above ~2.5 it goes pale yellow); `hot` .12-.25 = length of the white-yellow core at the nozzle; `bay` 0-2 = orange light just inside the nozzle bay; spread .15-.3 vacuum, .5-.8 ground ignition; `keys=[(f,throttle),...]` ignition/shutdown | l1, 8 jets+tails+bay lights + 8 curtains: ~+2 s (busy machine: 3.4-4.9 → 5.7-7.2 s) |
| same, from plume | `sr.fx.plume(..., kind="jet")` | plume's strength/12 is passed on (plume 20 → jet 1.7) | as jet |
| Billowing bank (round 2) | `sr.fx.smoke_volume("B", loc, size, .35, rgb, 1.0, drift, ms=.5, kind="billow", churn=1, grow=.15, grow_frame=680)` | same density/ms/drift as `bank`/`smoke`; a few big soft masses per volume (`lobe` default cbrt(x*y*z)*.75/noise_scale), smaller scales only as low-contrast texture on lit tops, soft dark folds between masses, smoother flatter underside; churn .7-1.5; `grow` (works on every kind, default 0) = swelling per second from `grow_frame`, applied through `delta_scale` so keyed scale still works | ~+15% vs bank/smoke (x06 44 vols: 5.0-5.6 → 5.6-7.1 s) |
| Directional steam jet | `v = sr.fx.smoke_volume("V", mid, (L,.5*L,.42*L), 1.6, drift=(4.5,0,0), ms=.6, kind="jet")` then `v.rotation_euler = axis.to_track_quat('X','Z').to_euler()` | flows along local +X from the -X face; thin grey core at the inlet widening to dense billows; density 1.2-1.8; speed = \|drift\| 3-6 m/s; ms .4-.8 | one jet ~0.3 s |
| Airflow streaks | `sr.fx.streaks("W", sr.fx.edge_points(p0, p1, 6), (0,0,-1), 20, 2, kind="wisp", speed=60, parent=car)` | kinds `wisp` (thin grey vapour off edges), `vapour` (dense white condensation), `curtain` (wide dark-grey veil around pods; width 6-8 m, length 60-80 m), `trail` (long grey-white vacuum trail); speed = relative airflow m/s (40-80 for a 50 m car); one camera-facing ribbon per origin; `density`, `rgb`, `spread`, `taper`, `ambient` override the kind | ~10 ribbons: <0.3 s |
| Placement helper | `o, d, L = sr.fx.screen_path(cam, 870, (787,380), (420,600))` | ray-casts two reference-frame pixels and returns origin/direction/length just in front of the geometry there (picture first) | - |
| Fireball | `sr.fx.fireball("FB", loc, 1890, 44, 3.4, 8, heat=1, soot=1)` | size 2-4 m (main pocket radius); duration 36-50 frames; heat .7-1 (lower = deeper orange); 5-7 pockets, sparks and a keyed flash light included | ~0.7 s |
| Fly-through flash | `sr.fx.flash("FL", loc, 1972, 16, 9, strength=2.5)` | emission-only glow sphere (radius size m) with broken fire texture + keyed light; size 6-12, duration 14-20, strength 1.5-3; put a `fireball` at the same spot for structure | ~1.3 s |

**How they behave.** `jet` is an open tube along local +Z whose emission follows the view path length
through the column (works from any side, also from below into the nozzle), additive, with streaks
that pour down the axis at `speed`, a flickering ragged tip, a white-pink nozzle lip and throat disc,
and two flickering lights (near one shadowed) that light metal and smoke; no camera needed.
Round 2: the flame is short and saturated orange with a small white-yellow core at the nozzle and
turns straight into the translucent grey `tail` column, which widens downstream.
`billow` builds a few big masses (3D Voronoi bent by noise) with boiling 4D fBm only as surface
texture; each mass is lit from its sun side (mass normal blended with the envelope normal), the folds
between masses and the underside are darker (fake multiple scattering on top of real volume light),
and the lower part of each volume is a smoother layer. Crown expansion: `grow`. `streaks` ribbons
are lit translucent surfaces (diffuse + translucent + small ambient), so flame lights tint them.

**Verdict per family (DESIGN §11 lines 4-5), after the lead's round-2 review.** Fire: l1 pod flames
are now short and saturated orange, with a small white-yellow nozzle core that turns straight into a
widening grey column (`docs/research/fx2/sheets/FINAL_R2_fire_l1.jpg`). x05 was not re-tested with
the round-2 defaults (use strength ~2.5-3 there). Fireball: darker and more broken than round 1 but
still salmon instead of orange, and dimmer than the film (`FINAL_R2_fireball.jpg`): does not pass.
Flash: unchanged (reads as glowing haze). Smoke: the x06 bank is now a few big soft masses with
fine, low-contrast texture on the lit tops and soft dark folds, between `base` and round-1 `bil8`
(`FINAL_R2_smoke_x06.jpg`, crown growth `FINAL_R2_smoke_x06_growth.jpg`). Steam jet and airflow are
unchanged; the steam jet renders pixel-identical to round 1.

## Integration notes per shot (shot owners do this; nothing in `shots/` was edited)

- **l1_pullout** — replace `flame_*`, `l1_scattered_light_*`, `column_*` (and mute their lights) with
  `sr.fx.jet(name, nozzle, (0,0,-1), 10, 1.4, seed=seed, spread=.2, tail=7, flicker=.12)` (default
  colour/strength/hot/bay) at
  the 8 nozzles (front `(±34.6/39.3, 11.4, -5.7)`, rear `(±33.8/38.5, -30, -14.85)`). Curtains: per pod
  `streaks(kind="curtain")` from 2 points on the outer top edge `(±43.6, y0..y1, 20)`, direction
  `(±.22,0,-1)`, length 70, width 7, speed 48; plus one inner `(±22.2, y, 8)`, `(∓.1,0,-1)`, 60, 6,
  density .35. Wisps over the roof: `edge_points((-22,14,15),(22,14,15),5,.8)`, `(-1,0,-.3)`, 20, 2,
  kind wisp, speed 60. Exact code: `docs/research/fx2/fire_l1.py` + `air_l1.py`. Bay glow: the `bay`
  light sits 1.1 radii inside the nozzle, but in the current car asset the nozzles hang below the pod
  floor, so the pod's own geometry shadows most of it; the orange bay glow needs a real recess in the
  asset (or `bay=0` plus a shot light under the pod). Cost about +2 s/frame on a busy machine.
- **x05_ignition** — optional: `jet` on the two strips (origin/axis = strip's, length 2.2 × strip length,
  radius .55, spread .7, strength ~2.5-3 (round-2 scale; not re-tested), `keys=[(587,.35),(first-6,.45),(first,1),(659,1)]` with first = 606/610).
  Gives the bright pink-white mouth and 3D columns; it does not merge into the film's wall of fire at 645 —
  add a third wide jet between them (radius ~1.2, spread 1) like the shot's `flame_merge`. Code: `fire_x05.py`.
- **x06_liftoff** — in `bank.py` `make()`: `kind="billow"` for every volume with density ≥ .09 (crowns,
  blanket, deep masses), keep `smoke` for the gantry hazes; same density/ms/drift, leave `lobe` at its
  default; `accelerate_flow` keeps working (drivers use `frame`). Crowns (`bank.left/right`, `Port*`,
  `Starboard*`): add `grow=.15, grow_frame=680`. The film's crowns swell ~10 % in 12 frames, while the
  current scale keys (0.96 → 1.10 over 86 frames) are ~4x too slow; tune grow between .1 and .25 on
  the side-by-side. Exhaust columns into the smoke:
  `jet(..., tail=3-4, spread=.4)` at the four nozzles — not tested in x06. Code: `smoke_x06.py`.
- **x07_topdown** — vapour off the pod: 3 `streaks(kind="vapour")` (width ~.35 shot units, speed ~6 u/s)
  plus `kind="wisp"` (density .45), origin/direction from `screen_path(cam, 870, (787,380), (420,600))`,
  and `parent=` the car root so they travel with it (only 870 was checked). Code: `air_x07.py`.
- **l2_ring_sep** — vacuum trails 1770-1830: `jet(..., tail=7)` per nozzle (grey-white columns, one call),
  or `streaks(kind="trail")` for a wider softer column; separation fireball 1890-1925: `fireball(..., 1890,
  44, size)` instead of `explosion` (lasts to 1930 instead of dying at 1916); 1972-1988 flash: `flash(...,
  1972, 16, ~ring radius x .3, strength 1.5-2.5)` plus a `fireball` at the same point. Code: `trail_fix.py`, `burst_fix.py`.
- **l3_ring2** — continue the same `flash` through the 1979/1980 stitch (it fades by 1988); beacon/end
  trails: `jet(tail=5-8)`.
- **x01_gantry** — steam bank: `kind="billow"` for the dense puffs (density ≥ .9; their `ms` .05 must
  rise to ~.3 because billow lights the puffs itself) plus one `kind="jet"` blast from the machine nozzle
  toward the worker (box `(L,.5L,.42L)`, density 1.6, drift `(4.5,0,0)`, ms .6). Code: `steam_x01.py`, `steam_fix.py`.
- **x03_platform / x04_clamp** — side steam banks `kind="billow"` (density .3-.55); vents and the clamp
  blast `kind="jet"` (drift 4-6 m/s). Not tested in these shots.

Still different from the film (after round 2):
- l1 flame: the body is now orange, but along its brightest line the film stays pale peach-yellow for
  longer. Profile at 1733: film ~(248,222,185) over ~150 px; ours a small white core, then
  ~(210,144,85) over ~120 px.
- l1 grey column: ours is brighter and greener than the film's (~95,93,85).
- Fireball: salmon-coloured and dim.
- Flash: reads as glowing haze, not fire.
- Billow masses: can still show faint flat facets on their shadow side.
- Streaks: they are camera-facing ribbons, so they flatten when the flow points straight at the camera.

