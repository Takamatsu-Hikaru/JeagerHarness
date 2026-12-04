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
