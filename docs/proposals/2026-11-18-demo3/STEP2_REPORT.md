# Step 2 · Kabutack Super head appearance gate

The depth gate caught both shallow features in v1 and passed both in the edited control. Feedback refused v1 and accepted the edited control with measurements tied to the candidate SHA-256. The photograph registration, silhouette and all four projected proportions failed the proposed limits. Step 2 validated the depth gate and left front-view appearance unresolved. [Run summary](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/summary.json) · [Rerun instructions](../../../methods/appearance-gate/README.md)

## Front photo and camera

Registered and hashed the 816 × 864 front crop. The pinhole solve used eight non-coplanar STEP-to-photo pairs (centered 3D rank 3) and four held-out pairs. Both Blender candidates used the saved camera, frame and world pose. Its SHA-256 was checked against the render provenance.

| Check | Actual | Limit | Status |
| --- | ---: | ---: | --- |
| Fit RMS | 5.59 px | 4.08 px | `fail` |
| Fit worst point | 12.56 px | 8.16 px | `fail` |
| Hold-out RMS | 8.42 px | 4.08 px | `fail` |
| Hold-out worst point | 12.04 px | 8.16 px | `fail` |

The largest fit residual fell at the horn/crest center. The worst held-out match was the crown/mast junction. The fit placed the four horn-tip and horn-spur marks within 4.88 px, while the render shows the horns too deep and the lower helmet too low in the frame. The fitted focal length was 196.11 px with the principal point fixed to the crop center. The crop has no independently calibrated lens or principal point. The fit is sensitive to those assumptions and to locating the crown transition on two different shapes. The residuals do not identify how much each contributes. An initial run had the left upper and lower ear studs swapped. The final run corrected the solid indices against their STEP heights and kept the numerical limits. [Registered front image](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/reference/reference.png) · [Reprojection image](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/camera/landmarks.png) · [Camera and residuals](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/camera/camera.json)

## Silhouette and proportions

The reference mask follows the visible horns through the skirt rim. Both masks exclude the marked near-side shoulder overlap. The candidate mask uses Blender render alpha at 50%. The two IoUs were **0.6374** for v1 and **0.6218** for the edit, below the **0.90** limit. The overlay shows missing area along the left helmet and extra area beneath the skirt and on the right side. The positive control pushes the guard into more of the projected outline. With the camera gate failed, these values describe the fixed trial projection. [v1 mask overlay](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/image-v1/view-01-part-01.png) · [Edited mask overlay](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/image-positive/view-01-part-01.png)

| Image-axis proportion | Photo | v1 | Δ v1 | Edited | Δ edited | Status |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Helmet width / horn span | 0.8632 | 0.8072 | −0.0560 | 0.8072 | −0.0560 | `fail` / `fail` |
| Visor height / helmet height | 0.2353 | 0.3003 | +0.0650 | 0.2769 | +0.0416 | `fail` / `fail` |
| Mast height / helmet height | 0.4338 | 0.3759 | −0.0579 | 0.3759 | −0.0579 | `fail` / `fail` |
| Neck-skirt width / helmet width | 1.0642 | 1.2079 | +0.1438 | 1.2079 | +0.1438 | `fail` / `fail` |

Both candidates used the proposed absolute ratio tolerance of **0.03**. The head silhouette used **0.90** and the camera used RMS ≤ **0.5%** and maximum ≤ **1%** of the short side. These limits were kept to expose the alignment and shape errors. The proposed **0.85** IoU for individually segmented small parts and contour-to-reference depth tolerances were outside the measured scope. [v1 proportions and landmarks](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/image-v1/geometry-review.json) · [Edited proportions and landmarks](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/image-positive/geometry-review.json)

## Depth controls and feedback

The signed direction is the released STEP's forward axis, −Y. The visor uses the forward lip of the brow at world Z = 40.80 mm as a fixed datum and five sagittal stations at X = 0, Z = 37.50–39.50 mm. The guard uses five horizontal stations at Z = 35.35 mm, X = −1.00–1.00 mm, with the face shell measured at each same station.

| Measurement | Owner target | v1 | Edited |
| --- | --- | --- | --- |
| Visor relative to brow | ≤ −1.500 mm | −1.050 to −0.983 mm · `fail` | −1.870 to −1.803 mm · `pass` |
| Mouth guard relative to face shell | +1.500 to +2.000 mm | +0.699 to +0.731 mm · `fail` | +1.739 to +1.771 mm · `pass` |

The v1 visor was too shallow against the brow datum and the v1 guard was too close to the face shell. The handoff's approximate 0.4 mm recess and 0.3–0.55 mm relief describe earlier observations without these witness locations. The table uses the released geometry and the specified datums. The positive control moved the visor back by up to 0.82 mm and the guard with its trim forward by up to 1.04 mm. Blender reloaded and exported both variants for measurement. All 31 other solid meshes had identical evaluated coordinates. All 34 retained their X/Z coordinates and triangle indices. Blender's external-candidate audit confirmed the three changed objects and the protected scene. [Released STEP](D:/Craft/projects/kabutack-demo3/releases/v1-oneshot/model/parts/shead.step) · [Section board](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/depth-sections.png) · [Depth records](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/measured-depth.json)

| Feedback action | Recorded outcome |
| --- | --- |
| Accept v1 with its own measurements | Refused. The session stayed at revision 1 with the trial pending and the baseline SHA-256 unchanged. |
| Accept the edited control with its own measurements | Advanced the session to its audited candidate. The record has `acceptance: "measurement"` and measurement status `pass`. |
| Accept v1 with a named override | Advanced only the synthetic test session. The record has `acceptance: "override"` and measurement status `fail`. |

The recorded override name was “Codex (synthetic control reviewer)” and the reason was “Demonstrate the exception path on the deliberately failing v1 control.” The measurement record preserves the candidate hash, report hash, source hashes and both failed values. The two declared metrics govern local feedback here. Overall appearance keeps its separate failed result. [v1 refusal](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/feedback-v1/refusal.json) · [Edited acceptance](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/feedback-positive/review.json) · [v1 override](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/feedback-v1/review.json)

## Images reviewed and remaining judgments

- The original front gives the outline and feature marks. The three-quarter and side photos show the brow overhang, mouth-guard transition and skirt wrap under different occlusion. Only the front was registered and scored. [Front crop](D:/Craft/projects/kabutack-demo3/references/crops/S_head_front_toy.jpg) · [Three-quarter crop](D:/Craft/projects/kabutack-demo3/references/crops/S_head_3q_toy.jpg) · [Side hatch crop](D:/Craft/projects/kabutack-demo3/references/crops/S_head_side_hatch.jpg)
- The front comparison shows the toy's narrower brow band and less pronounced cheek planes. The clay and side pair show the edit deepening the visor and projecting the guard; the edit also makes the guard more conspicuous beside the cheek trim. A vision reviewer can refine the comparison landmarks and assess the brow/visor occlusion, guard-to-cheek transitions, crest silhouette and paint boundaries. A human still decides likeness and the trade-off between the guard profile and the frontal outline. [Original/before/candidate](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/feedback-positive/trial-1/reference-before-candidate.png) · [v1 clay](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/feedback-positive/trial-1/before/clay_reference.png) · [Edited clay](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/feedback-positive/trial-1/after/clay_reference.png) · [v1 side](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/feedback-positive/trial-1/before/side_depth.png) · [Edited side](D:/Craft/runtime/verification/appearance-gate/2026-11-18/final/feedback-positive/trial-1/after/side_depth.png)
- Physical toy depth, lens calibration, calibrated auxiliary views, contact and clearance at the edited pieces, and the assembled or moving head are `not_checked`. The owner supplied the millimetre goals. The edited file is a synthetic mesh control with approximate preview materials.

## Regression suite

**303 passed** in 181.97 s, up from 290. The 13 added regression cases and the updated no-target status check yield 14 failures on a snapshot of the old code and 14 passes on the current code. [Full suite log](D:/Craft/runtime/verification/appearance-gate/2026-11-18/pytest-full-stdio-env.log) · [Old-code regressions](D:/Craft/runtime/verification/appearance-gate/2026-11-18/regressions-on-old-code.log) · [Current regressions](D:/Craft/runtime/verification/appearance-gate/2026-11-18/regressions-on-new-code.log)

The first full run and its retry hit MCP child failures under low commit-memory headroom. The installed MCP stdio client drops `OPENBLAS_NUM_THREADS` by default. The successful run allowed that variable through in the pytest process so its MCP test children inherited the requested single-thread limit. It ran all tests and emitted one pytest assertion-rewrite warning for the already imported `anyio` module.

```powershell
$env:OPENBLAS_NUM_THREADS='1'
& 'D:/Craft/runtime/venv/Scripts/python.exe' -c "import pytest; from mcp.client import stdio; stdio.DEFAULT_INHERITED_ENV_VARS.append('OPENBLAS_NUM_THREADS'); assert stdio.get_default_environment()['OPENBLAS_NUM_THREADS'] == '1'; raise SystemExit(pytest.main(['-q']))"
```
