# x02 cargo-gate construction lines

The reference frame is 1280 × 564, with the origin at top left. Each of the nine lines has two numbered endpoints ordered left to right. Both endpoints drive the dock asset builder. The seven sheets cover frames 54, 66, 80, 94, 106, 116 and 122.

| Part | Meaning and construction |
|---|---|
| Left and right glazed bridges | The roof silhouette and sill fold set the upper and lower chord of each bridge. The end nearest the middle of the frame is the solid nose, with vertical black gaskets and inset glazing behind it. Extend the outer bays past the picture edge. Both bridges retract across the stationary hull lettering. |
| Right safety cage | The rounded top and raised sill define the return at the left end of the raised walkway. Repeated curved hoops cross this gap in depth. |
| Left walkway | The coping is the lip under the crew, with the steel floor and its structured fascia below it. |
| Right walkway | The coping is the bright nosing above the long paneled dock wall. The safety cage, uprights and crew sit above it. |
| Cargo opening | The lintel is the lower break of the hull window band over the dark cargo pocket. Crates and workers are behind the gate, and the gate passes beneath the lintel. |

The camera uses all 35 model-0 poses. The 34 intervening poses use forward/backward optical flow from both neighboring keys and PnP against stationary landmarks, with at least 1,562 inlier observations per inserted frame. The mean inlier residual per inserted pose is 0.08–0.17 px against its transported scaffold projection. This measures temporal interpolation. The original scaffold has a separate 0.69 px mean residual against its source observations. A single similarity fixes frame 94 to the previous car-space camera and the median hull depth to 35.79 m.

Static points were triangulated by fitting depth along their frame-94 rays to the other six traced images. At the left walkway far end, the unconstrained solution of 38.05 m penetrated the car, so depth is capped at 34 m. For the retracting bridges, static triangulation gave ranges of 8–12 m on the left and 71–129 m on the right. Depth and independent travel cannot both be recovered from this short dolly. The bridge depth ranges use neighboring dock clearances; each entire bridge then translates rigidly to fit its four observed endpoints. The seven poses have maximum residuals of 2.6 px left and 2.2 px right.

Front to back, the apron and service traffic occlude the lower dock walls. Decks and glazed bridges cover the hull side at the frame edges. The upper hull, cargo opening and moving gate fill the background. Upper-left daylight picks out the white bridge cap, glazing mullions and coping. The cage interior and left wall remain in shadow. The gate, truck and crew have independent motion outside this static dock triangulation.

Rebuild measurements with the project venv and “shots/x02_cargo_gate/trace_r2.py”, then run “tools/lines_draw.py x02_cargo_gate”. The Blender camera and bridge attachment are in “camera_r2.py”.
