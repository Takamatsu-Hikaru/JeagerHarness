# l6_cargo — traced lines and part tree (round 3)

Method: trace on the reference frame -> triangulate through the solved camera (`tools/camlib.py`, pure numpy,
same maths as the Blender camera: 31.04 mm, linear keys every 2 frames) -> number in
`assets/cargo_module/layout.py` -> builder. Checks: `tools/wire.py` (layout wireframe on reference frames),
`tools/ptsz.py` (sfm points coloured by local z / y on a frame), `tools/fitline.py`, `tools/pick.py`.
Traced frames: 2475 2499 2523 2535 2547 2560 2577 2590 2595 2600 2604 2609 (`LINES.json`, sheets in `lines/`).

## Part tree, front to back (camera side first)
1. Opening (2475-2488): manipulator arm (soft foreground, 7 u), worker on a rig (helmet 2475 (830,130), ~11 u),
   white box (14 u), ribbed tank (27 u) — shot-level, unprojected at 2475.
2. Cargo cube (2550-2609) and UEG car (2563-2609): objects that MOVE; screen-tracked (centre per key frame, depth
   from traced width). Static triangulation fails for both (rms 60-80 px), so they are not static.
3. Module (cargo_module): end face blanket -> superstructure -> roof grid -> near side -> far section -> drum, wings.
4. Tethers: world-vertical (the solve's +Z), seeded, kept 70 u off the camera path, mostly behind (-Y).
5. End hull + blade (2597-2609): camera-space cards keyed so their edges follow the traced lines.

## Line meanings and what consumed them
| line | kind | consumed by |
|---|---|---|
| roof.near_edge / far_edge (2535 2547 2560) | fold / silhouette | Y_NEAR 8, Y_FAR -22 (with P) |
| roof.rib_* anchors (13 obs.) | fold | RIBS list + BAY 11.3 (least squares, resid <= 2.5 u) |
| roof.hatch_start (2547 2560) | step | ROOF_SPECIAL hatch from -36.9 |
| side.ledge_bosses (2547 2560) | step | Z_LEDGE1 -11 (with P z-colour 2560) |
| module.end_left / end_top_near (2547 2560) | silhouette | X_END 52 |
| tank_big.top, mast.top (2523 2535 2547 2560) | anchor | TANK_BIG, MAST (T) |
| morevfx.label, end.port_a, end_blanket.top (2475 2499) | anchor / step | END blankets / ports (hit_plane x=54.3) |
| drum.top_c, drum.left/right (2595 2600 2604) | anchor / silhouette | DRUM (T), r 21 |
| wing_low.upper_edge (2595) | silhouette | WINGS low root/tip (W on 2590/2595/2600) |
| cube.outline, ueg.centre | silhouette / anchor | CUBE_TRACK, UEG_TRACK |
| hull.top_edge, blade.lower_edge, hull.windows (2604 2609) | silhouette / paint | HULL_EDGE, BLADE_EDGE, window strip |
| arm.axis, tank_ribbed.left (2475) | silhouette | OPEN arm points, tank |

## Light
Sun travels (-0.45, 0.65, -0.62) in module-local axes: from +X (camera-left late in the shot), from -Y and above.
Roof cushions and +X faces lit; the near (+Y) side and its gallery fall into shade (film); drum lit on its +X side.
