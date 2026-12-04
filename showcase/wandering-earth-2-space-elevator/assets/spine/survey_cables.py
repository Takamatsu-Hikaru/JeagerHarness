"""Survey the axial ridge positions, breadths, and fanning angle on the reference.

This returns one-dimensional, labelled rail measurements. The asset builds its
own fluted and cylindrical sections and shades them under the station lights.
"""
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d, percentile_filter
from scipy.optimize import linear_sum_assignment
from scipy.signal import find_peaks, peak_widths

HERE = Path(__file__).resolve().parent
SHOT = HERE.parents[1] / "shots/l8_spine"
SAMPLE_ROWS = np.arange(8, 545, 4, dtype=np.float32)
X = np.arange(1280, dtype=np.float32)
DETECT = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD)


def fan(image, previous):
    enhanced = cv2.LUT(image, np.uint8(np.sqrt(np.arange(256) / 255) * 255))
    segments = DETECT.detect(enhanced[:540])[0].reshape(-1, 4)
    dx, dy = segments[:, 2] - segments[:, 0], segments[:, 3] - segments[:, 1]
    good = (abs(dy) > 48) & (abs(dx) < 0.33 * abs(dy))
    slopes = dx[good] / dy[good]
    center_x = segments[good, 0] + (282 - segments[good, 1]) * slopes
    norm_x = (center_x - 640) / 640
    weights = np.minimum(abs(dy[good]), 240)
    # Both edges of long, unbroken cables vote for a common vanishing point.
    rng = np.random.default_rng(11)
    candidates = [previous]
    if len(slopes) > 2:
        for i, j in rng.integers(0, len(slopes), (240, 2)):
            if abs(norm_x[i] - norm_x[j]) > 0.32:
                a = (slopes[i] - slopes[j]) / (norm_x[i] - norm_x[j])
                candidates.append((a, slopes[i] - a * norm_x[i]))
    a, b = max(candidates, key=lambda ab: weights[abs(slopes - ab[0]*norm_x-ab[1]) < 0.004].sum())
    mask = abs(slopes - a*norm_x-b) < 0.008
    if mask.sum() >= 4 and np.ptp(norm_x[mask]) > 0.3:
        a, b = np.polyfit(norm_x[mask], slopes[mask], 1, w=np.sqrt(weights[mask]))
    return float(a), float(b)


def measure(image, params):
    a, b = params
    slope = a * (X - 640) / 640 + b
    u = X[None, :] + (SAMPLE_ROWS[:, None] - 282) * slope[None, :]
    v = np.broadcast_to(SAMPLE_ROWS[:, None], u.shape).copy()
    rect = cv2.remap(image, u, v, cv2.INTER_LINEAR).astype(float)
    # A rod persists across long runs of picture rows. Horizontal hardware
    # only crosses a short run. Compare the ridge to the adjacent dark lane.
    base = percentile_filter(rect, percentile=20, size=(1, 41))
    relief = np.maximum(rect-base, 0)
    score = 0.6*np.percentile(relief, 50, axis=0)+0.4*np.percentile(relief, 70, axis=0)
    score = gaussian_filter1d(score, .78)
    peaks, prop = find_peaks(score, prominence=3.4, distance=4)
    widths = peak_widths(score, peaks, rel_height=.65)[0]
    out = []
    for i, w, prom in zip(peaks, widths, prop["prominences"]):
        if i < 5 or i > 1274 or w > 28 or score[i] < 5:
            continue
        if np.mean(relief[:, i] > max(4, prom*.28)) < .38:
            continue
        out.append((i, slope[i], np.clip(w*1.4, 1.25, 28), min(score[i], 120)))
    return np.array(out, dtype=float).reshape(-1, 4)


def survey():
    tracks, previous = [], (-.09, 0.)
    for frame in range(2805, 2985):
        im = cv2.imread(str(SHOT / "ref" / f"{frame}.jpg"), cv2.IMREAD_GRAYSCALE)
        previous = fan(im, previous)
        rods = measure(im, previous)
        active = [t for t in tracks if frame-t[-1][0] <= 3]
        used = set()
        if active and len(rods):
            cost = np.empty((len(active), len(rods)))
            for i,t in enumerate(active):
                last = t[-1]
                age = frame-last[0]
                speed = (last[1]-t[-2][1])/(last[0]-t[-2][0]) if len(t)>1 else 0
                delta = abs(rods[:,0] - last[1] - speed*age)
                cost[i] = delta + 3*abs(np.log(rods[:,2]/last[3])) + .08*abs(rods[:,3]-last[4]) + 2*(age-1)
            ii,jj = linear_sum_assignment(np.minimum(cost, 21))
            for i,j in zip(ii,jj):
                if cost[i,j]<19:
                    active[i].append([frame, *rods[j]])
                    used.add(j)
        for j,r in enumerate(rods):
            if j not in used:
                tracks.append([[frame,*r]])
    result = []
    for t in tracks:
        if len(t) < 5:
            continue
        raw = np.asarray(t)
        fs = np.arange(t[0][0], t[-1][0]+1)
        attrs = [gaussian_filter1d(np.interp(fs,raw[:,0],raw[:,i]),s,mode="nearest")
                 for i,s in enumerate((0,.58,.55,1.3,2.2)) if i]
        result.append(np.round(np.column_stack((fs,*attrs)),4).tolist())
    (HERE/"cable_survey.json").write_text(json.dumps(result,separators=(",",":")))
    print(len(result), "persistent ridges;", sum(map(len,result)), "frame measurements")
    return result


if __name__ == "__main__":
    cv2.setNumThreads(2)
    survey()
