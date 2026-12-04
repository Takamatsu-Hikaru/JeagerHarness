"""End-to-end MCP integration for the visual refinement tools.

These tests drive the real stdio MCP server and verify that the new tools are
advertised, then run a real ``reference`` register/compare round-trip where the
compare result returns a native PNG overlay (not just a path).  The reference
module is owned by a sibling worker: the round-trip test is skipped until that
module lands rather than being stubbed here.
"""

from __future__ import annotations

import asyncio
import base64
import json
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


def _mechanical_params(root: Path) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "mechharness.mcp_server", "--root", str(root)],
        cwd=str(root),
    )


def _text(result) -> dict | None:
    for block in getattr(result, "content", []) or []:
        if getattr(block, "type", None) == "text":
            try:
                return json.loads(block.text)
            except (TypeError, ValueError):
                return {"text": block.text}
    return None


def _images(result) -> list:
    return [block for block in getattr(result, "content", []) or [] if getattr(block, "type", None) == "image"]


def test_mcp_lists_new_visual_tools(tmp_path):
    pytest.importorskip("build123d")

    async def run():
        async with stdio_client(_mechanical_params(tmp_path)) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=90)) as session:
                await session.initialize()
                tools = await session.list_tools()
                return {tool.name for tool in tools.tools}

    names = asyncio.run(run())
    assert {"reference", "refine", "review_motion"} <= names


def test_reference_register_and_compare_actual_png(tmp_path):
    pytest.importorskip("build123d")
    pytest.importorskip("mechharness.reference")

    from PIL import Image, ImageDraw

    reference_image = tmp_path / "photo.png"
    render_image = tmp_path / "render.png"
    for path, fill in ((reference_image, "red"), (render_image, "blue")):
        image = Image.new("RGB", (64, 48), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle([8, 8, 24, 24], fill=fill)
        image.save(path)

    async def run():
        async with stdio_client(_mechanical_params(tmp_path)) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=120)) as session:
                await session.initialize()
                register = await session.call_tool(
                    "reference", {"action": "register", "spec": {"image_path": str(reference_image)}}
                )
                register_text = _text(register)
                assert register_text["ok"] is True
                reference_json = Path(register_text["output_dir"]) / "reference.json"
                assert reference_json.is_file()

                compare = await session.call_tool(
                    "reference",
                    {
                        "action": "compare",
                        "spec": {
                            "reference_path": str(reference_json),
                            "render_path": str(render_image),
                        },
                    },
                )
                return register_text, compare

    register_text, compare = asyncio.run(run())

    assert register_text["ok"] is True
    assert Path(register_text["output_dir"]).is_dir()

    compare_text = _text(compare)
    assert compare_text["ok"] is True

    overlay = Path(compare_text["output_dir"]) / "overlay.png"
    assert overlay.is_file()

    images = _images(compare)
    assert images, "compare must return a native overlay image, not just a path"
    assert images[0].mimeType == "image/png"
    png = base64.b64decode(images[0].data)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
