"""cargo_module layout: the numbers every builder reads (pure python, no bpy).

Coordinates: l6_cargo module-local frame (shots/l6_cargo/sfm/frame.json). X = long axis
(+X = superstructure end, the end the opening close-up passes), Y = width (+Y = near side seen
2499-2560), Z = up, roof deck top at z = 0. Units are sfm units (~0.8 m).
Sources: T = triangulated anchor (shots/l6_cargo/tools/camlib.triangulate), P = sfm point cloud,
W = wireframe overlay checked on the named frames (shots/l6_cargo/tools/wire.py).
"""
# --- main box girder ---------------------------------------------------------------- (P, W 2547/2560)
X_FAR = -300.0        # -X end of the roof (runs under the drum, W 2590/2595)
X_SS = 9.0            # roof grid ends / superstructure starts (first rib frame, W 2535/2547)
X_END = 52.0          # +X end face (W 2547/2560 left end)
X_SIDE_END = 50.0     # near side frame ends
Y_FAR = -22.0         # far roof edge (P)
Y_NEAR = 8.0          # near roof edge, railing line (P: roof points end at y 8-10)
Y_SIDE = 22.5         # outer near side frame (P: side points at y 20-25)
Z_BOT = -38.0         # bottom of the girder (P: lowest side points -35..-40)
Z_SLOPE = -2.5        # top of the near side frame (strip from the roof edge out to Y_SIDE)
Z_LEDGE1 = -11.0      # upper ledge with bosses (P z-colour on 2560: ledge at z -10..-12)
Z_LEDGE2 = -27.0      # lower ledge (P z-colour on 2560)
BAY = 11.3            # roof bay length, rib frame to rib frame (least squares over 13 rib anchors 2535/2547/2560)
BAY0 = 9.05           # x of the first rib frame (then every -BAY)
RIBS = [9.0, -2.3, -13.3, -23.9, -36.9]   # first rib frames: mean of the per-frame anchor solutions (2535/2547/2560); then every -BAY
CUSH_NX, CUSH_NY = 5, 8   # quilted cushions per bay (2547/2560: 5-6 along X, 6-8 across)
RAIL_STEP = 3.0       # handrail loops along the near edge (2535/2560)
BOSS_STEP = 1.6       # bosses on the upper ledge (2560)
POST_STEP = 16.0      # vertical frames on the near side (2560 plate seams ~16 apart)
# bays that are not plain cushion grids: (x_hi, x_lo, kind)
ROOF_SPECIAL = [(-36.9, -48.2, "hatch"), (-48.2, -59.5, "hatch")]   # dark raised hatch (2560 frame x 876-1028)

# canisters / gripper units on the near upper deck: (x, y, z_top)  (T 2535+2547)
CANISTERS = [(24.4, 19.5, 1.0), (19.5, 22.0, -0.6)]

# --- superstructure (+X end, x in X_SS..X_END) ----------------------------------------
TANK_BIG = dict(x=21.5, y=-13.7, r=3.2, z0=0.0, z1=5.3)      # T 2535+2547 (top), radius from ellipse width
MAST = dict(x=13.5, y=-9.8, r=1.2, z0=0.0, z1=7.9)           # T 2535+2547
SS = dict(
    blocks=[  # (x0, x1, y0, y1, z0, z1, kind)
        (40.0, 52.0, -21.0, 6.0, 0.0, 1.6, "tray"),
        (42.0, 50.0, -19.0, -9.0, 0.4, 2.4, "pad"),
        (42.0, 50.0, -7.5, 4.0, 0.4, 2.2, "pad"),
        (28.0, 40.0, -21.0, 2.0, 0.0, 2.2, "block"),
        (29.0, 39.0, -20.0, -13.0, 2.2, 4.6, "pad"),
        (29.0, 39.0, -12.5, -5.5, 2.2, 4.3, "pad"),
        (29.0, 39.0, -5.0, 1.5, 2.2, 4.0, "pad"),
        (10.0, 28.0, -22.0, -2.0, 0.0, 1.0, "tray"),
        (12.0, 19.0, -3.0, 6.0, 0.0, 1.8, "block"),
    ],
    cyls=[
        dict(TANK_BIG, m="side", bands=(1.5, 3.6)),
        dict(MAST, m="side_pale", bands=(2.5, 5.5), cap=0.9),
        dict(x=17.5, y=-3.0, r=1.0, z0=0.0, z1=3.4, m="side_pale", bands=(1.6,)),
    ],
    domes=[(17.0, -19.0, 0.4, 2.3), (26.0, -6.5, 0.6, 1.9)],
    struts=[((11.0, -21.0, 0.3), (16.0, -15.0, 4.5)), ((21.0, -21.0, 0.3), (16.0, -15.0, 4.5)),
            ((11.0, -4.0, 0.3), (16.0, -10.0, 4.5)), ((21.0, -4.0, 0.3), (16.0, -10.0, 4.5)),
            ((16.0, -15.0, 4.5), (16.0, -10.0, 4.5))],
)

# --- +X end face ------------------------------------------------------------------------ (2475-2511)
END = dict(   # blanket face: hit_plane(x=54.3) of 2475/2499 traced corners: y -9.5..6.5, top z 0
    blankets=[(-10.0, 6.5, -22.0, 0.0, 0.3), (-22.0, -10.0, -18.0, -1.0, -0.8)],
    port_x=2.3,
    ports=[(-2.9, -4.7, 0.55), (0.5, -6.1, 0.5), (-6.5, -3.0, 0.5), (-7.5, -10.0, 0.55), (3.5, -13.0, 0.5)],
    frames=[(-10.0, 0.3, 6.5, 0.3), (6.5, 0.0, 6.5, -24.0), (-10.0, 0.0, -10.0, -22.0)],
)

# --- -X end ------------------------------------------------------------------------------- (W 2583-2600)
FAR = dict(louvre_x=(-195.0, -135.0), strip_x=(-235.0, -165.0), strip_y=(-12.0, 4.0),
           boxes=[(-150.0, -118.0, 18.0, 30.0, -48.0, -38.0)])
DRUM = dict(x=-277.0, y=-21.0, r=21.0, z0=-60.0, z1=86.5, bands=(10.0, 36.0, 62.0),   # T top centre 2595/2600/2604
            struts=[((-262.0, 0.0, 40.0), (-290.0, 10.0, 70.0)), ((-262.0, -15.0, 40.0), (-285.0, -2.0, 80.0))])
# gold solar wings: centre, (length, width), rot (deg, local XY plate), cells (nx, ny)
WINGS = [   # both stand perpendicular to the module (W 2590/2595/2600: low wing runs to the lower left of frame)
    dict(name="low", p0=(-185.0, 25.0, -42.0), p1=(-125.0, 200.0, -2.0), width=30.0, cells=(64, 2),
         boom=((-185.0, 20.0, -36.0), (-185.0, 26.0, -42.0))),   # W: edge slope on 2590/2595/2600
    dict(name="drum", p0=(-225.0, -20.0, 2.0), p1=(-225.0, -120.0, 10.0), width=24.0, cells=(34, 2)),   # T tip 2590/2595 (-220,-42,-2)
]

# --- objects the camera passes -------------------------------------------------------------
UEG = dict(c=(0.0, 0.0, 0.0), size=(22.0, 22.0, 34.0))   # built at the origin; the shot keys it on its traced screen path (it moves)
CUBE = dict(c=(0.0, 0.0, 0.0), s=4.2, rot=(0.0, 0.0, 0.0))  # built at the origin; the shot keys it along its traced screen path
