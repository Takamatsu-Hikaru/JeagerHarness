"""Align the original score track to the reference clip and lay it under our cut.

usage:
  .venv/Scripts/python tools/bgm_align.py analyse audio/<track>.flac      # -> audio/align.json + audio/align.png
  .venv/Scripts/python tools/bgm_align.py build                            # -> audio/bgm_aligned.wav (clip length)
  .venv/Scripts/python tools/bgm_align.py mux build/final/ours_graded.mp4 [more.mp4 ...]   # -> *_bgm.mp4

How it works: the reference clip's soundtrack = this score (possibly edited: different start, internal cuts)
+ dialogue + effects. Both signals are turned into log-frequency band-energy features (25 ms hop). For every
6 s window of the clip (2 s step) we search the best matching position in the score by normalised
cross-correlation; windows whose best score is clear form segments with a constant offset (score_time -
clip_time). Edits in the film's music show up as offset jumps. `build` renders the score along those segments
with 60 ms crossfades at the jumps; gaps without a confident match are left silent and listed. The clip's own
audio (with dialogue) is used only for alignment and never ends up in the output.
Needs an ffmpeg executable (PATH or env FFMPEG).
"""
import json, os, shutil, subprocess, sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import stft

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUD = os.path.join(ROOT, "audio")
REF = os.path.join(ROOT, "ref", "source.mp4")
SR = 22050
HOP = 0.025
WIN_S, STEP_S, MIN_SCORE = 6.0, 2.0, 8.0   # MIN_SCORE: robust z of the correlation peak


def ffmpeg():
    f = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not f:
        sys.exit("[bgm] no ffmpeg executable found (install it, or set FFMPEG=<path to ffmpeg.exe>)")
    return f


def decode(src, dst, sr=SR, ch=1):
    subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", src, "-vn", "-ac", str(ch), "-ar", str(sr),
                    "-c:a", "pcm_s16le", dst], check=True)
    r, x = wavfile.read(dst)
    return x.astype(np.float32) / 32768.0


def features(x):
    n = int(SR * 0.093)
    f, t, Z = stft(x, SR, nperseg=n, noverlap=n - int(SR * HOP), boundary=None)
    P = np.abs(Z) ** 2
    edges = np.geomspace(80, 8000, 49)
    B = np.stack([P[(f >= a) & (f < b)].sum(0) for a, b in zip(edges[:-1], edges[1:])], 1)
    L = np.log1p(B * 1e4)
    L = L - L.mean(1, keepdims=True)                       # remove loudness per frame
    L /= (np.linalg.norm(L, axis=1, keepdims=True) + 1e-9)
    return L                                               # frames x 48


def ncc_best(win, F):
    """best normalised correlation position of window `win` (w x d) inside F (N x d)."""
    w = len(win)
    a = (win - win.mean()) / (win.std() + 1e-9)
    best, pos = -1.0, 0
    # correlation over time via sum over band dims of 1-D correlations
    s = np.zeros(len(F) - w + 1)
    for d in range(F.shape[1]):
        s += np.correlate(F[:, d], a[:, d], mode="valid")
    # local std normalisation of F windows
    c1 = np.cumsum(np.concatenate([[0], (F ** 2).sum(1)]))
    c0 = np.cumsum(np.concatenate([[0], F.sum(1)]))
    n = w * F.shape[1]
    m = (c0[w:] - c0[:-w]) / n
    v = (c1[w:] - c1[:-w]) / n - m ** 2
    sc = s / (n * np.sqrt(np.maximum(v, 1e-12)))
    i = int(np.argmax(sc))
    # confidence = how far the peak stands above the rest of the correlation curve (robust z-score)
    med = np.median(sc); mad = np.median(np.abs(sc - med)) * 1.4826 + 1e-9
    return float((sc[i] - med) / mad), i


def analyse(track):
    os.makedirs(AUD, exist_ok=True)
    xr = decode(REF, os.path.join(AUD, "_ref_mono.wav"))
    xt = decode(track, os.path.join(AUD, "_track_mono.wav"))
    Fr, Ft = features(xr), features(xt)
    w, st = int(WIN_S / HOP), int(STEP_S / HOP)
    rows = []
    for i in range(0, len(Fr) - w, st):
        sc, j = ncc_best(Fr[i:i + w], Ft)
        rows.append({"clip_t": round(i * HOP, 3), "track_t": round(j * HOP, 3),
                     "offset": round((j - i) * HOP, 3), "score": round(sc, 3)})
    # segments: consecutive confident windows with offsets within 0.15 s
    segs = []
    for r in rows:
        if r["score"] < MIN_SCORE:
            continue
        if segs and abs(r["offset"] - segs[-1]["offset"]) < 0.15 and r["clip_t"] - segs[-1]["clip_end"] <= STEP_S + 0.01:
            segs[-1]["clip_end"] = r["clip_t"] + WIN_S
            segs[-1]["offsets"].append(r["offset"])
        else:
            segs.append({"clip_start": r["clip_t"], "clip_end": r["clip_t"] + WIN_S, "offset": r["offset"], "offsets": [r["offset"]]})
    for s in segs:
        s["offset"] = float(np.median(s["offsets"])); del s["offsets"]
    out = {"track": os.path.abspath(track), "clip_len": round(len(xr) / SR, 3), "track_len": round(len(xt) / SR, 3),
           "windows": rows, "segments": segs}
    json.dump(out, open(os.path.join(AUD, "align.json"), "w"), indent=1)
    print(f"[bgm] clip {out['clip_len']} s, track {out['track_len']} s, {len(segs)} segments:")
    for s in segs:
        print(f"   clip {s['clip_start']:6.1f}-{s['clip_end']:6.1f} s  <- track from {s['clip_start'] + s['offset']:6.1f} s (offset {s['offset']:+.2f})")
    low = [r for r in rows if r["score"] < MIN_SCORE]
    print(f"[bgm] {len(low)} of {len(rows)} windows below confidence {MIN_SCORE} (dialogue/effects or music not from this track)")
    try:
        import cv2
        H, W = 300, 1100
        im = np.full((H, W, 3), 25, np.uint8)
        L = out["clip_len"]
        for r in rows:
            x = int(r["clip_t"] / L * (W - 20)) + 10
            y = int(H - 20 - (r["track_t"] / max(out["track_len"], 1)) * (H - 40))
            col = (0, 220, 255) if r["score"] >= MIN_SCORE else (90, 90, 90)
            cv2.circle(im, (x, y), 3, col, -1)
        cv2.putText(im, "x: clip time   y: track time   yellow = confident match", (10, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (230, 230, 230), 1)
        cv2.imwrite(os.path.join(AUD, "align.png"), im)
    except Exception as e:
        print("[bgm] plot skipped:", e)


def build():
    A = json.load(open(os.path.join(AUD, "align.json")))
    sr = 48000
    xt = decode(A["track"], os.path.join(AUD, "_track_st48.wav"), sr=sr, ch=2)
    n = int(A["clip_len"] * sr)
    y = np.zeros((n, 2), np.float32)
    fade = int(0.06 * sr)
    segs = A["segments"]
    for k, s in enumerate(segs):
        a = s["clip_start"] if k == 0 else max(s["clip_start"], (segs[k - 1]["clip_end"] + s["clip_start"]) / 2)
        b = s["clip_end"] if k == len(segs) - 1 else min(s["clip_end"], (s["clip_end"] + segs[k + 1]["clip_start"]) / 2)
        if k == len(segs) - 1:
            b = max(b, min(A["clip_len"], A["track_len"] - s["offset"]))   # let the last segment run on
        i0, i1 = int(a * sr), min(n, int(b * sr))
        j0 = int((a + s["offset"]) * sr)
        if j0 < 0:
            i0 -= j0; j0 = 0
        seg = xt[j0:j0 + (i1 - i0)]
        i1 = i0 + len(seg)
        env = np.ones(len(seg), np.float32)
        if k > 0: env[:fade] = np.linspace(0, 1, min(fade, len(seg)))
        if k < len(segs) - 1: env[-fade:] = np.linspace(1, 0, min(fade, len(seg)))
        y[i0:i1] += seg * env[:, None]
    y = np.clip(y, -1, 1)
    p = os.path.join(AUD, "bgm_aligned.wav")
    wavfile.write(p, sr, (y * 32767).astype(np.int16))
    covered = sum(s["clip_end"] - s["clip_start"] for s in segs)
    print(f"[bgm] wrote {p} ({A['clip_len']} s); matched segments cover ~{covered:.0f} s of the clip")


def mux(videos):
    a = os.path.join(AUD, "bgm_aligned.wav")
    for v in videos:
        o = os.path.splitext(v)[0] + "_bgm.mp4"
        subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", v, "-i", a, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", o], check=True)
        print("[bgm] ->", o)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "analyse":
        analyse(sys.argv[2])
    elif cmd == "build":
        build()
    elif cmd == "mux":
        mux(sys.argv[2:])
    else:
        sys.exit(__doc__)
