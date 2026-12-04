"""Unified CLI dispatcher: ``python -m mechharness.vision <tool> ...``."""

from __future__ import annotations

import importlib
import sys
from collections.abc import Sequence

TOOLS: dict[str, str] = {
    "lines": "mechharness.vision.lines",
    "trace": "mechharness.vision.trace",
    "sam": "mechharness.vision.sam",
    "gridcrop": "mechharness.vision.gridcrop",
    "rectify": "mechharness.vision.rectify",
    "multiview": "mechharness.vision.multiview",
    "boards": "mechharness.vision.boards",
    "glance": "mechharness.vision.glance",
    "render_views": "mechharness.vision.render_views",
    "scene_export": "mechharness.vision.scene_export",
    "frames": "mechharness.vision.film.frames",
    "continuity": "mechharness.vision.film.continuity",
    "grade": "mechharness.vision.film.grade",
}


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        names = ", ".join(TOOLS)
        print(f"usage: python -m mechharness.vision <tool> [args...]\ntools: {names}")
        return 0
    tool = args[0]
    if tool not in TOOLS:
        print(f"error: unknown vision tool {tool!r}; expected one of: {', '.join(TOOLS)}", file=sys.stderr)
        return 2
    module = importlib.import_module(TOOLS[tool])
    entry = getattr(module, "main", None)
    if entry is None:
        print(f"error: tool {tool!r} has no CLI entry point", file=sys.stderr)
        return 2
    result = entry(args[1:])
    return 0 if result is None else int(result)


if __name__ == "__main__":
    raise SystemExit(main())
