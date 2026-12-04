"""Writes shots/l7_dock_a7/LINES.json from the traced pixel positions below (read by eye on gridded
reference frames, anchors followed through neighbouring frames with LK where marked 'trk').
3D positions of every anchor come from the asset builders (assets/dock_a7/build.py, ANCHORS3D in the
shot build); their triangulated positions (tools/tritrack.py) are listed in LINES.md.
run: .venv/Scripts/python shots/l7_dock_a7/tools/make_lines.py"""
import json
from pathlib import Path

SHOT = Path(__file__).resolve().parents[1]
F = {}


def a(f, name, xy):
    F.setdefault(str(f), {"anchors": {}, "lines": {}})["anchors"][name] = list(xy)


def ln(f, name, kind, pts):
    F.setdefault(str(f), {"anchors": {}, "lines": {}})["lines"][name] = {"kind": kind, "pts": [list(p) for p in pts]}


# ---- anchors (trk = LK track from the frame where it was picked)
for f, xy in ((2740, (165, 495)), (2750, (183, 451)), (2760, (244, 463))):
    a(f, "frame.c1", xy)
for f, xy in ((2728, (1205, 265)), (2740, (975, 478))):
    a(f, "frame.c2", xy)
for f, xy in ((2742, (1142, 68)), (2750, (1105, 245))):
    a(f, "frame.c3", xy)
for f, xy in ((2728, (82, 451)), (2740, (90, 360)), (2752, (178, 338)), (2760, (256, 374))):
    a(f, "frame.s5_mid", xy)
for f, xy in ((2728, (791, 423)), (2740, (560, 492)), (2752, (463, 518))):
    a(f, "frame.s0_mid", xy)
for f, xy in ((2728, (1144, 24)), (2740, (1060, 250)), (2752, (936, 431)), (2760, (848, 547))):
    a(f, "frame.s1_mid", xy)
a(2700, "frame.s5_a", (200, 375))
a(2710, "frame.s0_c1end", (900, 470))
a(2740, "drum.red10", (378, 200))
a(2740, "drum.red60", (570, 213))
a(2740, "drum.arrowL", (458, 128))
a(2740, "drum.rim_front", (560, 250))
a(2760, "road.front", (560, 250))
a(2760, "armA.module_end", (960, 200))
a(2774, "top.rim_front", (600, 285))
a(2790, "outer.ring_L", (340, 295))
a(2790, "canister.L", (160, 200))
a(2804, "canister.R_top", (1125, 370))
a(2690, "deck.box_row", (480, 120))
a(2700, "deck.box_row", (330, 210))
a(2650, "deck.lip_k7", (830, 455))

# ---- lines (meaning: silhouette / fold / seam / step / paint)
ln(2614, "deck_k7.lip_underside", "fold", [(140, 60), (420, 150), (760, 250), (1100, 350), (1280, 410)])
ln(2614, "deck_k7.bracket", "silhouette", [(140, 60), (150, 190), (230, 290), (330, 360)])
ln(2614, "blade.top_edge", "silhouette", [(330, 0), (800, 40), (1280, 160)])
ln(2650, "deck_k6.lip", "fold", [(60, 215), (300, 280), (600, 340), (900, 345), (1150, 330)])
ln(2650, "deck_k7.lip", "fold", [(80, 300), (300, 370), (600, 440), (900, 445), (1180, 420)])
ln(2650, "foreground.blur_edge", "silhouette", [(0, 200), (400, 230), (800, 270), (1280, 300)])
ln(2690, "frame_s5.upper_chord", "fold", [(580, 185), (900, 140), (1280, 85)])
ln(2690, "frame_s5.lower_chord", "fold", [(640, 300), (950, 245), (1280, 190)])
ln(2690, "wall.top_edge", "step", [(340, 330), (700, 315), (1000, 300)])
ln(2690, "deck_k2.box_row", "paint", [(320, 130), (480, 120), (640, 105)])
ln(2700, "frame_s5.upper_chord", "fold", [(0, 400), (640, 365), (1150, 295)])
ln(2700, "frame_s5.lower_chord", "fold", [(0, 480), (700, 450), (1230, 390)])
ln(2740, "drum.silhouette_left", "silhouette", [(190, 0), (205, 100), (255, 190), (330, 245)])
ln(2740, "drum.bottom_rim", "seam", [(330, 245), (450, 262), (560, 265), (700, 250), (830, 195)])
ln(2740, "drum.silhouette_right", "silhouette", [(865, 0), (870, 100), (850, 170)])
ln(2740, "frame_s0.upper_chord", "fold", [(165, 488), (560, 488), (975, 472)])
ln(2740, "frame_s5.upper_chord", "fold", [(20, 230), (90, 360), (165, 488)])
ln(2740, "frame_s1.upper_chord", "fold", [(975, 472), (1060, 250), (1140, 40)])
ln(2740, "module_r.silhouette", "silhouette", [(1100, 290), (1270, 290), (1270, 470), (1100, 450)])
for i, (x0, x1) in enumerate(((340, 430), (430, 520), (520, 620), (620, 720))):
    pass
ln(2740, "wire.a", "silhouette", [(200, 440), (340, 215)])
ln(2740, "wire.b", "silhouette", [(415, 490), (430, 230)])
ln(2740, "wire.c", "silhouette", [(530, 490), (520, 240)])
ln(2740, "wire.d", "silhouette", [(715, 480), (625, 240)])
ln(2740, "wire.e", "silhouette", [(960, 470), (720, 225)])
ln(2760, "road.outer_edge", "fold", [(240, 100), (330, 200), (560, 250), (740, 250)])
ln(2760, "drum_low.silhouette_left", "silhouette", [(360, 260), (365, 330), (400, 420)])
ln(2760, "armA.module_silhouette", "silhouette", [(740, 0), (760, 120), (790, 160), (960, 200), (1040, 100)])
ln(2760, "tunnelA.lower_edge", "silhouette", [(960, 200), (1100, 280), (1260, 380)])
ln(2774, "top.rim", "fold", [(410, 200), (600, 285), (860, 190)])
ln(2774, "column.left", "silhouette", [(510, 0), (505, 100)])
ln(2774, "column.right", "silhouette", [(760, 0), (765, 100)])
ln(2774, "road.outer_edge", "fold", [(360, 280), (380, 380), (450, 450), (560, 480)])
ln(2790, "outer_ring.top_edge", "fold", [(320, 300), (500, 240), (760, 240), (930, 280)])
ln(2790, "column.left", "silhouette", [(548, 100), (548, 500)])
ln(2804, "column.top_rim", "fold", [(590, 380), (660, 372), (740, 385)])
ln(2804, "outer_ring.far_arc", "fold", [(760, 470), (860, 485), (960, 520)])
ln(2804, "canister_r.silhouette", "silhouette", [(1100, 370), (1100, 490), (1160, 490), (1160, 370)])

doc = {"shot": "l7_dock_a7", "frames": F,
       "parts": {
           "drum": {"shape": "ribbed cylinder R24 z0..50 about (17,3)", "notes": "96 panel columns, bands, red plates z6, arrows z13"},
           "frame": {"shape": "hexagonal box-truss ring, corners at az 175/242/304 about (19.85,2.29), Rc 44.75, top on a 4 deg tilted plane z~-3..-9"},
           "decks": {"shape": "11 stacked ring decks z -3..-45 about (16.5,5), lips r 21-23.6"},
           "road": {"shape": "walkway ring z30.5 r24..32.5"},
           "top": {"shape": "rim z50-52 r28, cone r20->14 z53-62, 12-sided column r14 z62-100 about (19.5,3.3)"},
           "arms": {"shape": "3 docking arms az -93/148/18 z49: 2 framed white boxes r25-50, tunnel r3.2 to r82, gold end"},
           "outer_ring": {"shape": "ring r86 z37 with machinery chain and canisters (az 28 r92 to z90, az149 r84 to z92)"}},
       "ratios": ["drum width : frame width = 0.53 at 2740 (x 190..870)",
                  "frame bottom side spans x 165..975 at 2740, 60-66 deg corner spacing -> hexagon",
                  "column : drum radius = 14 : 24 (2774)"]}
json.dump(doc, open(SHOT / "LINES.json", "w", encoding="utf-8"), indent=1)
print("frames", sorted(F), "anchors", sum(len(v["anchors"]) for v in F.values()), "lines", sum(len(v["lines"]) for v in F.values()))
