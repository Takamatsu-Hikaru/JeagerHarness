# l2_ring_sep feature lines

The front pod numerals, emblem and edge of the recessed bay tie the opening to the same marked car in l1. The outer line ends at the pod's chamfer, and the dark bay is recessed behind its numbered face. The twin flames originate below the front lip.

At 1848 and 1856 the broad crossing structure is a cage around the tether. The angular outline at either side is the edge of a raised docking hood. The upper/right hood is a folded polygon with a substantial dark back wall. The two arched chords carry parallel longitudinal rails separated by recessed webs. Their projection occludes the distant circular ring.

At 1888–1908 the thin outer rail and the deeper segmented inner rail surround a central void. Bright transverse gussets bridge these two boundaries; the fire is visible through the opening near the top. The warm tips at left carry broad long wakes directed away from the cable convergence point.

At 1940 and 1958 a second, oblique station is visible beyond the fly-through. Its cross-brace ends against the outer perimeter, below the bright central hub. The large dark cable bundles in the foreground catch light in broad, low-contrast streaks.

`solve_layout.py` tracks the named cage and ring lines through adjacent references, intersects their camera rays and saves the recovered locations in `layout_r2.json`. Sparse PLY depth neighbours supply the scale where a silhouette has insufficient tracking parallax. The outer chords set the station transforms. The inner lines set the secondary sill and header, while the gusset and cross-bridge lines locate near-surface fittings. The two SfM models have independent origins.

At the crossing, the two heavy clamp legs remain in front of the station and behind its steam. The root and tip of each leg determine its angle and apparent length in `crossing_yoke.py`. The returning outer chord is still visible above the left leg at 1928. Three sampled heights set its curvature as it leaves the image. [Crossing comparison](cmp/crossing_yoke_r2.jpg)

The fine cables converge at x ≈ 640 throughout the shot. The convergence descends from far above the frame to y ≈ 158 at 1938. `sfm/cable_measure.py` estimates the intersection of long straight lines and `sfm/cable_tracks.py` associates their directions across both sides of the 1979–1980 cut. Broad carrier edges determine the width and turn of separate dark flanges. [Measured angular profiles](cmp/carrier_width_r2.jpg)
