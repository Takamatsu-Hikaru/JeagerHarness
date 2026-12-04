# Kabutack Super head appearance gate

Run from the Craft repository after the other CAD and Blender jobs have finished. Use an empty evidence directory under the dated verification folder.

```powershell
$env:OPENBLAS_NUM_THREADS='1'
& 'D:/Craft/runtime/venv/Scripts/python.exe' methods/appearance-gate/run_gate.py --output 'D:/Craft/runtime/verification/appearance-gate/2026-11-18/repeat'
```

The method reads the published 34-solid `shead.step` and the three reference crops. `--project` changes the location of those inputs. `--blender-executable` selects Blender explicitly. CAD tessellation and Blender jobs run in sequence. The Blender preparation and trial each retry once on a process failure. Start a rerun in a fresh evidence directory to keep previous attempts available.

`annotations.json` records the manually marked front outline, the shoulder occlusion, the camera pairs and independent hold-outs, and the photo endpoints used for the four ratios. Each camera row contains a feature label, a released STEP solid index, a world coordinate near the feature, and the original image pixel. The script snaps the 3D seed to a nearby tessellated vertex and saves the actual pairs, reprojections, and residuals. The same camera file and pixel frame are used in both feedback sessions.

The negative control is a tessellation of the published STEP. The positive control edits the visor, mouth guard, and its silver trim in a Blender copy. The scripts reload both files to export evaluated world vertices. The copied candidate's SHA-256 must match the measured Blender file. The two depth checks are mandatory for these synthetic feedback sessions. The full appearance outcome also reports registration, silhouette, and proportions.

| Evidence | Location under the run directory |
| --- | --- |
| Registration and annotated reprojection | `reference/`, `camera/` |
| Source SHA-256, status, checks, and artifact index | `summary.json` |
| Section illustration and measured samples | `depth-sections.png`, `controls/*/geometry-review-3d.json` |
| Front, clay, side view, and original/before/candidate | `feedback-*/trial-*/` |
| v1 refusal before the explicit override | `feedback-v1/refusal.json` |
| Positive acceptance and v1 override records | `feedback-*/review.json` |
| Binary masks, overlays, and proportions | `image-*/` |

The photo mask covers the sculpt from horns through the skirt rim. Both masks omit the marked patch where a shoulder meets the left skirt; the neck peg and torso are outside the contour. Widths use image X and heights use image Y. Ears define helmet width. The near-side dome/mast junction and central helmet base define helmet height. The horn junction and dome/mast junction define the exposed mast height. The projected visor height uses front-face vertices and the skirt width includes its trim and wings.
