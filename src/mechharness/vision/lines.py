"""Unified 2D line sheet format, legacy loaders, and visualiser.

Unified JSON schema (pixel coordinates, origin top-left)::

    {
        "photo": "path/to/photo.jpg",
        "crop": [x0, y0, x1, y1],          # optional
        "lines": [
            {"id": "sil_top", "kind": "silhouette", "pts": [[x, y], ...], "closed": false},
            {"id": "bolt_1",  "kind": "hole", "circle": [x, y, r], "closed": true}
        ]
    }

Fixed ``kind`` vocabulary:
  silhouette, part, step_up, step_down, groove, crease, paint, frame, hole, intersection
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

KINDS: tuple[str, ...] = (
    "silhouette",
    "part",
    "step_up",
    "step_down",
    "groove",
    "crease",
    "paint",
    "frame",
    "hole",
    "intersection",
)

KIND_ALIASES: dict[str, str] = {
    "colour": "paint",
    "color": "paint",
    "fold": "crease",
    "seam": "part",
    "step": "step_up",
}

KIND_COLORS: dict[str, tuple[int, int, int]] = {
    "silhouette": (255, 255, 255),
    "part": (255, 220, 0),
    "step_up": (255, 110, 20),
    "step_down": (80, 160, 255),
    "groove": (235, 45, 45),
    "crease": (255, 165, 0),
    "paint": (0, 220, 255),
    "frame": (230, 0, 230),
    "hole": (50, 225, 70),
    "intersection": (170, 110, 255),
}

KIND_COLORS_ON_WHITE: dict[str, tuple[int, int, int]] = {
    "silhouette": (15, 15, 15),
    "part": (195, 145, 0),
    "step_up": (215, 80, 0),
    "step_down": (20, 100, 210),
    "groove": (200, 25, 25),
    "crease": (205, 115, 0),
    "paint": (0, 155, 185),
    "frame": (175, 0, 175),
    "hole": (25, 155, 45),
    "intersection": (115, 60, 200),
}


def normalize_kind(kind: str) -> str:
    """Validate and map legacy kind names to the fixed vocabulary."""
    if not isinstance(kind, str) or not kind.strip():
        raise ValueError(f"Line kind must be a non-empty string, got {kind!r}")
    key = kind.strip().lower()
    mapped = KIND_ALIASES.get(key, key)
    if mapped not in KIND_COLORS:
        raise ValueError(f"Unknown line kind {kind!r}; expected one of {KINDS}")
    return mapped


def _normalize_item(item: dict[str, Any], default_id: str) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ValueError(f"Each line entry must be a dict, got {type(item).__name__}")
    line_id = str(item.get("id") or default_id)
    kind = normalize_kind(item.get("kind", ""))
    has_circle = "circle" in item and item["circle"] is not None
    has_pts = "pts" in item and item["pts"] is not None
    if has_circle == has_pts:
        raise ValueError(f"Line {line_id!r} must define exactly one of 'pts' or 'circle'")
    if has_circle:
        c = item["circle"]
        if not (isinstance(c, (list, tuple)) and len(c) == 3):
            raise ValueError(f"Line {line_id!r} 'circle' must be [x, y, r], got {c!r}")
        x, y, r = float(c[0]), float(c[1]), float(c[2])
        if r <= 0:
            raise ValueError(f"Line {line_id!r} circle radius must be > 0, got {r}")
        return {"id": line_id, "kind": kind, "circle": [x, y, r], "closed": True}
    pts = item["pts"]
    if not isinstance(pts, (list, tuple)) or len(pts) < 2:
        raise ValueError(f"Line {line_id!r} 'pts' must have at least 2 [x, y] points")
    clean_pts: list[list[float]] = []
    for p in pts:
        if not (isinstance(p, (list, tuple)) and len(p) == 2):
            raise ValueError(f"Line {line_id!r} point must be [x, y], got {p!r}")
        clean_pts.append([float(p[0]), float(p[1])])
    return {
        "id": line_id,
        "kind": kind,
        "pts": clean_pts,
        "closed": bool(item.get("closed", False)),
    }


def normalize(data: dict[str, Any], *, frame: int | str | None = None) -> dict[str, Any]:
    """Convert unified, legacy lineart, or legacy sr LINES.json dict into unified format."""
    if not isinstance(data, dict):
        raise ValueError(f"Line document must be a JSON object, got {type(data).__name__}")

    # Legacy shot-replica LINES.json format: {"frames": {"2740": {"anchors": ..., "lines": {id: {kind, pts}}}}}
    if "frames" in data and isinstance(data["frames"], dict):
        frames = data["frames"]
        if not frames:
            raise ValueError("LINES.json has an empty 'frames' object")
        frame_map: dict[int, dict[str, Any]] = {}
        for k, v in frames.items():
            try:
                fi = int(k)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Frame key {k!r} is not an integer") from exc
            frame_map[fi] = v
        chosen = sorted(frame_map)[0] if frame is None else int(frame)
        if chosen not in frame_map:
            raise ValueError(f"Frame {chosen} not found in LINES.json (available: {sorted(frame_map)})")
        entry = frame_map[chosen] or {}
        raw_lines = entry.get("lines") or {}
        if not isinstance(raw_lines, dict):
            raise ValueError(f"Frame {chosen} 'lines' must be a dict")
        converted = []
        for lid, ln in raw_lines.items():
            if not isinstance(ln, dict):
                raise ValueError(f"Frame {chosen} line {lid!r} must be a dict")
            item = dict(ln)
            item.setdefault("id", str(lid))
            converted.append(_normalize_item(item, str(lid)))
        out: dict[str, Any] = {
            "photo": str(data.get("photo", "")),
            "lines": converted,
            "frame": chosen,
        }
        if "shot" in data:
            out["shot"] = data["shot"]
        if entry.get("anchors"):
            out["anchors"] = {
                str(k): [float(xy[0]), float(xy[1])]
                for k, xy in entry["anchors"].items()
            }
        return out

    # Unified or legacy lineart format
    raw_lines = data.get("lines")
    if isinstance(raw_lines, dict):
        # Also tolerate dict-keyed lines (e.g., toq_nose_v2/trace style)
        items = []
        for lid, ln in raw_lines.items():
            item = dict(ln)
            item.setdefault("id", str(lid))
            items.append(_normalize_item(item, str(lid)))
    elif isinstance(raw_lines, list):
        items = [_normalize_item(it, f"line_{i}") for i, it in enumerate(raw_lines)]
    else:
        raise ValueError("Line document must contain 'lines' (list or dict) or 'frames'")

    out = {
        "photo": str(data.get("photo") or data.get("image") or ""),
        "lines": items,
    }
    if "crop" in data and data["crop"] is not None:
        crop = data["crop"]
        if not (isinstance(crop, (list, tuple)) and len(crop) == 4):
            raise ValueError(f"'crop' must be [x0, y0, x1, y1], got {crop!r}")
        out["crop"] = [int(round(v)) for v in crop]
    if "anchors" in data and isinstance(data["anchors"], dict):
        out["anchors"] = {str(k): [float(xy[0]), float(xy[1])] for k, xy in data["anchors"].items()}
    return out


def load(path: str | Path, *, frame: int | str | None = None) -> dict[str, Any]:
    """Load a line file (unified or legacy lineart / sr LINES.json) and validate it."""
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    return normalize(data, frame=frame)


def save(doc: dict[str, Any], path: str | Path) -> Path:
    """Validate and save a unified line document to JSON."""
    clean = normalize(doc)
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(clean, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def _open_image(photo: str | Path | Image.Image | np.ndarray) -> Image.Image:
    if isinstance(photo, Image.Image):
        return photo.convert("RGB")
    if isinstance(photo, np.ndarray):
        arr = np.clip(photo, 0, 255).astype(np.uint8)
        return Image.fromarray(arr).convert("RGB")
    return Image.open(photo).convert("RGB")


def draw(
    lines: dict[str, Any] | str | Path,
    photo: str | Path | Image.Image | np.ndarray | None,
    out: str | Path,
    *,
    frame: int | str | None = None,
    zoom: float = 1.0,
    show_labels: bool = True,
) -> Path:
    """Draw lines overlaid on the photo (left) and alone on white (right) with a kind legend.

    Args:
        lines: Unified/legacy line document dict or path to JSON file.
        photo: Photo path, PIL Image, numpy RGB array, or None (uses ``doc['photo']``).
        out: Output image path (JPG/PNG).
        frame: Optional frame key when loading an sr LINES.json file.
        zoom: Display scale factor (> 0).
        show_labels: Draw line IDs near line midpoints.
    """
    doc = load(lines, frame=frame) if isinstance(lines, (str, Path)) else normalize(lines, frame=frame)
    src_photo = photo if photo is not None else doc.get("photo")
    if not src_photo:
        raise ValueError("A photo path/image must be provided when line doc has no 'photo'")
    img = _open_image(src_photo)

    if "crop" in doc:
        x0, y0, x1, y1 = doc["crop"]
        img = img.crop((x0, y0, x1, y1))
    else:
        x0, y0 = 0, 0

    zoom = float(zoom)
    if zoom <= 0:
        raise ValueError(f"zoom must be > 0, got {zoom}")
    size = (max(1, int(round(img.width * zoom))), max(1, int(round(img.height * zoom))))
    over = img.resize(size, Image.Resampling.LANCZOS) if size != img.size else img.copy()
    # Lightly dim the photo so coloured lines read clearly
    over = Image.fromarray((np.asarray(over, dtype=np.float32) * 0.80).astype(np.uint8))
    alone = Image.new("RGB", size, (255, 255, 255))

    for canvas, on_white in ((over, False), (alone, True)):
        d = ImageDraw.Draw(canvas)
        palette = KIND_COLORS_ON_WHITE if on_white else KIND_COLORS
        for item in doc["lines"]:
            col = palette[item["kind"]]
            width = 3 if item["kind"] in ("silhouette", "part") else 2
            if "circle" in item:
                cx, cy, r = item["circle"]
                box = [
                    (cx - r - x0) * zoom,
                    (cy - r - y0) * zoom,
                    (cx + r - x0) * zoom,
                    (cy + r - y0) * zoom,
                ]
                d.ellipse(box, outline=col, width=width)
                lx, ly = (cx + r - x0) * zoom + 3, (cy - y0) * zoom
            else:
                pts = [((x - x0) * zoom, (y - y0) * zoom) for x, y in item["pts"]]
                if item.get("closed") and len(pts) >= 2:
                    pts = pts + [pts[0]]
                d.line(pts, fill=col, width=width)
                lx, ly = pts[len(pts) // 2]
                lx += 4
            if show_labels:
                lx = max(2, min(size[0] - 40, lx))
                ly = max(2, min(size[1] - 14, ly))
                d.text((lx, ly), item["id"], fill=col)

    # Legend bar along the bottom showing all fixed kinds
    gap = 8
    legend_h = 34
    sheet_w = size[0] * 2 + gap
    sheet_h = size[1] + legend_h
    sheet = Image.new("RGB", (sheet_w, sheet_h), (245, 245, 245))
    sheet.paste(over, (0, 0))
    sheet.paste(alone, (size[0] + gap, 0))

    d = ImageDraw.Draw(sheet)
    d.rectangle([0, size[1], sheet_w, sheet_h], fill=(28, 28, 32))
    used = {item["kind"] for item in doc["lines"]}
    legend_kinds = [k for k in KINDS if k in used] if used else list(KINDS)
    # Show all fixed kinds so the colour key is always self-contained
    legend_kinds = list(KINDS)
    x = 10
    y = size[1] + 10
    for kind in legend_kinds:
        col = KIND_COLORS[kind]
        d.rectangle([x, y + 2, x + 14, y + 12], fill=col)
        label = kind + ("*" if kind in used else "")
        d.text((x + 18, y), label, fill=(240, 240, 240))
        x += 26 + len(label) * 7
        if x > sheet_w - 80:
            break

    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    save_kwargs: dict[str, Any] = {}
    if out_path.suffix.lower() in (".jpg", ".jpeg"):
        save_kwargs["quality"] = 92
    sheet.save(out_path, **save_kwargs)
    return out_path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mechharness.vision lines", description="Unified 2D line sheet tool")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_draw = sub.add_parser("draw", help="Render lines over photo (left) and on white (right) with legend")
    p_draw.add_argument("lines_json")
    p_draw.add_argument("photo")
    p_draw.add_argument("out")
    p_draw.add_argument("--frame", type=int, default=None)
    p_draw.add_argument("--zoom", type=float, default=1.0)
    p_draw.add_argument("--no-labels", action="store_true")

    p_conv = sub.add_parser("convert", help="Convert legacy line JSON to unified format")
    p_conv.add_argument("src_json")
    p_conv.add_argument("out_json")
    p_conv.add_argument("--frame", type=int, default=None)

    p_val = sub.add_parser("validate", help="Validate a line JSON file")
    p_val.add_argument("lines_json")
    p_val.add_argument("--frame", type=int, default=None)

    args = parser.parse_args(argv)
    if args.cmd == "draw":
        out = draw(
            args.lines_json,
            args.photo,
            args.out,
            frame=args.frame,
            zoom=args.zoom,
            show_labels=not args.no_labels,
        )
        print(f"LINES draw -> {out}")
    elif args.cmd == "convert":
        doc = load(args.src_json, frame=args.frame)
        out = save(doc, args.out_json)
        print(f"LINES convert ({len(doc['lines'])} lines) -> {out}")
    elif args.cmd == "validate":
        doc = load(args.lines_json, frame=args.frame)
        print(f"LINES ok ({len(doc['lines'])} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
