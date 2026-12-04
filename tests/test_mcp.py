"""End-to-end MCP tests for the mechanical harness server and upstream AgentCAD.

Uses the standard MCP stdio client to drive the real ``mechharness.mcp_server``
(initialize/list/call), including a native image from ``observe``, and then the
real AgentCAD server through the ``upstream`` tool (initialize/list/discovery,
create a DXF and validate it).  Every test uses its own temporary workspace.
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

PLATE_SOURCE = """
from build123d import Box

def build():
    return {
        "definitions": [
            {"id": "plate", "name": "base plate", "shape": Box(80, 50, 8),
             "parameters": {"width": 80, "depth": 50, "height": 8}}
        ],
        "instances": [
            {"id": "base", "definition_id": "plate",
             "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}}
        ],
        "relations": [], "drivers": {}, "states": {},
    }
"""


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


async def _run_mechanical(tmp_path: Path) -> dict:
    source = tmp_path / "plate.py"
    source.write_text(PLATE_SOURCE, encoding="utf-8")

    async with stdio_client(_mechanical_params(tmp_path)) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=90)) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = [tool.name for tool in tools.tools]

            create = await session.call_tool("project", {"action": "create", "name": "plate", "project_id": "p1"})
            build = await session.call_tool("build", {"project_id": "p1", "source_path": str(source)})
            measure = await session.call_tool("measure", {"project_id": "p1", "query": {"type": "volume"}})
            observe = await session.call_tool("observe", {"project_id": "p1", "view": "iso"})
            fixed = await session.call_tool("observe", {"project_id": "p1", "view": {
                "name": "front", "center_mm": [0, 0, 0], "size_px": [180, 100], "mm_per_px": .5,
            }})
            return {
                "names": names,
                "create": _text(create),
                "build": _text(build),
                "measure": _text(measure),
                "observe": observe,
                "observe_text": _text(observe),
                "observe_images": _images(observe),
                "fixed": _text(fixed),
                "fixed_images": _images(fixed),
            }


async def _run_upstream(tmp_path: Path) -> dict:
    async with stdio_client(_mechanical_params(tmp_path)) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=90)) as session:
            await session.initialize()
            status = await session.call_tool("upstream", {"action": "status", "query": "mcp test"})
            search = await session.call_tool("upstream", {"action": "search", "query": "draw a circle"})
            create = await session.call_tool(
                "upstream",
                {"action": "call", "name": "create_drawing", "arguments": {"path": "demo.dxf", "units": "mm", "template": "mechanical"}},
            )
            validate = await session.call_tool(
                "upstream",
                {"action": "call", "name": "validate_drawing", "arguments": {"path": "demo.dxf"}},
            )
            return {
                "status": _text(status),
                "search": _text(search),
                "create": _text(create),
                "validate": _text(validate),
            }


def test_mechanical_mcp_tools_and_native_image(tmp_path):
    pytest.importorskip("build123d")
    results = asyncio.run(_run_mechanical(tmp_path))

    assert set(results["names"]) >= {
        "project", "context", "library", "build", "motion", "measure", "observe", "revision", "tasks", "upstream",
    }

    assert results["create"]["ok"] is True
    assert results["build"]["ok"] is True
    assert results["build"]["revision"] == 1

    assert results["measure"]["ok"] is True
    assert results["measure"]["measurement"]["volume"] == pytest.approx(80 * 50 * 8)

    assert results["observe_text"]["render"]["status"] == "ok"
    images = results["observe_images"]
    assert images, "observe must return a native MCP image, not just a filename"
    assert images[0].mimeType == "image/png"
    png = base64.b64decode(images[0].data)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    framing = results["fixed"]["render"]["framing"]
    assert framing["mode"] == "fixed" and framing["mm_per_px"] == .5
    fixed_png = base64.b64decode(results["fixed_images"][0].data)
    assert tuple(int.from_bytes(fixed_png[i:i + 4], "big") for i in (16, 20)) == (180, 100)


def test_upstream_agentcad_real_stdio_session(tmp_path):
    results = asyncio.run(_run_upstream(tmp_path))

    status = results["status"]
    assert status["ok"] is True
    assert status["server"] == "agentcad"
    assert set(status["tools"]) >= {"search_tools", "tool_schema", "call_tool"}
    assert status["status"]["connected"] is True
    assert Path(status["workspace"]) == tmp_path.resolve() / "upstream-agentcad"

    assert results["search"]["ok"] is True
    assert results["search"]["result"]

    create = results["create"]
    assert create["ok"] is True
    assert create["result"]["ok"] is True
    assert create["result"]["drawing"] == "demo.dxf"
    assert (tmp_path / "upstream-agentcad" / "demo.dxf").is_file()

    validate = results["validate"]
    assert validate["ok"] is True
    assert validate["result"]["ok"] is True
    assert validate["result"]["validation"]["readable"] is True
