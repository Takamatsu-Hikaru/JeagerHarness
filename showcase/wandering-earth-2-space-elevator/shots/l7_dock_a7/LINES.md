# l7_dock_a7 — traced lines, part tree, 3D readings

Tracing: `LINES.json` (written by `tools/make_lines.py`), drawn in `lines/NNNN.jpg`. Points were picked on
gridded reference frames and followed with LK through neighbouring frames (`tools/tritrack.py`), then
triangulated through the dense camera (`cam_dense.json`). Anchors in the scene are taken from the asset's
own builders (`anchors3d` in build.py), so `tools/anchors.py` checks built geometry, not the triangulation.

## Camera
`tools/densify_cam.py`: SfM keys every 2nd frame (2614-2804) + per-frame PnP on LK tracks triangulated
from the neighbouring keys. 97/99 in-between frames solved, mean reprojection 0.14-0.72 px. The source is
a 24->30 fps conversion with blended frames (camera steps 1.2,1.3,2.5,2.4,2.5 per frame), so plain linear
interpolation was off 3-6 px on every second odd frame and 45 px at 2685. 2612-2613 PnP (17-21 inliers),
2610-2611 constant-velocity extrapolation (tracks die in the blur) — unverified.

## Part tree and what each line decides (depth order front to back at 2740)
1. frame (hexagon, not octagon): `frame_s0/s1/s5.upper_chord` (fold) and corners `frame.c1/c2/c3`
   -> corners at az 176 / 241.7 / 303.6 about (19.85, 2.29), Rc 44.75, consecutive corners 60-66 deg apart
   (an octagon would be 45); top on a tilted plane z = -0.0249x + 0.07y - 5.24 (SfM up axis ~4 deg off).
   Lower ring 16 below: SfM points z -30..-18 fit the same 60-deg polygon; it is the truss crossing 2655-2670.
2. wires `wire.a..e` (silhouette): from points along the near side up to the collar, roughly radial.
3. module_r `module_r.silhouette`: top-left corner triangulated (23.0, -41.0, -12.2) -> box outboard of side 1.
4. drum `drum.silhouette_left/right`, `drum.bottom_rim` (seam), red plates, arrows -> R 24 about (17, 3),
   panel bottom z 2.2, red plates z ~6.2 at az -173/-145, arrows z 13. Shadow bands at z 18/14.8/10.8.
5. deck stack under the drum: lips r 21-23.6 about (16.5, 5) (circle fit of SfM points, partial arc),
   white box row on level 2 (`deck.box_row`, triangulated (1.9, 21.1, -10.5)), open core with hub (2740).
6. road `road.outer_edge` (fold): (−0.9, −22.1, 30.5) -> ring r 32.5 at z 30.5.
7. top `top.rim` (fold): rim r 28 at z 50.6; column edges at 2774/2790/2804 -> column r 14 about (19.5, 3.3).
8. arms `armA.module_silhouette`, `tunnelA.lower_edge`: module end (15.1, −47.5, 43.7) -> arms at z 47.6.
9. outer rings: `outer_ring.top_edge` 2790 -> r 85-90 z 36-41; left arcs at 2760/2774 -> r 82-96 z -10..-22.
10. stations: canisters traced az 28 r 92 z 67-89 and az 148 r 86 z 70-91.
Early frames: `deck_k6/k7.lip` at 2650 and the 2614 slab lines decide the deck levels near the camera;
`blade.top_edge` (2610-2614) is the out-of-focus slab edge (a card in the shot build).

## Light
Sun toward az -165, el 35 (drum lit on the camera side at 2740, deck tops in shadow, truss tops white);
the 2610-2670 side faces away from the sun (dark teal), weak side light from az ~60 for their edges.

## What moves
Only the camera (no animated parts in the film over this range).
