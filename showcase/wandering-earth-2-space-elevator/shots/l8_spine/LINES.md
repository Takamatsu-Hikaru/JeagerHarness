# Feature lines and depth order

The [eight line sheets](lines/) are marked in 1280 × 564 film coordinates. The [line data](LINES.json) groups the marks by the assembly that uses them.

At 2821 the tension field opens up between two clamp decks. Six traced fold lines identify the polished faces on rail profiles 5, 42, 50, 51, 14 and 17. They set the direction and lateral placement of those sections. The cable survey rectifies the converging axes, measures longitudinal ridges across clean scanlines, and associates them between frames. The mesh builder gives the thick guides recessed channels and models the fine round stays behind the carriage decks. Positions between observations follow the shot camera and the assigned depth layer.
# Gallery, carrier and axial traces

**2805.** The open square crown sits just below centre, between the two slanted loading arms. Its sill and bore edge set the bearing flange and recessed liner. The starboard fold sets the run of the segmented quay. A tall tank stands beyond it, with its top highlighted and its left edge in sun. The small two-rail shoe to port belongs to the cables in front of the quay.

**2841.** Rear and front deck edges define the opening, sweep and inclination of the large polygonal annulus. The front sill bounds a bank of recessed windows and frames. The aft platform breaks the otherwise thin upper edge with two vertical posts. The near chord passes in front of the cable forest, while several darker foreground rods cross both chords.

**2861.** The second transfer ring has a double-height leading edge. Its rear arc carries two boxy control rooms, the middle arc carries open gallery frames, and the separate lower lip ties in with sparse radial braces. The flared lower drum sits above the rear gallery. The cage opens and narrows toward its foot. Sunlight catches the port edge of the deck in short interrupted strips.

**2889.** The service wings on either side of the central node are shallower than its drum. The staggered top edges set their two plate levels and the raised turret. The canister just below it has a narrow interstage, two flanged rings and a ribbed barrel. Two rows of box carriers stand off from the axis on exposed trusses. The cable carriage crosses their nearer face. The large spine columns sweep in from starboard.

**Construction and motion.** The four section traces define the radial chords, sills, sloping berth, housings and stepped barrel profiles in `rings.py`. `ring_survey.py` matches patches along their epipolar lines between source frames, refines the independent image observations by forward/backward flow, and intersects their camera rays. Ten controls yielded 2–6 observations apiece. The feature RMS residuals range from 0.12 to 1.98 px in `assets/spine/ring_triangulation.json`. Far deck depths are 338.8 and 400.4 units. The second rear deck sits at 79.6, the crown at 93.5, and the opening guide at 321.5. These depths set the model scale. The changing projected separation of each ring's two rims sets its pose, and the carrier track file supplies the independent near-field parallax.

The 13 layout anchors are physical mesh vertices on the labeled parts or centre datums on the bearing and small guide. `assets/spine/check_ring_vertices.py` evaluates their animated transforms in Blender. On the revised gallery and three-tier node, median source-pixel error was 2.4 px. The largest was 15.5 px at the left corner of the near control room.
The three port-berth lines newly traced in 2805 control its inclined outer cheek, the upper split fork and the separate saddle beyond it. `port_berth` places the rigged damper and rails in separate depth layers.

# Late spine traces

**2919.** The two sleeve outlines define the front leaves of open dark guide towers. The abrupt white strip in the intervening gap is a narrow notched backplate with ties casting three shadows. Its lower point reaches below both green leaves. The hanging service cage on the left comes forward of the drum and catches light on the bottom and right return. All four traced lines form the plates or their raised seam in `sleeves` and `reflector`.

**2949.** The two carriage outlines include the chamfered outer guide shoes and black lower return. The folded lamp shield faces the sun on the right carriage. The column has a jagged boundary where the port gallery shadows a pale panel. The service lip, landing chord and knee determine the height of the three-dimensional right pier, railings and oblique stay. Each carriage moves across the face of the nearest pier and its suspension rails are visible through the upper opening.

**2984.** A bright divided fascia crosses the upper third. From front to back the parts are a silver diagonal ram entering from lower left, the bright projecting port jamb, two deep fascia cassettes, a stepped lower apron on the right, and a recessed center inspection bay. The shoulder, ribbed fascia and apron hide the upper underdeck beams while the dark columns continue underneath. All six canopy traces determine extruded profiles in `canopy`.

**Depth and motion.** In two solved views the corner of the sunlit panel triangulates to (0.67, -10.30, 8.87), with reprojection errors of 1.0 and 1.3 px. The right pier step gives a depth of 70.34 at 2949 across three views, with errors of 1.4–6.8 px. `assets/spine/slab_survey.py` reproduces the points in `slab_triangulation.json`. Reference tracks control the two rigid sleeve aprons and the moving carriage assemblies. Their projected width and position take precedence over static-scaffold depth where their image motion and occlusion order differ. The passing foreground fascia and recessed center bay have independent approach tracks at 2977–2984.

At 2889 the port flange, centre recess and outer fold of the foreground bulkhead divide its face into two coated plates and a narrower return. Tall flanges, longitudinal conduits, interruption of the distant carrier and the shadow inside the return establish its foreground depth. The head of the bank drops out to reveal the sleeve uprights by 2919.
