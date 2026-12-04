"""Material table. name -> base colour (linear RGB 0..1), metallic, roughness.

The material of a piece is the text after the last "__" in its name.  `body` is the only colour that differs
between Yellow Ressha and Pink Ressha, so a recolour is a one-line change (see BODY_COLOURS).
"""
from cad import params

BODY_COLOURS = {"yellow": (0.84, 0.66, 0.022), "pink": (0.67, 0.085, 0.255)}

MATERIALS = {
    "body":        {"color": BODY_COLOURS[params.VARIANT], "metallic": 0.0, "roughness": 0.30},
    "grey":        {"color": (0.160, 0.163, 0.172), "metallic": 0.0, "roughness": 0.42},   # window band
    "grey_pebble": {"color": (0.205, 0.208, 0.215), "metallic": 0.0, "roughness": 0.62},   # pebbled window pads
    "white":       {"color": (0.80, 0.80, 0.77), "metallic": 0.0, "roughness": 0.36},      # body stripe
    "black":       {"color": (0.012, 0.012, 0.014), "metallic": 0.0, "roughness": 0.28},   # underframe, bogies
    "glass":       {"color": (0.004, 0.004, 0.006), "metallic": 0.3, "roughness": 0.06},   # windscreen
    "lamp":        {"color": (0.55, 0.22, 0.03), "metallic": 0.1, "roughness": 0.18},      # headlight lens
    "grey_joint":  {"color": (0.26, 0.27, 0.285), "metallic": 0.0, "roughness": 0.40},     # shoulder, bellows
    "grey_light":  {"color": (0.48, 0.49, 0.50), "metallic": 0.15, "roughness": 0.38},     # pantograph
    "pin":         {"color": (0.55, 0.56, 0.58), "metallic": 0.9, "roughness": 0.30},      # steel pins, screw heads
}
