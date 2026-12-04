"""Inspect rendered L8 samples on their original timeline and at both cuts.

Run from the project root: .venv/Scripts/python -B shots/l8_spine/review.py
Optional positional sections: cuts, preview, grade, rings.
"""
import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

SHOT = Path(__file__).resolve().parent
CMP = SHOT / "cmp"
FIRST, LAST = 2805, 2984
WIDTH, HEIGHT = 640, 282


def read(path):
    if not path.is_file():
        raise FileNotFoundError(path)
    image = cv.imread(str(path), cv.IMREAD_COLOR)
    if image is None:
        raise OSError(path)
    return image


def write(path, image):
    if not cv.imwrite(str(path), image, [cv.IMWRITE_JPEG_QUALITY, 93]):
        raise OSError(path)


def cell(image, text, width=WIDTH):
    height = round(width * 564 / 1280)
    scaled = cv.resize(image, (width, height), interpolation=cv.INTER_AREA)
    cell = cv.copyMakeBorder(scaled, 28, 0, 0, 0, cv.BORDER_CONSTANT, value=(25, 23, 22))
    cv.putText(cell, text, (8, 20), cv.FONT_HERSHEY_SIMPLEX, .54, (220, 228, 226), 1, cv.LINE_AA)
    return cell


def pair(shot, frame, quality):
    return read(shot / f"ref/{frame}.jpg"), read(shot / f"out/{quality}/{frame}.png")


def cuts():
    if not {FIRST, LAST}.issubset(rendered("final")):
        raise ValueError("Both endpoint finals must be rendered from the current scene")
    for (a, fa), (b, fb) in [
            ((SHOT.parent / "l7_dock_a7", FIRST-1), (SHOT, FIRST)),
            ((SHOT, LAST), (SHOT.parent / "l9_sweep", LAST+1))]:
        columns = []
        for shot, frame in ((a, fa), (b, fb)):
            ref, final = pair(shot, frame, "final")
            columns.append(np.vstack([cell(ref, f"Film   {shot.name}   {frame}", 960),
                                      cell(final, f"Blender final   {shot.name}   {frame}", 960)]))
        path = CMP / f"stitch_{fa}_{fb}.jpg"
        write(path, np.hstack(columns))
        print(path)


def rendered(quality):
    scene_time = (SHOT / "scene.blend").stat().st_mtime
    paths = [p for p in (SHOT / "out" / quality).glob("*.png")
             if p.stem.isdigit() and FIRST <= int(p.stem) <= LAST]
    stale = sorted(int(p.stem) for p in paths if p.stat().st_mtime < scene_time)
    if stale:
        print(f"Excluding {quality} frames predating the saved scene: {stale}")
    return sorted(int(p.stem) for p in paths if int(p.stem) not in stale)


def preview():
    frames = set(rendered("preview"))
    expected = [*range(FIRST, LAST + 1, 6), LAST]
    missing = sorted(set(expected) - frames)
    if missing:
        raise ValueError(f"Preview coverage still needs {missing}")
    for start in range(0, len(expected), 12):
        tiles = []
        for f in expected[start:start + 12]:
            ref, render = pair(SHOT, f, "preview")
            tiles.append(np.vstack([cell(ref, f"Film {f}", 400), cell(render, f"Preview {f}", 400)]))
        while len(tiles) % 4:
            tiles.append(np.zeros_like(tiles[0]))
        path = CMP / f"range_{expected[start]}_{expected[min(start + 11, len(expected) - 1)]}.jpg"
        write(path, np.vstack([np.hstack(tiles[i:i+4]) for i in range(0, len(tiles), 4)]))
        print(path)

    path = CMP / "spine_motion.mp4"
    encoder = cv.VideoWriter(str(path), cv.VideoWriter_fourcc(*"mp4v"), 30, (WIDTH*2, HEIGHT+28))
    if not encoder.isOpened():
        raise OSError("OpenCV MPEG-4 encoder unavailable")
    try:
        previous = None
        for f in range(FIRST, LAST + 1):
            if f in frames:
                ref, render = pair(SHOT, f, "preview")
                # Hold both sides together. Every change then occurs at its
                # source timestamp, including nonuniform extra spot checks.
                previous = np.hstack([cell(ref, f"Film   source frame {f}"),
                                      cell(render, f"Blender preview   source frame {f}")])
            encoder.write(previous)
    finally:
        encoder.release()
    cap = cv.VideoCapture(str(path))
    fps = cap.get(cv.CAP_PROP_FPS)
    n = 0
    while cap.grab():
        n += 1
    cap.release()
    if fps != 30 or n != LAST - FIRST + 1:
        raise ValueError(f"Unexpected clip timeline: {n} frames, {fps} fps")
    largest_gap = max(np.diff(sorted(frames)), default=1)
    print(f"{path}   {n} frames at {fps:g} fps, {len(frames)} rendered poses, "
          f"largest sample interval {largest_gap} source frames")


def luma(rgb):
    return rgb @ np.array([.2126, .7152, .0722], np.float32)


def grade():
    finals = rendered("final")
    if not finals:
        raise ValueError("No final renders")
    path = CMP / "tone_regions.csv"
    # Leave the bottom subtitle/watermark band and the cropped side borders
    # out of every measurement. The same pixel mask is applied to both sides.
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["frame", "film_Yprime_mask_8bit", "pixels", "source", "red", "green", "blue", "Yprime"])
        for f in finals:
            ref, render = pair(SHOT, f, "final")
            if ref.shape != render.shape:
                raise ValueError(f"Final resolution differs from source on {f}")
            ref, render = [im[4:480, 16:-16, ::-1].astype(np.float32) for im in (ref, render)]
            y = luma(ref)
            bands = [("0-10", y <= 10), ("10-50", (y > 10) & (y <= 50)), ("above50", y > 50)]
            for name, mask in bands:
                for label, image in (("film", ref), ("render", render)):
                    rgb = image[mask].mean(axis=0, dtype=np.float64)
                    writer.writerow([f, name, mask.sum(), label, *np.round(rgb, 2), round(luma(rgb), 2)])
    print(f"{path}   {len(finals)} final frames; RGB and Rec.709 luma in display code values")


def rings():
    """Measure when the upper rear chord crosses the image midline at x=356."""
    from scipy.ndimage import gaussian_filter1d

    # Broad search windows follow the two distinct physical rear arcs; x=356
    # avoids the moving guide shoe that hides the near arc around x=400.
    ranges = {
        "outer": {2840:100, 2842:134, 2844:190, 2846:245, 2848:292, 2850:357},
        "inner": {2855:65, 2857:105, 2859:165, 2861:220, 2863:270, 2865:332, 2867:370},
    }
    records, bands = [], []
    available = set(rendered("preview"))
    frame_range = range(2838, 2869)
    if not set(frame_range).issubset(available):
        raise ValueError("Both ring passes require current previews for 2838 through 2868")
    panel_width = len(frame_range) * 18
    for source, label in enumerate(("film", "preview")):
        panel = np.zeros((609, panel_width + 38, 3), np.uint8)
        cv.putText(panel, f"{label}   rear ring edge at x=356", (38, 19), cv.FONT_HERSHEY_SIMPLEX,
                   .53, (228, 230, 216), 1, cv.LINE_AA)
        for i, f in enumerate(frame_range):
            im = cv.resize(pair(SHOT, f, "preview")[source], (1280, 564))
            strip = im[:, 346:367]
            x = 38 + i * 18
            panel[44:608, x:x+18] = strip.mean(axis=1)[:, None]
            if f % 4 == 0:
                cv.putText(panel, str(f), (x, 39), 0, .40, (185, 200, 201), 1, cv.LINE_AA)
            for name, centers in ranges.items():
                if not min(centers) <= f <= max(centers):
                    continue
                cy = round(np.interp(f, list(centers), list(centers.values())))
                profile = cv.cvtColor(strip, cv.COLOR_BGR2GRAY).mean(axis=1)
                gradient = np.gradient(gaussian_filter1d(profile, 2.))
                lo, hi = max(cy - 40, 0), min(cy + 41, 564)
                y = lo + int(np.argmax(gradient[lo:hi]))
                records.append((name, f, label, y))
                cv.circle(panel, (x+9, 44+y), 3, (34, 194, 223), 1, cv.LINE_AA)
        for y in (0, 141, 282, 423, 563):
            cv.putText(panel, str(y), (2, min(606, max(53, 47+y))), 0, .4, (183, 197, 197), 1)
        bands.append(panel)
    write(CMP / "ring_timing.jpg", np.hstack(bands))
    with (CMP / "ring_timing.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["ring", "frame", "film_edge_y", "preview_edge_y", "difference_px"])
        for name, centers in ranges.items():
            pairs = {}
            for kind, frame, label, y in records:
                if kind == name:
                    pairs.setdefault(frame, {})[label] = y
            for f, pos in pairs.items():
                writer.writerow([name, f, pos["film"], pos["preview"], pos["preview"] - pos["film"]])
            crossing = []
            for label in ("film", "preview"):
                f = next(f for f in sorted(pairs) if pairs[f][label] >= 282)
                ya, yb = pairs[f-1][label], pairs[f][label]
                crossing.append(f - 1 + (282 - ya) / (yb - ya))
            error = [abs(p["film"] - p["preview"]) for p in pairs.values()]
            print(f"{name}: y=282 crossing film/render {crossing[0]:.2f}/{crossing[1]:.2f}, "
                  f"median/max edge difference {np.median(error):.1f}/{max(error):d} px")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sections", nargs="*", help="cuts preview grade (default: all)")
    args = parser.parse_args()
    CMP.mkdir(exist_ok=True)
    sections = dict(cuts=cuts, preview=preview, grade=grade, rings=rings)
    for name in args.sections or sections:
        sections[name]()
