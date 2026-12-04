"""Mechanical harness MCP server (stdio).

``python -m mechharness.mcp_server --root PATH`` exposes a small set of domain
tools over the :class:`~mechharness.runtime.Runtime`.  Tools return JSON except
``observe`` and ``reference`` compare, which also return a native MCP ``Image``
for the produced PNG.  The ``upstream`` tool talks to the real AgentCAD MCP
server over stdio (discovery profile) -- never a fake API or stub.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP, Image

from .runtime import Runtime

logger = logging.getLogger("mechharness")

_INSTRUCTIONS = """Mechanical workbench for coding agents: versioned component
trees, relations and states (Store), native build123d geometry (build/measure),
motion sampling (motion), sampled-pose motion review (review_motion) and real PNG
renders (observe). Photo-reference (reference) and native Blender refinement
(refine) run as independent visual tools. Engineering checks cover matched
reference masks, a driven trajectory, physical pin support, axis fitting and
mechanism library search. Source files are authoritative; the
store derives definitions/scenes from the built manifest. Upstream AgentCAD 2D
drawings are reached through the `upstream` tool."""


def _error(exc: Exception) -> dict:
    return {"ok": False, "error": {"type": type(exc).__name__, "message": str(exc)}}


def _first_png(result: dict, prefer: str = "overlay") -> str | None:
    """Return a local PNG path from a compact visual result, preferring a key."""
    preferred: str | None = None
    fallback: str | None = None
    for key, value in (result or {}).items():
        if not isinstance(value, (str, Path)):
            continue
        text = str(value)
        if not text.lower().endswith(".png"):
            continue
        if preferred is None and prefer and prefer in key.lower():
            preferred = text
        elif fallback is None:
            fallback = text
    return preferred or fallback


def build_server(root: str | Path) -> FastMCP:
    """Build the FastMCP server over a workspace root."""
    runtime = Runtime(root)
    mcp = FastMCP("mechharness", instructions=_INSTRUCTIONS)

    @mcp.tool()
    def project(action: str, name: str | None = None, project_id: str | None = None) -> Any:
        """Create/list/get projects. action: create (needs name), list, or get (needs project_id)."""
        try:
            result = runtime.project(action, name=name, project_id=project_id)
            if isinstance(result, list):
                return {"ok": True, "action": action, "projects": result, "count": len(result)}
            return {"ok": True, "action": action, **result}
        except Exception as exc:  # noqa: BLE001 - surfaced as structured error
            return _error(exc)

    @mcp.tool()
    def context(project_id: str, scope_id: str | None = None, depth: int = 1, limit: int = 20) -> Any:
        """Compact local view: containment tree, boundary relations, definitions, state, related checks."""
        try:
            result = runtime.context(project_id, scope_id=scope_id, depth=depth, limit=limit)
            return {"ok": True, **result}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    def library(project_id: str | None = None, query: str = "", limit: int = 20) -> Any:
        """Reusable definitions across projects, filtered by query."""
        try:
            result = runtime.library(project_id=project_id, query=query, limit=limit)
            return {"ok": True, "count": len(result), "definitions": result}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    def build(project_id: str, source_path: str, expected_revision: int | None = None) -> Any:
        """Build native geometry from an agent-authored source file and import it as a new revision."""
        try:
            return runtime.build(project_id, source_path, expected_revision=expected_revision)
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    def motion(project_id: str, inputs: Any, label: str | None = None) -> Any:
        """Sample motion for a list of {t, drivers} inputs (or a {range: ...} spec) and record evidence."""
        try:
            return runtime.motion(project_id, inputs, label=label)
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    def measure(project_id: str, query: dict, drivers: dict | None = None) -> Any:
        """Measure actual posed geometry (bounds/volume/distance/interference); records a revision check."""
        try:
            return runtime.measure(project_id, query, drivers=drivers)
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    def measure_batch(project_id: str, queries: Any, drivers: dict | None = None, purpose: str | None = None) -> Any:
        """Run many measure queries (a list of query dicts) at one pose. Every check is recorded; the trajectory gets one summary event with status counts and worst values."""
        try:
            return runtime.measure_batch(project_id, queries, drivers=drivers, purpose=purpose)
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool(structured_output=False)
    def observe(project_id: str, drivers: dict | None = None, view: str | dict = "iso", highlight: Any = None) -> Any:
        """Render native geometry. For a fixed frame pass view with name (or elev/azim), world center_mm, mm_per_px and size_px [width,height]. An optional up_world orients the image."""
        try:
            result = runtime.observe(project_id, drivers=drivers, view=view, highlight=highlight)
            png = Path(result["render"]["output_path"])
            return [result, Image(path=png)]
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool(structured_output=False)
    def reference(action: str, spec: dict) -> Any:
        """Photo-reference tool. action: register (image_path), fit (reference_path+points), compare (reference_path+render_path)."""
        try:
            result = runtime.reference(action, spec)
            if action == "compare":
                inner = result.get("result") or {}
                overlay = _first_png(inner, prefer="overlay")
                if overlay is not None:
                    return [result, Image(path=Path(overlay))]
            return result
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool(structured_output=False)
    def refine(action: str, spec: dict) -> Any:
        """Blender workbench. action: inspect/move/render, edit (native proportional, smooth, lattice), preview, or feedback (begin/trial/review/status session)."""
        try:
            result = runtime.refine(action, spec)
            inner = result.get("result", {})
            images = []
            if action == "preview":
                images = [v["path"] for v in inner.get("images", {}).values()]
            elif action == "feedback" and spec.get("operation") == "trial":
                pending = next((t for t in inner.get("pending", []) if t["trial_id"] == inner.get("trial_id")), None)
                if pending:
                    images = [pending["comparisons"]["reference_before_after"]]
                    images += [v["path"] for k,v in pending["previews"].items() if k != "reference_view"]
            if images:
                return [result, *[Image(path=Path(p)) for p in images[:3]]]
            return result
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    def review_motion(
        project_id: str,
        inputs: Any,
        checks: Any,
        expected_revision: int | None = None,
    ) -> Any:
        """Review sampled-pose collision/clearance. checks=[{a, b, min_distance?, max_intersection_volume?}]."""
        try:
            return runtime.review_motion(project_id, inputs, checks, expected_revision=expected_revision)
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    def engineering(action: str, spec: dict, project_id: str | None = None, expected_revision: int | None = None) -> Any:
        """Run geometry, geometry_3d, trajectory, swept_clearance, plan_clearance, pin_fit, static_load, mobility, axis_fit, blender_conservation or library. Native motion and mechanical checks require a built project. Read the evidence for failures and coverage."""
        try:
            result = runtime.engineering(action, spec, project_id, expected_revision)
            if action == "geometry":
                report = result.get("summary", {})
                if isinstance(report.get("overlay_path"), str):
                    return [result, Image(path=Path(report["overlay_path"]))]
            return result
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    def revision(
        project_id: str,
        action: str,
        before: int | None = None,
        after: int | None = None,
        expected_revision: int | None = None,
    ) -> Any:
        """Revision operations: info, list, diff (before/after), restore (before + expected_revision)."""
        try:
            return runtime.revision(
                project_id, action, before=before, after=after, expected_revision=expected_revision
            )
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    def tasks(project_id: str, action: str, task_id: str | None = None, payload: Any = None) -> Any:
        """Task records for a project: put (task_id+payload), list, or get (task_id)."""
        try:
            result = runtime.tasks(project_id, action, task_id=task_id, payload=payload)
            if isinstance(result, list):
                return {"ok": True, "action": action, "tasks": result, "count": len(result)}
            return {"ok": True, "action": action, **result}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    def mode(project_id: str, action: str, mode_id: str | None = None, transition_id: str | None = None, drivers: dict | None = None) -> Any:
        """Modes of a transforming mechanism. action: list, graph (mode_id), check (mode_id, optional drivers), transition (transition_id: step trace plus target-mode mate check), conservation (every part accounted for in each mode; parts dropped mid-transition are reported; connectivity only)."""
        try:
            return runtime.mode(project_id, action, mode_id=mode_id, transition_id=transition_id, drivers=drivers)
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    def trajectory(project_id: str, action: str = 'query', revision: int | None = None, kind: str | None = None, limit: int = 200) -> Any:
        """Recorded trajectory events (build, measure, motion, review_motion, observe, mode). action: query, or export to a JSONL file."""
        try:
            return runtime.trajectory(project_id, action, revision=revision, kind=kind, limit=limit)
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @mcp.tool()
    async def upstream(action: str, query: str | None = None, name: str | None = None, arguments: dict | None = None) -> Any:
        """Call the real AgentCAD MCP server (status/list/search/schema/call) over stdio."""
        try:
            return await runtime.upstream_async(action, query=query, name=name, arguments=arguments)
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    return mcp


def serve(root: str | Path) -> None:
    # On Windows, first importing NumPy after the stdio reader threads start
    # can block in its native module loader. Warm the CAD stack before anyio.
    import build123d  # noqa: F401

    build_server(root).run("stdio")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mechharness.mcp_server", description="Mechanical harness MCP server (stdio)")
    parser.add_argument("--root", required=True, help="Workspace root; the store lives under ROOT/.mechanical")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    serve(args.root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
