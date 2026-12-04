# Mechanical harness v1 — agent workflow hints

This file is copied into every case workspace as `AGENTS.md`. It describes the
native build contract, the scene schema, units, the mechanical MCP tools, and
the local edit/revision loop. It is intentionally generic: it must not contain a
solved model for any specific task.

You may edit only files inside this workspace (`CASE_ROOT`). You must not modify
`src/mechharness/**`, `scripts/**`, `tests/**`, `docs/**`, or any harness /
verifier code. Editing those files invalidates your trial as an infrastructure
repair, not a task result.

---

## 1. The native build contract

Your deliverable is one or more Python source files that define a module-level
`build()` returning a **scene dict**. `build()` must be importable by the backend
with no side effects and must return a plain dict (native build123d shapes are
fine inside it — the backend strips them when it writes the manifest):

```python
def build():
    return {
        "definitions": [
            {
                "id": "plate",              # stable id, unique in the project
                "name": "base plate",
                "shape": native_shape,       # a build123d/OCP shape
                "parameters": {"width": 80},
                "ports": {"mount": {"position": [0, 0, 0], "axis": [0, 0, 1]}},
            }
        ],
        "instances": [
            {"id": "base", "definition_id": "plate", "parent_id": None,
             "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}},
        ],
        "relations": [],
        "drivers": {},
        "states": {},
    }
```

Rules:

- **ids are stable and unique** inside the project. Reuse the same definition
  id / instance id across revisions — the store tracks change by id.
- A **definition** is a reusable shape plus its parameters and ports. An
  **instance** places a definition in the tree (`parent_id` gives containment).
  A definition may have many instances.
- **ports** are named local coordinate frames on a definition; use
  `position`/`axis` to mark real part endpoints (pins, tips, mounts).
- The backend runs `build()`, exports every definition to STEP/STL plus an
  `assembly.step`, and writes a JSON manifest (shape removed, real volume /
  bounds / geometry hash added). Measurement is done on the re-imported STEP
  geometry, never on input parameters.

## 2. Units and conventions

- Lengths: **millimetres**. Joint coordinates: revolute in **radians**,
  prismatic in **millimetres**.
- Static `pose.rotation` is **XYZ degrees** (extrinsic, `R = Rz @ Ry @ Rx`).
- World transforms are 4x4 homogeneous matrices; motion outputs are the same.
- Primitive/world axes are right-handed; a joint's `origin`/`axis` are expressed
  relative to the parent instance frame. The joint moves about/along that axis;
  at zero joint coordinate it adds no static rotation to the child.

## 3. Relation schema (cross-component mechanical links)

```python
{"id":"hinge", "type":"revolute", "parent":"base", "child":"door",
 "origin":[0,0,0], "axis":[0,0,1], "limits":[0,1.57]}      # fixed/revolute/prismatic
{"id":"ratio", "type":"gear", "input":"j1", "output":"j2", "ratio":-0.5, "phase":0}
{"id":"feed",  "type":"screw", "input":"spin", "output":"slide", "lead":4}
{"id":"link",  "type":"slider_crank", "input":"spin", "output":"slide",
 "radius":10, "rod_length":35}
```

- `fixed` / `revolute` / `prismatic` build the transform tree
  (`parent`/`child` are **instance ids**). A child has at most one incoming
  joint; its `pose` is an offset from the joint output frame.
- `gear` / `screw` / `slider_crank` propagate between joint coordinates
  (`input`/`output` are **relation ids** of base joints).
- `gear`: output = `ratio * input + phase`. `screw`: output = `lead * input /
  (2*pi)`. `slider_crank`: output = `r*cos(q) + sqrt(l*l - r*r*sin(q)^2)`
  (absolute stroke coordinate). `drivers={joint_id: q}` gives the inputs; never
  drive one output from two sources. Joint `limits` clamp the final coordinate.
- Missing/ambiguous references, tree cycles, unsupported relation types and
  unresolved dependencies are hard errors — fix them, don't ignore them.

## 4. Mechanical MCP tools

The mechanical MCP server exposes compact tools. Names below are the server's
own; your client may prefix them (`mcp__mechanical__<tool>`). Use them:

- `project` — create/lookup the project (you need a `project_id` for the store).
- `context` — compact local view: containment tree, boundary relations,
  parameters/ports, state and related checks (truncated, not the whole scene).
- `library` — search reusable definitions and their source/version.
- `build` — run your `build()` through the real backend: exports STEP/STL,
  writes the manifest, and imports the scene into the store as a new revision.
- `motion` — evaluate/sample joint coordinates and world transforms for driver
  inputs.
- `measure` — real geometry bounds / volume / distance / interference.
- `observe` — render the actual posed tessellation to a PNG (real geometry, not
  a symbol).
- `revision` — inspect/diff/restore revisions.
- `tasks` — module task scope/interface/status (put and read).
- `upstream` — bridge to the AgentCAD 2D server (discovery profile).

Also available in the same session is the **AgentCAD** MCP server (2D drawings:
`.dxf`, SVG/PNG export, validation). Use it only for 2D outline/drawing checks,
never as a 3D solver. AgentCAD's own tool list starts from `search_tools` /
`tool_schema` / `call_tool` (discovery profile).

## 5. Splitting modules, interfaces and reuse

- Put the scene in one module with `build()`; factor helpers (parametric part
  builders, hole patterns, gear/tooth generators, trajectory samplers) into
  separate modules that `build()` imports. Keep interfaces small and explicit.
- Reuse a **definition** with multiple instances rather than duplicating shapes
  (e.g. one `tread_link` definition instanced 16+ times; one `gear` definition
  parameterised by teeth count).
- Keep parameters (width, lead, radius, rod_length, link_length) as real
  parameters on definitions so a revision is a parameter change, not a rewrite.
- When you must compute extra driver inputs (e.g. a rod-angle driver for a
  slider-crank), do it in your own authored code and pass the results to
  `motion`/`sample_motion`.

## 6. Inspect real output and revise local failures

For multi-agent work, the Codex coordinator first declares the shared coordinate
system, interface ports, size envelope and current revision. Record one `tasks`
entry per module with `owner`, `scope`, `depends_on`, `base_revision`,
`interface` and `status`. Contributors edit their assigned Python module and
return its stable definition/instance ids, ports and measured evidence. The
coordinator assembles the modules in the top-level `build()` and integrates
serially with `expected_revision`; on a conflict, query the current revision
and reconcile the changed interface before rebuilding. Avoid concurrent whole-
scene writes to the same project. The host Codex session starts and manages
its contributors; the harness stores their contracts and results.

- After every build, **inspect the actual output**: read the manifest, run
  `measure`/`observe`, and look at the PNG. Do not trust input parameters to
  stand in for geometry.
- When a check fails locally, fix **your** source in this workspace and rebuild;
  the store keeps immutable revisions, so you can `diff` and `restore`.
- Save trajectories as a JSON file in the workspace (list of `{t, drivers,
  coordinates, poses}`) and save images/STEP/STL under the workspace.

## 7. The deliverable contract

At the end, write `deliverable.json` in the workspace root:

```json
{
  "project_id": "<store project id>",
  "source_path": "<path to the build() source, absolute or relative to the workspace>",
  "source_files": ["<other authored source files>"],
  "aliases": {
    "primary_instances": {"plate": "<instance id>", "screw": "<instance id>"},
    "joints": {"screw_revolute": "<relation id>", "jaw_prismatic": "<relation id>"},
    "end_effector": "<instance id>",
    "target": [x, y, z]
  },
  "limitations": ["<exact runtime limitation if a check could not be completed>"],
  "notes": "<anything the evaluator should know>"
}
```

- `project_id` and `source_path` are required. `aliases` give the evaluator the
  semantic meaning of your stable ids (primary instances/joints) so it can check
  the real DB/geometry/poses instead of trusting claimed success text.
- If the runtime lacks an operation you needed, put the exact limitation in
  `limitations` and leave that check unsupported — never modify the runtime and
  never fake a passing check.

## 8. Generic example

`examples/plate.py` in the repository is a minimal schema reference (a single
parametric plate). You may reuse its shape of a scene, but it is **not** a task
solution — build the actual parts for your task yourself.
