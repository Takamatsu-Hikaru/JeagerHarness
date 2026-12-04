# Liftoff feature lines

The camera and the car have separate 87-frame solves. Tower dimensions are in model-0 units. Car measurements are taken in the moving model-1 basis.

## Moving guide links
Four traced folds run from the pod clevises to the rail shoes. Each endpoint is triangulated through the moving camera solve. Barrels, piston rods, collars and crosspins follow those axes. The guide ropes descend through the moving sleeves along the pad vertical.

# Tower features in camera order

The lift exits between two different towers. At 660 the open west cradle and bright, inclined ram stop sit to the left of the wedge service door, and the pointed corner of the east door overlaps the smoke outlet. Each door has a thin dark under-sill and closely spaced face seams. Four early trace frames share these door and cradle corners; the camera holds while smoke obscures different members.

The rise at 732 exposes the sky above the two arms. At 740 and 746 the left column shows blue-grey open bays and a pale inboard rail. The east column is nearer and broader, with warm projecting sliding plates, a bright rectangular channel and dark machinery behind. Fine guy wires cross the open sky to the left. A third partial mast and its narrow overhead crossbridge enter at the upper left.

The primary silhouette lines bound tiered bay meshes. Fold lines place the guide rails, the west ram and the crossbridge. Closed step or seam outlines place the deep sliding plates and channels. Jaw outlines set the face, return, sill and seam extent. Each sky line places a physical tubular cable. The corner observations in tower_lines.json are independent manual measurements. Corresponding rays from the solved key cameras are triangulated in trace.py. Lines between views without a visible, repeated corner are transferred using the neighbouring SfM landmark depth and clipped at the picture boundary. Sunlight catches the east-facing pale rails, while recessed machinery on the west side remains shaded.

## SEV-02 and exhaust

The moving structure has four corner pods. C and D form the large foreground pair. The two smaller pods beyond the belly sit lower in the picture. Each pod contains two bells. The step lines join the paired outlet centres across the front and rear of the car. The upper line joins the two forward guide crowns. These three baselines establish width, depth stagger and roof height in the moving camera solve. The starboard gate occludes the rear right outlet before frame 720. The early traces omit that anchor.

The two near-outlet flame traces follow the luminous portion from the bell lip to its orange-white tip. Their lengths set the animated flame-sheet lengths after projection through the car camera. Each engine retains its own bore and flicker. Below the hot segment a streaked core and turbulent volume widen into the pad bank. The lit starboard column develops an extended mixing region between frames 660 and 723. The camera looks up its axis after the tilt.

At frame 660 the near outlet baseline runs 184 pixels across and rises 36 pixels to the right. At 746 it spans 139 pixels and rises 61 pixels. The far left outlet remains visible below the belly. The two sleeve crowns and four outlet centres observed over seven views give 39 constraints. The camera-to-car solve is transferred directly to the independently moving tower camera at each of the 87 frames. The shared hull has a shot-specific width and depth adjustment, a shallow octagonal belly fairing and warm diffuse firelight under the pods. The forward/right throat catches the strongest light. Light scattered in the humid air lowers the contrast across the underbody.

The six car anchors measured in the integrated Blender scene have worst errors of 3.0 and 4.9 pixels for the near outlets, 8.1 and 14.6 for the far outlets, and 7.7 and 3.5 for the two guide crowns. Source silhouettes are softer than the shared car, and its forward pod boxes remain conspicuous in the late view.

## Launch bank

The left bank silhouette controls the crown of four overlapping cool billows. A separate warm cluster rises from the starboard side. The foreground fold sets six spreading low lobes. The builder interpolates each traced curve at the lobe centre, unprojects the point to its depth layer, and keys the group's motion. Diffuse smoke edges move and change topology. Their silhouette is judged against the render. The rigid anchor residuals describe only the hardware.

Near to far: low drifting blanket, right bank and deck jaw, left bank, car and streamers, port jaw, rear pockets, distant shaded cumulus. The tilted camera opens clear sky behind the machinery.
