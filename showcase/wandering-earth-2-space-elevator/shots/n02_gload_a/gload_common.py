"""Shared code for n02_gload_a and n03_gload_b (cabin G-LOAD monitor shots).

Contains the PIL screen-UI generator (one texture per distinct G value) and helpers used by both
shots' build.py.

Round 2 changes (lead FIX_1):
  * palette: dark green-navy background, teal lines (#5fd6e0), dimmer whites (screen was too blue/bright)
  * content layout re-fitted to the reference (scale + offset), see LAYOUT below
  * car schematic redrawn from zoomed reference crops: stepped body, double-outline inner rect,
    end pods with cut-outs, two struts per side, wide gold lattice cradle, dark translucent fill
  * CORE MONITOR icon enlarged and labelled
  * texture softened (gaussian ~0.7 px at 2048)
"""
import os, math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

W, H = 2048, 1280

FONT = "C:/Windows/Fonts/bahnschrift.ttf"
MONO = "C:/Windows/Fonts/consola.ttf"

# ---- palette (round 3, FIX_2/2: hazier, green-shifted teal, less blue, lower contrast) ------
BG        = (8, 21, 20)
BG2       = (11, 30, 28)
CY        = (104, 214, 202, 255)
CY_DIM    = (46, 112, 110, 255)
CY_MID    = (76, 172, 168, 255)
CY_FAINT  = (25, 66, 64, 185)
WHITE     = (208, 216, 204, 255)
GREY      = (112, 130, 122, 255)
ORANGE    = (150, 112, 56, 255)
ORANGE_D  = (88, 64, 32, 255)
RED       = (112, 22, 22, 255)
GOLD      = (128, 114, 62, 255)
GOLD_L    = (158, 142, 82, 255)
GOLD_FILL = (92, 82, 40, 140)
# car body fills
BODY_TOP  = (24, 78, 82, 238)
BODY_BOT  = (15, 55, 61, 238)
BODY_IN   = (7, 29, 34, 245)
POD_FILL  = (20, 66, 72, 235)
RIB       = (46, 108, 111, 150)
TEAL_FILL = (22, 74, 80, 210)
TEAL_FILL2= (28, 88, 94, 225)

# ---- content layout: content canvas (2048x1280) -> screen texture ---------------------------
# fitted so UI landmarks land where the reference frame has them (FIX 7); used by both shots.
LAYOUT = dict(w=1969, h=1181, x=40, y=133)
# n02 screen-space -> content-space mapping used by the schematic (frame 0950 screen pixels)
CX0, CX1 = 306.0, 966.0
CY0, CY1 = 30.0, 473.0
CW_TEX, CH_TEX = 2048.0, 1280.0


def ux(x):
    """reference screen x (1280 px frame) -> content canvas x"""
    u = (x - CX0) / (CX1 - CX0) * CW_TEX
    return (u - LAYOUT["x"]) / (LAYOUT["w"] / CW_TEX)


def vy(y):
    v = (y - CY0) / (CY1 - CY0) * CH_TEX
    return (v - LAYOUT["y"]) / (LAYOUT["h"] / CH_TEX)


def wpx(x):
    """stroke width: screen px -> content px"""
    return x * 3.35


def font(size, weight="Condensed", bold=False):
    name = "SemiBold Condensed" if bold else weight
    f = ImageFont.truetype(FONT, max(6, int(round(size))))
    try:
        f.set_variation_by_name(name)
    except Exception:
        pass
    return f


def mono(size):
    return ImageFont.truetype(MONO, max(6, int(round(size))))


def text(d, x, y, s, size=20, fill=WHITE, anch="ls", bold=False, weight="Condensed", spacing=0):
    d.text((x, y), s, font=font(size, weight, bold), fill=fill, anchor=anch, spacing=spacing)


def mtext(d, x, y, s, size=14, fill=CY_MID, anch="ls"):
    d.text((x, y), s, font=mono(size), fill=fill, anchor=anch)


def line(d, pts, fill=CY_DIM, width=2):
    d.line([(x, y) for x, y in pts], fill=fill, width=max(1, int(round(width))))


def rect(d, x0, y0, x1, y1, fill=None, outline=CY_DIM, width=2, radius=0):
    if radius:
        d.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill, outline=outline,
                            width=max(1, int(round(width))))
    else:
        d.rectangle([x0, y0, x1, y1], fill=fill, outline=outline, width=max(1, int(round(width))))


def glow(img, bright=150, radius=2.6, amount=0.32):
    g = img.convert("L").point(lambda v: 255 if v > bright else 0)
    g = g.filter(ImageFilter.GaussianBlur(radius))
    b = Image.new("RGB", img.size, (56, 130, 150))
    return Image.composite(ImageChops.add(img, b, scale=1.0, offset=0), img,
                           g.point(lambda v: int(v * amount)))


def dashes(d, x0, y0, x1, rows=3, dy=16, seed=1, col=CY_DIM):
    rnd = random.Random(seed)
    for r in range(rows):
        x = x0
        while x < x1:
            w = rnd.randint(5, 24)
            if rnd.random() < 0.8:
                line(d, [(x, y0 + r * dy), (x + w, y0 + r * dy)], col, 1.6)
            x += w + rnd.randint(2, 7)


# --------------------------------------------------------------------------- UI chrome
def draw_top_bar(d):
    cx, cy = 110, 100
    line(d, [(cx - 52, cy - 22), (cx, cy - 32), (cx + 52, cy - 22)], CY, 2.2)
    line(d, [(cx - 52, cy - 22), (cx - 30, cy + 2), (cx, cy + 10), (cx + 30, cy + 2), (cx + 52, cy - 22)], CY, 2.0)
    line(d, [(cx, cy - 22), (cx, cy + 14)], CY, 1.8)
    line(d, [(cx - 22, cy - 8), (cx, cy + 1), (cx + 22, cy - 8)], CY_MID, 1.4)
    d.ellipse([cx - 7, cy - 34, cx + 7, cy - 20], outline=CY, width=2)
    dashes(d, x0=196, x1=336, y0=66, rows=4, dy=17, seed=11)
    tabs = [("AUX", 63), ("EMERGENCY\nSYSTEM", 135), ("POWER SYSTEM\nEMERGENCY", 134),
            ("CIRCUIT\nINTERIOR", 134), ("FIRE DETECTION\nSYSTEM", 134),
            ("WATER SUPPLY\nSYSTEM", 134), ("HYBRID\nALIGNMENT", 134),
            ("LIFE SUPPORT\nSYSTEM", 134), ("COOLING\nSYSTEM", 134), ("SECURITY\nSYSTEM", 134)]
    x = 352
    for lab, w in tabs:
        rect(d, x, 52, x + w, 152, outline=CY_FAINT, width=1.4)
        if "\n" in lab:
            a, b = lab.split("\n")
            text(d, x + w / 2, 98, a, 16, CY_MID, anch="mm")
            text(d, x + w / 2, 122, b, 16, CY_MID, anch="mm")
        else:
            text(d, x + w / 2, 108, lab, 17, CY_MID, anch="mm")
        x += w + 8
    dashes(d, x0=1706, x1=1920, y0=66, rows=4, dy=17, seed=12)
    line(d, [(10, 164), (1930, 164)], CY_FAINT, 1.2)


def draw_header(d):
    text(d, 30, 300, "G", 170, CY, weight="Light Condensed")
    line(d, [(8, 180), (8, 322), (26, 322)], CY_FAINT, 1.6)
    line(d, [(96, 322), (120, 322)], CY_FAINT, 1.6)
    text(d, 165, 262, "MONITOR", 50, WHITE)
    text(d, 400, 262, "SEV-02", 48, WHITE)
    for i in range(2):
        for j in range(2):
            rect(d, 1478 + i * 13, 228 + j * 13, 1488 + i * 13, 238 + j * 13, outline=ORANGE, width=1.2)
    text(d, 1500, 262, "CABIN MONITOR", 58, WHITE, bold=True)
    text(d, 1882, 262, "POWER", 46, WHITE)
    line(d, [(10, 340), (370, 340)], CY_FAINT, 1.4)
    mtext(d, 20, 242, "SUPPLY", 11, CY_DIM)
    mtext(d, 20, 260, "NORM 01", 11, CY_DIM)
    mtext(d, 20, 278, "0. 1 14", 11, CY_DIM)
    mtext(d, 20, 296, "0.0 44", 11, CY_DIM)


def draw_left_column(d):
    text(d, 172, 322, "NORMAL", 42, WHITE)
    line(d, [(168, 336), (352, 336)], CY, 2.0)
    text(d, 160, 418, "COMMUNICATION", 32, WHITE)
    line(d, [(10, 432), (370, 432)], CY_FAINT, 1.2)
    for i, lab in enumerate(["CHANNEL 1", "CHANNEL 2"]):
        x0 = 22 + i * 170
        rect(d, x0, 528, x0 + 160, 578, fill=(58, 45, 23, 255), outline=ORANGE, width=1.6)
        text(d, x0 + 80, 562, lab, 25, (214, 194, 148, 255), anch="mm")
        mtext(d, x0 + 2, 606, "NORM 01.1", 12, CY_DIM)
        mtext(d, x0 + 2, 622, "0.0 4.2", 12, CY_DIM)
    line(d, [(10, 652), (370, 652)], CY_FAINT, 1.2)
    for y in (700, 895):
        rect(d, 25, y, 180, y + 26, fill=ORANGE, outline=None)
        rect(d, 25, y, 180, y + 26, outline=ORANGE_D, width=1)
        text(d, 190, y + 22, "PROPULSION STORAGE", 22, GREY)
    text(d, 25, 782, "RESIDUAL CONTENT", 21, GREY)
    text(d, 25, 852, "100", 64, WHITE, weight="SemiCondensed")
    text(d, 112, 852, "%", 34, WHITE)
    rect(d, 185, 745, 355, 845, outline=CY_DIM, width=1.6)
    line(d, [(202, 795), (238, 795), (238, 775), (268, 775), (268, 817), (238, 817)], CY, 2)
    d.ellipse([236, 760, 264, 788], outline=CY, width=2)
    line(d, [(264, 768), (284, 768), (292, 780), (292, 800), (284, 812), (264, 812)], CY, 1.8)
    text(d, 196, 832, "NORMAL", 17, GREY)
    line(d, [(10, 878), (370, 878)], CY_FAINT, 1.2)
    for y in (980, 1085):
        text(d, 25, y + 24, "EMERGENCY POWER" if y == 980 else "EMERGENCY LIFE", 17, GREY)
        text(d, 25, y + 46, "SUPPLY" if y == 980 else "SUPPORT SYSTEM", 17, GREY)
        text(d, 195, y + 24, "VOLTAGE", 17, GREY)
        text(d, 195, y + 46, "STABILIZER", 17, GREY)
        text(d, 25, y + 86, "NORMAL", 30, WHITE, weight="SemiCondensed")
        text(d, 195, y + 86, "NORMAL", 21, GREY)
        for j in range(2):
            for k in range(2):
                rect(d, 315 + j * 14, y + 68 + k * 14, 325 + j * 14, y + 78 + k * 14,
                     outline=CY_MID, width=1)
        line(d, [(10, y + 104), (370, y + 104)], CY_FAINT, 1.2)
    draw_icon_button(d, 62, 1204, 120, 1258, "open")
    text(d, 132, 1248, "OPEN", 32, WHITE)
    draw_icon_button(d, 228, 1204, 290, 1258, "close")
    text(d, 302, 1248, "CLOSE", 32, WHITE)


def draw_icon_button(d, x0, y0, x1, y1, kind):
    rect(d, x0, y0, x1, y1, outline=WHITE, width=2.4, radius=5)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if kind == "open":
        line(d, [(cx + 12, cy - 16), (cx - 11, cy), (cx + 12, cy + 16)], WHITE, 2.8)
        line(d, [(cx - 11, cy - 16), (cx - 11, cy + 16)], WHITE, 2.8)
    else:
        for s in (-1, 1):
            line(d, [(cx + s * 5, cy - 16), (cx + s * 20, cy), (cx + s * 5, cy + 16)], WHITE, 2.8)


def draw_main_frame(d):
    for x in range(390, 1830, 80):
        line(d, [(x, 225), (x, 1218)], (10, 28, 34), 1)
    for y in range(215, 1258, 80):
        line(d, [(378, y), (1830, y)], (10, 28, 34), 1)
    rect(d, 378, 215, 1830, 1258, outline=CY_FAINT, width=1.6)
    for (x, y, dx, dy) in [(378, 215, 1, 1), (1830, 215, -1, 1), (378, 1258, 1, -1), (1830, 1258, -1, -1)]:
        line(d, [(x, y), (x + 24 * dx, y)], CY_MID, 2)
        line(d, [(x, y), (x, y + 24 * dy)], CY_MID, 2)


def draw_gl(d, value):
    text(d, 655, 452, "G-LOAD", 86, WHITE)
    digits = [value[0], value[1] + ".", value[3]]
    xs = [(901, 988), (1002, 1089), (1122, 1209)]
    for (x0, x1), ch in zip(xs, digits):
        rect(d, x0, 337, x1, 480, outline=WHITE, width=3, radius=8)
        text(d, (x0 + x1) / 2, 470, ch, 134, WHITE, anch="ms", weight="SemiBold Condensed", bold=True)
    rect(d, 1222, 338, 1309, 482, fill=RED, outline=(168, 44, 42, 255), width=1.4, radius=3)
    text(d, 1265, 470, "G", 128, (226, 226, 220, 255), anch="ms", weight="SemiBold Condensed", bold=True)
    rect(d, 905, 496, 985, 520, outline=CY_MID, width=1.2)
    text(d, 945, 514, "NORMAL", 13, CY_MID, anch="mm")
    line(d, [(894, 496), (894, 508)], CY_MID, 1.3)
    rect(d, 878, 352, 894, 370, outline=CY_MID, width=1.3)
    d.arc([881, 340, 891, 358], 180, 360, fill=CY_MID, width=2)
    tx = 1352
    for i, s in enumerate(["EMERGENCY SYSTEM", "MONITOR", "", "GUARD THE SYSTEM", "MONITOR", "", "▸  G-LOAD"]):
        mtext(d, tx, 390 + i * 19, s, 14, GREY)
    line(d, [(1338, 322), (1338, 342), (1540, 342)], CY_FAINT, 1.3)


# --------------------------------------------------------------------------- car schematic
def draw_schematic(d, layer):
    """Car side elevation, traced from reference frame 0950 (pixels of the 1280x564 frame).
    ux/vy map frame coordinates into the content canvas. Part tree: fore canister, fore
    mini-stack, fore pod, hull (chamfered ends, inner dark body), aft pod, aft canister, aft
    ribbed skirt, four legs, gold lattice cradle, callouts, CORE-ST-M table."""
    g = ImageDraw.Draw(layer)

    def P(pts):
        return [(ux(x), vy(y)) for x, y in pts]

    def L(pts, col=CY_MID, w=0.9):
        g.line(P(pts), fill=col, width=max(1, int(round(w * 3.3))), joint="curve")

    def RR(x0, y0, x1, y1, radius=4, fill=None, outline=CY, w=1.0):
        g.rounded_rectangle([ux(x0), vy(y0), ux(x1), vy(y1)], radius=radius * 3.2,
                            fill=fill, outline=outline, width=max(1, int(round(w * 3.3))))

    def POLY(pts, fill=None, outline=CY, w=1.0):
        pp = P(pts)
        g.polygon(pp, fill=fill)
        if outline is not None:
            g.line(pp + [pp[0]], fill=outline, width=max(1, int(round(w * 3.3))), joint="curve")

    # ---- gold lattice cradle (frame 0950: x 589..734, y 351..387) --------------------------
    GOLD_M  = (94, 84, 46, 228)
    GOLD_LL = (138, 124, 74, 255)
    POLY([(583, 367), (594, 367), (600, 379), (588, 379)], fill=(84, 76, 42, 215), outline=GOLD, w=0.7)
    POLY([(727, 367), (738, 367), (733, 379), (722, 379)], fill=(84, 76, 42, 215), outline=GOLD, w=0.7)
    POLY([(589, 352), (734, 352), (729, 364), (594, 364)], fill=GOLD_M, outline=GOLD_LL, w=0.8)
    L([(590, 353), (733, 353)], (170, 154, 98, 255), 0.7)
    for i in range(5):
        x = 596 + i * 27
        RR(x, 354, x + 22, 362, radius=1, fill=(132, 120, 70, 225), outline=(76, 68, 38, 230), w=0.35)
    # dark recess band with gold dividers
    POLY([(594, 364), (729, 364), (725, 373), (598, 373)], fill=(28, 38, 28, 240),
         outline=(64, 58, 32, 255), w=0.5)
    for x in range(605, 725, 28):
        L([(x, 365), (x - 2, 372)], (104, 93, 52, 235), 0.5)
    # lower rail with greebles
    POLY([(591, 373), (731, 373), (726, 381), (596, 381)], fill=GOLD_M, outline=GOLD_LL, w=0.8)
    L([(593, 374), (729, 374)], (160, 145, 88, 200), 0.5)
    rnd = random.Random(31)
    for i in range(14):
        x = rnd.uniform(599, 723)
        y = rnd.uniform(375, 380)
        L([(x, y), (x + rnd.uniform(2, 5), y)], (54, 50, 26, 220), 0.55)
    # bottom step
    POLY([(604, 381), (718, 381), (713, 389), (609, 389)], fill=(100, 90, 50, 228),
         outline=GOLD, w=0.7)
    for x in range(614, 713, 13):
        L([(x, 382), (x + 2, 388)], (56, 52, 28, 190), 0.5)

    # ---- canisters and shoulder stacks (behind the pods) ----------------------------------
    RR(550, 203, 567, 258, radius=5, fill=(14, 50, 56, 232), outline=CY_MID, w=1.0)
    RR(553, 208, 564, 216, radius=3, fill=(32, 88, 92, 215), outline=CY_DIM, w=0.7)
    L([(551, 251), (566, 251)], CY_DIM, 0.6)
    RR(793, 200, 810, 258, radius=6, fill=(14, 50, 56, 232), outline=CY, w=1.1)
    RR(796, 206, 807, 214, radius=3, fill=(32, 88, 92, 215), outline=CY_DIM, w=0.7)
    L([(794, 251), (809, 251)], CY_DIM, 0.6)
    POLY([(538, 257), (538, 233), (543, 228), (550, 233), (550, 257)],
         fill=(13, 46, 52, 230), outline=CY_MID, w=0.8)
    POLY([(800, 257), (800, 236), (806, 232), (812, 236), (812, 257)],
         fill=(13, 46, 52, 230), outline=CY_MID, w=0.8)

    # ---- hull -----------------------------------------------------------------------------
    body = [(570, 255), (585, 243), (745, 243), (760, 255), (760, 334),
            (746, 350), (604, 353), (586, 343), (570, 343)]
    POLY(body, fill=(12, 44, 50, 242), outline=(88, 174, 170, 255), w=1.2)
    # top facets and long bands
    POLY([(587, 245), (745, 245), (752, 252), (581, 252)], fill=(16, 56, 60, 242), outline=None)
    L([(582, 253), (751, 253)], CY_MID, 0.7)
    L([(585, 259), (748, 259)], (56, 132, 134, 220), 0.5)
    L([(598, 247), (742, 247)], (114, 204, 200, 210), 0.6)
    for x in (604, 640, 676, 712, 736):
        L([(x, 253), (x, 261)], (52, 122, 124, 190), 0.45)
    L([(600, 256), (734, 256)], (40, 104, 108, 150), 0.45)
    # raised stacks at the ends of the top edge
    POLY([(580, 243), (580, 237), (593, 237), (597, 243)], fill=(15, 50, 56, 242), outline=CY_MID, w=0.8)
    POLY([(736, 243), (740, 237), (753, 237), (753, 243)], fill=(15, 50, 56, 242), outline=CY_MID, w=0.8)
    L([(581, 239), (592, 239)], (82, 166, 164, 200), 0.5)
    L([(741, 239), (752, 239)], (82, 166, 164, 200), 0.5)
    # end junction ladders
    for x0 in (570, 745):
        L([(x0 + 1, 262), (x0 + 1, 342)], CY_MID, 0.6)
        L([(x0 + 10, 262), (x0 + 10, 342)], (54, 128, 130, 220), 0.5)
        for y in range(266, 340, 6):
            L([(x0 + 2, y), (x0 + 9, y)], (48, 116, 118, 210), 0.45)
    RR(571, 295, 586, 326, radius=3, fill=(13, 46, 52, 235), outline=CY_MID, w=0.7)
    RR(746, 295, 761, 326, radius=3, fill=(13, 46, 52, 235), outline=CY_MID, w=0.7)
    # inner dark body, double outline
    RR(585, 276, 750, 322, radius=8, fill=(5, 23, 28, 245), outline=(86, 182, 178, 255), w=1.2)
    RR(590, 281, 745, 317, radius=6, fill=None, outline=(58, 138, 138, 235), w=0.7)
    RR(594, 288, 600, 315, radius=3, fill=(10, 40, 46, 235), outline=CY_DIM, w=0.6)
    RR(736, 288, 742, 315, radius=3, fill=(10, 40, 46, 235), outline=CY_DIM, w=0.6)
    L([(610, 300), (726, 300)], (30, 84, 88, 130), 0.45)
    L([(604, 288), (732, 288)], (26, 76, 80, 120), 0.4)
    L([(604, 312), (732, 312)], (26, 76, 80, 120), 0.4)
    for x in range(612, 730, 12):
        L([(x, 292), (x, 296)], (34, 92, 96, 120), 0.35)
    # lower hull shell
    POLY([(570, 322), (760, 322), (760, 334), (746, 350), (604, 353), (586, 343), (570, 343)],
         fill=(15, 50, 56, 240), outline=None)
    L([(571, 324), (759, 324)], CY_MID, 0.7)
    L([(575, 330), (757, 330)], (54, 128, 130, 210), 0.6)
    for x in range(610, 742, 7):
        L([(x, 334), (x, 346)], RIB, 0.45)
    L([(586, 343), (604, 353), (746, 350), (760, 334)], (58, 138, 138, 210), 0.6)

    # ---- pods ------------------------------------------------------------------------------
    RR(490, 257, 560, 347, radius=7, fill=(12, 44, 50, 242), outline=CY_MID, w=1.2)
    RR(494, 261, 556, 343, radius=6, fill=None, outline=(60, 140, 140, 235), w=0.7)
    RR(499, 268, 548, 283, radius=2, fill=(22, 70, 76, 228), outline=CY_MID, w=0.6)
    RR(552, 286, 558, 326, radius=3, fill=(11, 40, 46, 232), outline=CY_MID, w=0.6)
    RR(516, 318, 528, 344, radius=4, fill=(15, 52, 58, 238), outline=CY_MID, w=0.7)
    RR(501, 291, 521, 333, radius=4, fill=(10, 38, 44, 235), outline=CY_MID, w=0.6)
    RR(506, 296, 516, 328, radius=3, fill=None, outline=(44, 110, 114, 190), w=0.45)
    L([(495, 286), (549, 286)], (54, 126, 128, 210), 0.5)
    L([(500, 331), (514, 331)], (54, 126, 128, 190), 0.45)
    RR(750, 257, 800, 347, radius=7, fill=(12, 44, 50, 242), outline=CY_MID, w=1.2)
    RR(754, 261, 796, 343, radius=6, fill=None, outline=(60, 140, 140, 235), w=0.7)
    RR(758, 268, 791, 283, radius=2, fill=(22, 70, 76, 228), outline=CY_MID, w=0.6)
    RR(752, 286, 758, 326, radius=3, fill=(11, 40, 46, 232), outline=CY_MID, w=0.6)
    RR(766, 318, 778, 344, radius=4, fill=(15, 52, 58, 238), outline=CY_MID, w=0.7)
    RR(779, 291, 799, 333, radius=4, fill=(10, 38, 44, 235), outline=CY_MID, w=0.6)
    RR(784, 296, 794, 328, radius=3, fill=None, outline=(44, 110, 114, 190), w=0.45)
    L([(751, 286), (796, 286)], (54, 126, 128, 210), 0.5)
    # aft ribbed skirt
    RR(800, 258, 812, 340, radius=2, fill=(13, 46, 52, 238), outline=CY_MID, w=0.6)
    for x in range(801, 812, 2):
        L([(x, 261), (x, 338)], (24, 68, 74, 190), 0.35)

    # ---- legs (two per side) ----------------------------------------------------------------
    def leg(x0, x1, y0, y1, foot=3, ribbed=False):
        POLY([(x0, y0), (x1, y0), (x1 - 1, y1), (x0 + 1, y1)],
             fill=(10, 42, 48, 238), outline=CY_MID, w=0.7)
        if ribbed:
            for yy in range(y0 + 4, y1 - 3, 2):
                L([(x0 + 1, yy), (x1 - 1, yy)], (28, 76, 80, 210), 0.35)
        POLY([(x0 - foot - 1, y1), (x1 + foot, y1), (x1 + foot - 1, y1 + 5), (x0 - foot, y1 + 5)],
             fill=(12, 46, 52, 240), outline=CY_MID, w=0.6)
    leg(488, 496, 347, 384, foot=3)
    leg(540, 552, 349, 392, foot=4, ribbed=True)
    leg(752, 764, 349, 388, foot=4)
    leg(790, 802, 347, 380, foot=4, ribbed=True)
    L([(496, 357), (510, 379)], (40, 106, 110, 200), 0.45)
    L([(552, 358), (568, 376)], (40, 106, 110, 200), 0.45)

    # ---- callouts (small, as in the film) ---------------------------------------------------
    CL = (52, 110, 114, 175)
    leaders = [
        ([(490, 270), (480, 267), (472, 265)], "NOSE PROPELLANT", (470, 265), "rs"),
        ([(490, 300), (478, 296), (472, 294)], "CABIN SEGMENT", (470, 294), "rs"),
        ([(500, 332), (480, 328), (472, 326)], "CORE-SEGMENT", (470, 326), "rs"),
        ([(800, 270), (820, 268), (846, 266)], "AFT SEGMENT", (848, 266), "ls"),
        ([(800, 310), (820, 308), (846, 306)], "AFT PROPELLANT", (848, 306), "ls"),
    ]
    for pts, lab, tp, anch in leaders:
        g.line(P(pts), fill=(32, 82, 90, 160), width=2)
        g.text((ux(tp[0]), vy(tp[1])), lab, font=font(20), fill=CL, anchor=anch)

    # ---- CORE-ST-M readout table (lower left of the car) ------------------------------------
    g.text((ux(466), vy(379)), "CORE-ST-M", font=font(26, bold=True), fill=(76, 156, 162, 215), anchor="ls")
    rnd = random.Random(7)
    for r in range(8):
        y = 386 + r * 7
        g.text((ux(467), vy(y)), f"{r+1:02d}", font=mono(12), fill=(40, 96, 102, 190), anchor="ls")
        g.text((ux(479), vy(y)), f"{rnd.randint(0,9999):04d}", font=mono(12), fill=(64, 140, 148, 210), anchor="ls")
        g.text((ux(503), vy(y)), f"{rnd.uniform(0,9):.3f}", font=mono(12), fill=(40, 96, 102, 190), anchor="ls")


def draw_bottom_row(d, layer=None):
    """Status row under the car, placed on the reference frame-0950 positions (round 3)."""
    def T(x, y, s, size, fill, anch="ls", bold=False):
        d.text((ux(x), vy(y)), s, font=font(size, bold=bold), fill=fill, anchor=anch)

    def M(x, y, s, size, fill, anch="ls"):
        d.text((ux(x), vy(y)), s, font=mono(size), fill=fill, anchor=anch)

    def box(x0, y0, x1, y1, s):
        d.rounded_rectangle([ux(x0), vy(y0), ux(x1), vy(y1)], radius=6,
                            outline=CY_MID, width=2)
        T((x0 + x1) / 2, y1 - 3, s, 15, (212, 214, 204, 255), anch="ms")

    T(570, 424, "HEAT SHIELD", 22, GREY)
    T(570, 436, "MONITOR", 22, WHITE)
    T(630, 424, "STATE", 22, GREY)
    box(628, 427, 660, 440, "OPEN")
    box(664, 427, 696, 440, "CLOSE")
    T(704, 424, "TEMPERATURE MONITOR", 22, GREY)
    T(704, 436, "NORMAL", 22, WHITE)
    T(786, 424, "INTACT RATE", 22, GREY)
    T(786, 436, "100 %", 24, WHITE)
    for i in range(3):
        xx = 828 + i * 6
        d.rectangle([ux(xx), vy(426), ux(xx + 4), vy(431)], outline=CY_MID, width=1)
    line(d, [(ux(565), vy(447)), (ux(952), vy(447))], CY_FAINT, 1.2)


def draw_core_monitor(g):
    """CORE MONITOR: larger isometric frame with X inside + label (FIX 2)."""
    def P(pts):
        return [(ux(x), vy(y)) for x, y in pts]
    g.text((ux(822), vy(371)), "CORE MONITOR", font=font(32), fill=(70, 148, 156, 190), anchor="ms")
    # frame: two offset squares joined at the corners, X inside
    x0, y0, x1, y1 = 802, 379, 843, 420
    # back frame offset up-left
    g.line(P([(x0 + 5, y0 + 2), (x1 + 5, y0 + 2), (x1 + 5, y1 + 2), (x0 + 5, y1 + 2), (x0 + 5, y0 + 2)]),
           fill=(54, 126, 140, 180), width=4)
    g.line(P([(x0, y0 + 6), (x1, y0 + 6), (x1, y1 + 6), (x0, y1 + 6), (x0, y0 + 6)]),
           fill=(112, 196, 208, 240), width=4)
    # corner posts
    for (px, py) in ((x0 - 1, y0 + 5), (x1 + 1, y0 + 5), (x0 - 1, y1 + 7), (x1 + 1, y1 + 7)):
        g.ellipse([ux(px - 5), vy(py - 5), ux(px + 5), vy(py + 5)],
                  outline=(120, 204, 214, 245), width=3)
        g.ellipse([ux(px - 2), vy(py - 2), ux(px + 2), vy(py + 2)], fill=(30, 90, 102, 220))
    # side rails
    g.line(P([(x0 + 4, y0 + 10), (x0 + 4, y1 + 2)]), fill=(84, 168, 182, 190), width=3)
    g.line(P([(x1 - 4, y0 + 10), (x1 - 4, y1 + 2)]), fill=(84, 168, 182, 190), width=3)
    # X
    g.line(P([(x0 + 10, y0 + 16), (x1 - 10, y1 - 4)]), fill=(122, 206, 218, 245), width=4)
    g.line(P([(x1 - 10, y0 + 16), (x0 + 10, y1 - 4)]), fill=(122, 206, 218, 245), width=4)


def draw_right_column(d):
    """Right-hand telemetry column: denser rows/icons per lead FIX_2 item 4."""
    line(d, [(1794, 225), (1794, 1218)], CY_FAINT, 1.4)

    def rule(y, x0=1806, x1=1944):
        line(d, [(x0, y), (x1, y)], CY_DIM, 1.3)
        line(d, [(x0, y), (x0 + 5, y - 3)], CY_MID, 0.9)
        line(d, [(x1, y), (x1 - 5, y - 3)], CY_MID, 0.9)

    def icon_sq(x0, y0, s=15, sym=0):
        rect(d, x0, y0, x0 + s, y0 + s, outline=CY_MID, width=1.3)
        if sym == 0:
            line(d, [(x0 + 4, y0 + 8), (x0 + 11, y0 + 8)], CY_MID, 1.0)
            line(d, [(x0 + 8, y0 + 4), (x0 + 8, y0 + 12)], CY_MID, 1.0)
        else:
            line(d, [(x0 + 4, y0 + 11), (x0 + 7, y0 + 5), (x0 + 11, y0 + 11)], CY_MID, 1.0)

    def bar_panel(y0, fill_col, lead, val, frac=0.55):
        rule(y0)
        rect(d, 1814, y0 + 12, 1884, y0 + 32, fill=(18, 48, 42, 255), outline=ORANGE_D, width=1)
        rect(d, 1814, y0 + 12, 1814 + (1884 - 1814) * frac, y0 + 32, fill=fill_col, outline=None)
        mtext(d, 1888, y0 + 28, val, 11, CY_DIM)
        mtext(d, 1814, y0 + 7, lead, 10, CY_DIM)

    # supply / flow header
    rule(232)
    mtext(d, 1808, 256, "SUPPLY 4", 12, CY_DIM)
    rect(d, 1892, 242, 1932, 264, fill=(50, 44, 24, 255), outline=ORANGE_D, width=1)
    mtext(d, 1912, 260, "5", 14, (198, 180, 112, 255), anch="ms")
    rule(280)
    mtext(d, 1806, 300, "FLOW 4", 12, CY_DIM)
    mtext(d, 1888, 300, "0.09", 12, CY_MID)
    rule(340)
    mtext(d, 1806, 396, "FLOW 5", 12, CY_DIM)
    mtext(d, 1888, 396, "0.31", 12, CY_MID)
    rect(d, 1812, 358, 1908, 378, fill=ORANGE, outline=ORANGE_D, width=1)
    rect(d, 1812, 424, 1888, 442, fill=ORANGE, outline=None)
    for i, s in enumerate(["NORM 0.4", "0.0 6.6", "SYS 02", "0.4 6.8"]):
        mtext(d, 1806, 472 + i * 15, s, 11, CY_DIM)
    rule(490)
    icon_sq(1806, 505)
    mtext(d, 1828, 517, "SYS 01  ON", 11, CY_DIM)
    icon_sq(1888, 505, sym=1)
    mtext(d, 1908, 517, "NORM", 11, CY_DIM)
    mtext(d, 1806, 548, "SYSTEM MONITOR", 11, GREY)
    rule(560)
    bar_panel(570, (96, 84, 40), "0.4 6.6", "ON", 0.4)
    mtext(d, 1806, 606, "AFT 01", 11, CY_DIM)
    mtext(d, 1888, 606, "LITE 01", 11, CY_DIM)
    # toggles
    for i, lab in enumerate(["SYS ON", "LIFE ON"]):
        y = 622 + i * 28
        mtext(d, 1802, y + 8, lab, 11, CY_DIM)
        rect(d, 1882, y - 4, 1922, y + 14, fill=(52, 42, 22, 255), outline=ORANGE_D, width=1)
        d.ellipse([1898, y + 1, 1908, y + 9], fill=ORANGE, outline=None)
    # gauge + three bracket rows
    cx, cy, r = 1836, 712, 34
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=CY_DIM, width=2)
    d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], outline=CY_MID, width=1)
    for a in range(0, 360, 24):
        ra = math.radians(a)
        line(d, [(cx + 37 * math.cos(ra), cy + 37 * math.sin(ra)),
                 (cx + 44 * math.cos(ra), cy + 44 * math.sin(ra))], CY_MID, 1.1)
    line(d, [(cx, cy), (cx + 20, cy - 14)], CY, 2.0)
    line(d, [(cx + 8, cy - 24), (cx + 14, cy - 30)], CY_MID, 1.2)
    for i in range(3):
        yy = cy - 32 + i * 26
        rect(d, 1888, yy, 1901, yy + 11, outline=CY_MID, width=1.1)
        rect(d, 1905, yy, 1918, yy + 11, outline=CY_MID, width=1.1)
        mtext(d, 1922, yy + 9, ["01", "02", "03"][i], 10, CY_DIM)
    rule(776)
    bar_panel(786, (86, 74, 38), "LITE 02", "0.31", 0.3)
    icon_sq(1806, 838, s=20, sym=1)
    mtext(d, 1832, 852, "POWER UNIT", 11, CY_DIM)
    mtext(d, 1886, 852, "NORM", 11, CY_DIM)
    rule(874)
    bar_panel(884, (70, 62, 30), "POWER OUTPUT", "LITE", 0.6)
    mtext(d, 1806, 956, "POWER OUTPUT", 11, GREY)
    rect(d, 1812, 966, 1910, 988, fill=(100, 78, 40, 255), outline=ORANGE_D, width=1)
    rect(d, 1812, 966, 1866, 988, fill=ORANGE, outline=None)
    rect(d, 1808, 1002, 1868, 1046, outline=CY_DIM, width=1.2)
    line(d, [(1816, 1036), (1826, 1018), (1836, 1040), (1846, 1014), (1856, 1032)], CY, 1.4)
    # dense table, 12 rows x 4 columns
    rnd = random.Random(3)
    for r2 in range(12):
        y = 1062 + r2 * 13
        mtext(d, 1806, y, f"{r2+1:02d}", 10, CY_DIM)
        mtext(d, 1822, y, f"{rnd.randint(0,99):02d}-{rnd.randint(0,99):02d}", 10, CY_DIM)
        mtext(d, 1872, y, f"{rnd.uniform(0,9):.2f}", 10, CY_MID)
        mtext(d, 1918, y, f"{rnd.randint(0,999):03d}", 10, CY_DIM)
    rule(1236)


def make_ui(value, seed=0):
    img = Image.new("RGB", (W, H), BG)
    grad = Image.new("L", (1, 64))
    for i in range(64):
        grad.putpixel((0, i), int(18 * (1 - i / 63)))
    grad = grad.resize((W, H))
    img = Image.composite(Image.new("RGB", (W, H), BG2), img, grad)
    db = ImageDraw.Draw(img)
    for x in range(0, W, 80):
        db.line([(x, 0), (x, H)], fill=(7, 20, 25), width=1)
    for y in range(0, H, 80):
        db.line([(0, y), (W, y)], fill=(7, 20, 25), width=1)

    content = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(content)
    draw_top_bar(d)
    draw_header(d)
    draw_left_column(d)
    draw_main_frame(d)
    gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    draw_gl(gd, value)
    shifted_gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shifted_gl.paste(gl, (25, -45))
    content = Image.alpha_composite(content, shifted_gl)
    rc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rc)
    draw_right_column(rd)
    shifted = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shifted.paste(rc, (44, 0))
    content = Image.alpha_composite(content, shifted)

    # car layer drawn in content space so it keeps the right size/position after layout
    car = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_schematic(d, car)
    draw_core_monitor(ImageDraw.Draw(car))
    content = Image.alpha_composite(content, car)

    d = ImageDraw.Draw(content)
    draw_bottom_row(d)

    # layout: content canvas -> screen texture (fitted to the reference, FIX 7)
    content = content.resize((LAYOUT["w"], LAYOUT["h"]), Image.LANCZOS)
    canvas = img.convert("RGBA")
    canvas.alpha_composite(content, (LAYOUT["x"], LAYOUT["y"]))
    img = canvas.convert("RGB")
    img = glow(img, bright=168, radius=2.6, amount=0.22)
    img = img.filter(ImageFilter.GaussianBlur(2.1))          # FIX_2/2: photographed-screen softness
    haze = Image.new("RGB", img.size, (26, 44, 40))
    img = Image.blend(img, haze, 0.05)                       # glass haze: lift blacks, low contrast
    return img


VALUES_N02 = {931: "07.2", 935: "07.3", 938: "07.4", 941: "07.5", 945: "07.6",
              949: "07.7", 952: "07.8", 957: "07.9", 961: "08.0", 966: "08.1",
              968: "08.2"}
VALUES_N03 = {1147: "08.7", 1152: "08.8", 1157: "08.9", 1161: "09.0", 1168: "09.1",
              1171: "09.2", 1177: "09.3", 1182: "09.4"}


def value_ranges(start, end, changes):
    keys = sorted(changes)
    out = []
    for i, f in enumerate(keys):
        a = max(start, f)
        b = min(end, (keys[i + 1] - 1) if i + 1 < len(keys) else end)
        if a <= b:
            out.append((a, b, changes[f]))
    return out


def tex_name(value):
    return "ui_" + value.replace(".", "")


def ensure_textures(outdir, force=False):
    os.makedirs(outdir, exist_ok=True)
    vals = sorted({v for m in (VALUES_N02, VALUES_N03) for v in m.values()})
    paths = {}
    for v in vals:
        p = os.path.join(outdir, tex_name(v) + ".png")
        if force or not os.path.exists(p):
            make_ui(v, seed=int(v.replace(".", ""))).save(p)
        paths[v] = p
    if force:
        make_ui("09.0", seed=90).save(os.path.join(outdir, "preview_090.png"))
    return paths


def make_window_texture(path):
    """Blown-out window: white-hot top, green-grey blurred landscape masses mid/lower, dark sill.
    Round 3: bigger, greener structures so the blur reads as a real out-of-focus outside view."""
    import random as _r
    w, h = 1024, 640
    img = Image.new("RGB", (w, h), (150, 168, 172))
    px = img.load()
    for y in range(h):
        t = y / (h - 1)
        top = (246, 249, 244)
        mid = (180, 194, 188)
        bot = (148, 160, 148)
        if t < 0.42:
            k = t / 0.42
            c = tuple(int(top[i] + (mid[i] - top[i]) * k) for i in range(3))
        else:
            k = (t - 0.42) / 0.58
            c = tuple(int(mid[i] + (bot[i] - mid[i]) * k) for i in range(3))
        for x in range(w):
            warm = max(0.0, 1.0 - x / (w * 0.6)) * max(0.0, (t - 0.6) / 0.4) * 16
            px[x, y] = (min(255, int(c[0] + warm)), int(c[1] + warm * 0.4), int(c[2]))
    # broad low-frequency mottling over the whole view (hazy clouds / land beyond)
    rnd0 = _r.Random(11)
    small = Image.new("L", (8, 5))
    sm = small.load()
    for yy in range(5):
        for xx in range(8):
            sm[xx, yy] = int(150 + 70 * rnd0.uniform(-1, 1))
    small = small.resize((w, h), Image.BICUBIC)
    mott = Image.merge("RGB", (small, small, small))
    img = Image.blend(img, ImageChops.multiply(img, mott), 0.55)
    # large soft landscape masses (treeline / far structures), upper right of the view
    d = ImageDraw.Draw(img, "RGBA")
    rnd = _r.Random(6)
    # broad dark land masses across the middle of the view
    for i in range(5):
        x0 = int(w * (0.02 + 0.9 * rnd.random()))
        y0 = int(h * (0.34 + 0.24 * rnd.random()))
        ww = int(w * (0.20 + 0.25 * rnd.random()))
        hh = int(h * (0.14 + 0.16 * rnd.random()))
        d.ellipse([x0, y0, x0 + ww, y0 + hh], fill=(52, 74, 60, 120))
    for i in range(7):
        x0 = int(w * (0.18 + 0.72 * rnd.random()))
        y0 = int(h * (0.30 + 0.34 * rnd.random()))
        ww = int(w * (0.10 + 0.20 * rnd.random()))
        hh = int(h * (0.12 + 0.20 * rnd.random()))
        shade = int(52 + 40 * rnd.random())
        d.ellipse([x0, y0, x0 + ww, y0 + hh], fill=(shade - 10, shade + 12, shade - 4, 135))
    # a couple of bright vertical gaps (sky through the structures)
    for i in range(2):
        x0 = int(w * (0.30 + 0.35 * i + 0.1 * rnd.random()))
        d.rectangle([x0, int(h * 0.28), x0 + int(w * 0.035), int(h * 0.62)],
                    fill=(222, 228, 218, 90))
    # nearer dark blurred shapes in the lower right
    for i in range(9):
        x0 = int(w * (0.55 + 0.42 * rnd.random()))
        y0 = int(h * (0.5 + 0.40 * rnd.random()))
        ww = int(w * (0.06 + 0.10 * rnd.random()))
        hh = int(h * (0.12 + 0.28 * rnd.random()))
        shade = int(38 + 50 * rnd.random())
        d.rectangle([x0, y0, x0 + ww, y0 + hh], fill=(shade, shade + 8, shade + 2, 140))
    for i in range(4):
        x0 = int(w * (0.45 + 0.5 * rnd.random()))
        y0 = int(h * (0.42 + 0.4 * rnd.random()))
        d.line([(x0, y0), (x0 + rnd.randint(-40, 80), y0 + rnd.randint(30, 140))],
               fill=(64, 74, 70, 110), width=rnd.randint(6, 14))
    img = img.filter(ImageFilter.GaussianBlur(13))
    img.save(path)
    return path


def make_plate_texture(path):
    """Warning plate for the wall: cream face, red hazard-striped border, dark red text."""
    w, h = 512, 300
    img = Image.new("RGB", (w, h), (58, 56, 44))
    d = ImageDraw.Draw(img)
    # hazard border: red/cream diagonal stripes between two margins
    m = 16
    d.rectangle([m, m, w - m, h - m], fill=(198, 190, 164))
    inner = [m + 34, m + 34, w - m - 34, h - m - 34]
    d.rectangle(inner, fill=(212, 204, 176))
    # diagonal stripes in the border band
    stripe = Image.new("RGB", (w, h), (198, 190, 164))
    sd = ImageDraw.Draw(stripe)
    for x in range(-h, w + h, 46):
        sd.polygon([(x, 0), (x + 23, 0), (x + 23 + h, h), (x + h, h)], fill=(126, 22, 18))
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.rectangle([m, m, w - m, h - m], fill=255)
    md.rectangle([m + 30, m + 30, w - m - 30, h - m - 30], fill=0)
    img.paste(stripe, (0, 0), mask)
    d.rectangle([m, m, w - m, h - m], outline=(96, 88, 70), width=3)
    d.rectangle([m + 30, m + 30, w - m - 30, h - m - 30], outline=(96, 88, 70), width=2)
    try:
        f1 = ImageFont.truetype(FONT, 52)
        f2 = ImageFont.truetype(FONT, 52)
        f1.set_variation_by_name("SemiBold Condensed")
        f2.set_variation_by_name("SemiBold Condensed")
    except Exception:
        f1 = f2 = ImageFont.load_default()
    d.text((w // 2, h // 2 - 42), "AFT PORT", font=f1, fill=(116, 24, 20), anchor="mm")
    d.text((w // 2, h // 2 + 32), "MV VALVE", font=f2, fill=(116, 24, 20), anchor="mm")
    img.save(path)
    return path


if __name__ == "__main__":
    out = os.path.join(ROOT, "shots", "n02_gload_a", "tex")
    paths = ensure_textures(out, force=True)
    make_window_texture(os.path.join(out, "window_bg.png"))
    make_plate_texture(os.path.join(out, "wall_plate.png"))
    print("wrote", len(paths), "textures to", out)
