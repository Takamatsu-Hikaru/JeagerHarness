"""Contact sheet of reference frames for l3_ring2 (analysis only)."""
import sys, os
from PIL import Image, ImageDraw

REF = r"D:\Craft\projects\shot-replica\shots\l3_ring2\ref"
OUT = r"D:\Craft\projects\shot-replica\shots\l3_ring2\ref_sheet.jpg"

def sheet(frames, cols, tw, out, labels=True):
    n = len(frames)
    th = int(tw * 564 / 1280)
    rows = (n + cols - 1) // cols
    pad = 2
    img = Image.new("RGB", (cols * (tw + pad), rows * (th + pad)), (40, 40, 40))
    d = ImageDraw.Draw(img)
    for i, f in enumerate(frames):
        p = os.path.join(REF, f"{f:04d}.jpg")
        im = Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)
        x = (i % cols) * (tw + pad); y = (i // cols) * (th + pad)
        img.paste(im, (x, y))
        if labels:
            d.text((x + 4, y + 2), str(f), fill=(255, 255, 0))
    img.save(out, quality=90)
    print(out, img.size)

if __name__ == "__main__":
    frames = list(range(1980, 2130, 5))
    sheet(frames, 6, 384, OUT)
