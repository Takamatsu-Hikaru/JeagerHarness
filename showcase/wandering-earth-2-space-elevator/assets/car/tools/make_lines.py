"""Writes assets/car/LINES.json (DESIGN.md section 14 format) from the traced picks below and draws them
on the reference frames (assets/car/lines/NNNN.jpg). Picks are source-frame pixels (1280x564).
Each line names the builder function in build.py that consumes it."""
import json
from pathlib import Path

from PIL import Image, ImageDraw

H = Path(__file__).resolve().parents[1]
F = {}
F["1700"] = {
    "anchors": {
        "hull.top_left": [338, 76], "hull.top_right": [1188, 79],
        "band.top_left": [426, 191], "band.top_right": [1134, 191],
        "door_left.port": [584, 218], "door_right.port": [955, 218], "band.centre_port": [770, 214],
        "window_1.centre": [630, 221], "window_4.centre": [711, 221], "window_5.centre": [830, 221],
        "window_8.centre": [911, 221],
        "end_window_left.centre": [505, 221], "end_window_right.centre": [1032, 223],
        "upper.UEG": [472, 158], "upper.n02": [1061, 162],
        "plate_sev.centre": [491, 310], "plate_ueg.centre": [1065, 310], "gate.emblem": [775, 305],
        "bracket_left": [643, 356], "bracket_right": [898, 356],
        "skirt.lip_left": [426, 364], "skirt.lip_right": [1165, 364],
        "pod_A.recess_top_outer": [95, 196]},
    "lines": {
        "hull.silhouette_top": {"kind": "silhouette", "pts": [[338, 76], [555, 78], [600, 125], [1010, 125], [1050, 79], [1188, 79]],
                                "part": "hull shoulders + roof deck", "builder": "build_hull_shoulders, build_hull_upper"},
        "hull.end_left": {"kind": "silhouette", "pts": [[338, 76], [305, 175], [303, 390]],
                          "part": "hull end slope + plan chamfer", "builder": "build_hull_upper, build_hull_core"},
        "hull.end_right": {"kind": "silhouette", "pts": [[1188, 79], [1196, 180], [1195, 390]],
                           "part": "hull end slope + plan chamfer", "builder": "build_hull_upper, build_hull_core"},
        "pad.front_top": {"kind": "fold", "pts": [[555, 87], [1010, 87]], "part": "roof_pad", "builder": "build_roof_pad"},
        "band.top_edge": {"kind": "step", "pts": [[426, 191], [1134, 191]], "part": "window band top ledge", "builder": "build_hull_core"},
        "band.bottom_edge": {"kind": "step", "pts": [[426, 248], [1134, 248]], "part": "window band / lip", "builder": "build_hull_core"},
        "lip.bottom": {"kind": "step", "pts": [[432, 268], [1128, 268]], "part": "lip / cargo band", "builder": "build_hull_core"},
        "skirt.lip": {"kind": "fold", "pts": [[426, 364], [1165, 364]], "part": "sill top front edge", "builder": "build_sill"},
        "skirt.bottom": {"kind": "silhouette", "pts": [[400, 391], [1190, 391]], "part": "sill underside", "builder": "build_sill"},
        "door_left.channel_l": {"kind": "seam", "pts": [[566, 191], [566, 364]], "part": "door + gate channel",
                                "builder": "build_side_doors, build_gate_channels"},
        "door_left.channel_r": {"kind": "seam", "pts": [[599, 191], [599, 364]], "part": "door + gate channel",
                                "builder": "build_side_doors, build_gate_channels"},
        "door_right.channel_l": {"kind": "seam", "pts": [[938, 191], [938, 364]], "part": "door + gate channel",
                                 "builder": "build_side_doors, build_gate_channels"},
        "door_right.channel_r": {"kind": "seam", "pts": [[976, 191], [976, 364]], "part": "door + gate channel",
                                 "builder": "build_side_doors, build_gate_channels"},
        "plate_sev.outline": {"kind": "step", "pts": [[438, 279], [545, 279], [545, 337], [438, 337], [438, 279]],
                              "part": "cargo plate SEV-02", "builder": "build_cargo_plates"},
        "plate_ueg.outline": {"kind": "step", "pts": [[988, 279], [1095, 279], [1095, 337], [988, 337], [988, 279]],
                              "part": "cargo plate UEG", "builder": "build_cargo_plates"},
        "gate.outline": {"kind": "step", "pts": [[622, 270], [884, 270], [884, 364], [622, 364], [622, 270]],
                         "part": "centre gate plate", "builder": "build_cargo_plates, build_number_strips"},
        "gate.hazard": {"kind": "paint", "pts": [[668, 355], [872, 355]], "part": "hazard stripe", "builder": "build_plate_markings"},
        "pod_A.recess": {"kind": "step", "pts": [[95, 196], [300, 196], [300, 421], [95, 421], [95, 196]],
                         "part": "pod A C-recess (open toward the hull)", "builder": "build_pod"},
        "pod_A.top": {"kind": "silhouette", "pts": [[10, 130], [290, 130]], "part": "pod A top", "builder": "build_pod"}}}
F["1699"] = {
    "note": "anchors only, picked on SfM key frame 1699 (the 1700 match camera is interpolated between keys 1699/1703)",
    "anchors": {
        "door_left.port": [594, 224], "door_right.port": [981, 226], "band.centre_port": [787, 221], "gate.emblem": [787, 326],
        "plate_sev.centre": [502, 326], "plate_ueg.centre": [1066, 324], "upper.UEG": [478, 162], "upper.n02": [1090, 168],
        "bracket_left": [656, 371], "bracket_right": [920, 371], "window_1.centre": [642, 227], "window_4.centre": [726, 227],
        "band.module_right": [1157, 227], "pod_A.recess_top_outer": [94, 206], "hull.top_left": [362, 77],
        "skirt.lip_left": [431, 381], "end_window_left.centre": [512, 227]},
    "lines": {}}
F["1731"] = {
    "note": "picked on 1731 (an SfM key frame next to 1730)",
    "anchors": {
        "door_left.port": [515, 152], "door_right.port": [754, 154], "band.centre_port": [634, 151], "gate.emblem": [633, 213],
        "plate_sev.centre": [457, 215], "plate_ueg.centre": [813, 215], "upper.UEG": [445, 124], "upper.n02": [826, 124],
        "bracket_left": [552, 241], "bracket_right": [718, 241], "pod_A.n02": [152, 135], "pod_B.n02": [1117, 134],
        "pod_A.slot_top": [146, 201], "pod_B.slot_top": [1123, 200], "pod_A.face_outer_top": [66, 110],
        "pod_B.face_outer_top": [1203, 112], "pod_A.face_outer_bottom": [64, 300], "band.module_right": [870, 157]},
    "lines": {
        "band.top_edge": {"kind": "step", "pts": [[413, 141], [877, 141]], "part": "window band top ledge", "builder": "build_hull_core"},
        "band.bottom_edge": {"kind": "step", "pts": [[413, 169], [877, 169]], "part": "window band / lip", "builder": "build_hull_core"},
        "skirt.lip": {"kind": "fold", "pts": [[412, 248], [898, 248]], "part": "sill top front edge", "builder": "build_sill"},
        "pod_A.outer_edge": {"kind": "silhouette", "pts": [[66, 110], [64, 300]], "part": "pod A outer end", "builder": "build_pod"},
        "pod_B.outer_edge": {"kind": "silhouette", "pts": [[1203, 112], [1205, 290]], "part": "pod B outer end", "builder": "build_pod"},
        "pod_A.top": {"kind": "silhouette", "pts": [[90, 92], [330, 95]], "part": "pod A top", "builder": "build_pod"},
        "pod_A.white_bottom": {"kind": "paint", "pts": [[64, 300], [250, 303]], "part": "pod A white body / dark base", "builder": "build_pod"},
        "belly.side_left": {"kind": "silhouette", "pts": [[340, 300], [345, 420]], "part": "belly", "builder": "build_belly"},
        "belly.side_right": {"kind": "silhouette", "pts": [[965, 300], [960, 420]], "part": "belly", "builder": "build_belly"}}}
F["870"] = {
    "anchors": {"pad.corner_pxpy": [323, 157], "pad.corner_pxny": [570, 13], "pad.corner_nxny": [717, 180],
                "pad.corner_nxpy": [440, 370], "pad.n02": [510, 170], "pad.UEG": [420, 220],
                "side_py.UEG": [253, 213], "side_py.n02": [377, 453]},
    "lines": {
        "pad.outline": {"kind": "fold", "pts": [[323, 157], [570, 13], [717, 180], [440, 370], [323, 157]], "part": "roof_pad",
                        "builder": "build_roof_pad"},
        "pad.line_px": {"kind": "paint", "pts": [[320, 143], [440, 79]], "part": "pad guide line", "builder": "build_roof_pad_markings"},
        "pad.line_nx": {"kind": "paint", "pts": [[493, 263], [607, 193]], "part": "pad guide line", "builder": "build_roof_pad_markings"},
        "side_py.markings": {"kind": "paint", "pts": [[253, 213], [377, 453]], "part": "+Y upper band markings seen from above",
                             "builder": "build_upper_band_markings"},
        "skylight.outer_edge": {"kind": "step", "pts": [[500, 400], [733, 247]], "part": "glazed bays on the -X end slope",
                                "builder": "build_roof_skylight"}}}
F["270"] = {
    "anchors": {"upper.UEG": [453, 437], "upper.n02": [671, 452], "pod_A.n02": [296, 456], "pod_B.n02": [834, 487],
                "pad.n02": [594, 369], "gate.emblem": [557, 514], "plate_sev.centre": [457, 501], "plate_ueg.centre": [655, 516]},
    "lines": {
        "pad.near_edge": {"kind": "fold", "pts": [[487, 416], [680, 416]], "part": "roof_pad", "builder": "build_roof_pad"},
        "pod_A.top_front": {"kind": "fold", "pts": [[271, 439], [406, 439]], "part": "pod A top front edge", "builder": "build_pod"},
        "pod_B.top_front": {"kind": "fold", "pts": [[734, 453], [889, 453]], "part": "pod B top front edge", "builder": "build_pod"},
        "skirt.lip": {"kind": "fold", "pts": [[411, 544], [731, 550]], "part": "sill top front edge", "builder": "build_sill"}}}
PARTS = {
    "hull": {"shape": "octagonal box with 45-deg plan chamfers; upper band leans in 0.6:1 on all sides; two raised end shoulders"},
    "roof_pad": {"shape": "dark raised slab between the shoulders, X:Y = 0.9"},
    "band": {"shape": "vertical window band, 2 door channels, windows 1|4|port|4|1, dark window modules at both ends"},
    "skirt": {"shape": "recessed cargo band with 3 plates; protruding sill (lip) with 2 tan brackets"},
    "belly": {"shape": "dark octagonal keel, ~0.8 of the white body height; machinery cross below"},
    "pod_A..D": {"shape": "white block 20.6 x 11.7 x 17 m, C-recess open toward the hull, guide sleeve + strut + fan on top, "
                          "dark base with twin boosters"}}
RATIOS = [
    "door spacing : hull white length (sill) = 0.42 (f1700 375/890 px, f54 576 px)",
    "window band height : hull length = 0.064; cargo band height : hull length = 0.108 (f1700)",
    "pod '02' centres at +-2.0 door spacings from the hull centre (SfM, both pods agree to 0.2 m)",
    "pod outer face ~1.2 m proud of the window band (SfM depth, +-0.5 m)",
    "roof pad X : Y = 0.86 (f870, rectified); pad length : hull length = 0.52 (f1700)",
    "hull plan width : length ~ 0.64 at band level (32 : 50 incl. chamfers)"]
out = {"asset": "car", "frames": F, "parts": PARTS, "ratios": RATIOS,
       "anchor_3d": "every anchor exists in the asset as an empty named anchor:car.<name> (build.py build_anchors)"}
json.dump(out, open(H / "LINES.json", "w"), indent=1)
COL = {"silhouette": (255, 60, 60), "fold": (255, 200, 0), "step": (0, 220, 255), "seam": (120, 255, 120), "paint": (255, 120, 255)}
(H / "lines").mkdir(exist_ok=True)
for f, d in F.items():
    im = Image.open(H / f"ref/{int(f):04d}.jpg").convert("RGB")
    dr = ImageDraw.Draw(im)
    for n, ln in d["lines"].items():
        dr.line([tuple(p) for p in ln["pts"]], fill=COL[ln["kind"]], width=2)
    for n, (x, y) in d["anchors"].items():
        dr.ellipse((x - 4, y - 4, x + 4, y + 4), outline=(255, 255, 255), width=2)
        dr.text((x + 5, y - 12), n, fill=(255, 255, 0))
    im.save(H / f"lines/{int(f):04d}.jpg", quality=90)
print("ok")
