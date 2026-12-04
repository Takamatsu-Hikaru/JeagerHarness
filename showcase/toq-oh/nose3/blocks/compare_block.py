"""Side-by-side of the n03 photo and the block's side render, over the same length range.
usage: python nose3/blocks/compare_block.py <side.png> <from %> <to %> <out.jpg>
n03 reading (2026-12-02): 0 % (seam arc at window-mid height) at x 285, nose length 915 px, crown y 892, bottom y 1440."""
import sys
from PIL import Image, ImageDraw, ImageFont
side, a, b, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
ph = Image.open("D:/Craft/projects/toq-oh/references/photos/bg_n03_green_f_nose_right_b.jpg").convert("RGB")
x0, x1 = 285 + a / 100 * 915, 285 + b / 100 * 915
p = ph.crop((int(x0), 892, int(x1), 1440)).resize((int(1000 * (x1 - x0) / 548), 1000))
r = Image.open(side).convert("RGB").resize(p.size)
o = Image.new("RGB", (p.width * 2 + 10, 1040), (25, 25, 25)); d = ImageDraw.Draw(o); f = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 24)
for i, (im, s) in enumerate([(p, f"照片 n03：{a:g}%…{b:g}%"), (r, "模型侧面")]):
    o.paste(im, (i * (p.width + 10), 40)); d.text((i * (p.width + 10) + 8, 6), s, fill=(240, 240, 240), font=f)
o.save(out, quality=92); print(out)
