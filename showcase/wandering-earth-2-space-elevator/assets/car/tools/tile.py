"""reference | render side by side (+ a 50% blend strip) -> preview/match_<f>.jpg"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageChops
H = Path(__file__).resolve().parents[1]
for f in [int(x) for x in sys.argv[1].split(",")]:
    ref = Image.open(H/f"ref/{f:04d}.jpg").convert("RGB")
    ren = Image.open(H/f"preview/render_{f:04d}.png").convert("RGB").resize(ref.size)
    W, Hh = ref.size
    out = Image.new("RGB", (W*2, Hh*2), (0, 0, 0))
    out.paste(ref, (0, 0)); out.paste(ren, (W, 0))
    out.paste(Image.blend(ref, ren, 0.5), (0, Hh))
    e = ImageChops.difference(ref.convert("L"), ren.convert("L")).convert("RGB"); out.paste(e, (W, Hh))
    d = ImageDraw.Draw(out)
    for t, xy in ((f"ref {f}", (8, 6)), ("render", (W+8, 6)), ("50% blend", (8, Hh+6)), ("abs diff", (W+8, Hh+6))):
        d.text(xy, t, fill=(255, 80, 80))
    out.save(H/f"preview/match_{f:04d}.jpg", quality=88)
    print("wrote", H/f"preview/match_{f:04d}.jpg")
