"""Persistent reference -> native edit -> preview -> explicit review loop.

State is local to the workbench artifact directory. An unreviewed candidate
never becomes the next input. Likeness remains an explicit visual judgement.
"""
from pathlib import Path
from contextlib import contextmanager
import hashlib
import json
import math
import os
import fnmatch
import shutil
import subprocess
import uuid
from .refine import _sha256
from .reference import reference_action, _resolve_reference_image, _verify_reference_lock


def write(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def lock_file(path):
    return {"path": str(Path(path).resolve()), "sha256": _sha256(Path(path))}


def verify(item):
    if _sha256(Path(item["path"])) != item["sha256"]:
        raise ValueError(f"locked artifact changed: {item['path']}")


@contextmanager
def locked(path):
    lock = path.with_suffix(".lock")
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    try:
        os.close(fd)
        yield
    finally:
        lock.unlink()


def compact(path, state):
    pending = [{"trial_id": t["id"], "candidate": t["edit"]["candidate_path"],
                "comparisons": t["comparisons"], "previews": t["after"]["images"]}
               for t in state["trials"] if t["decision"] == "pending"]
    return {"status":"ok", "action":"feedback", "session_path":str(path),
        "revision":state["revision"], "current":state["current"], "pending":pending,
        "required_metrics":state.get("required_metrics", []),
        "last_review":state.get("last_review")}


def check_state(state):
    for item in state["locks"]:
        verify(item)
    verify(state["current"])


def _required_metrics(value):
    if (not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value)
            or len(set(value)) != len(value)):
        raise ValueError("required_metrics must be a list of unique nonempty metric names")
    return value


def _measured(value):
    items = value if isinstance(value, list) else [value]
    return bool(items) and all(type(item) in (int, float) and math.isfinite(item) for item in items)


def _review_measurement(path, candidate, required):
    record = {"candidate_sha256": candidate["sha256"], "required_metrics": required,
              "status": "not_checked", "metrics": {}, "issues": []}
    if not path:
        record["issues"].append("measurement report missing")
        return record
    try:
        source = Path(path).resolve()
        raw = source.read_bytes()
        record["report"] = {"path": str(source), "sha256": hashlib.sha256(raw).hexdigest()}
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("candidate_sha256") != candidate["sha256"]:
            raise ValueError("measurement candidate_sha256 does not match the trial")
        metrics = data.get("metrics")
        if not isinstance(metrics, dict):
            raise ValueError("measurement report needs a metrics object")
        sources = data.get("sources", [])
        if not isinstance(sources, list):
            raise ValueError("measurement sources must be a list of artifact locks")
        for item in sources:
            verify(item)
        if sources:
            record["sources"] = sources
    except (OSError, TypeError, ValueError, KeyError) as exc:
        record["issues"].append(str(exc))
        record["status"] = "error"
        return record
    if not required:
        record["issues"].append("session has no declared required_metrics")
        return record
    for name in required:
        metric = metrics.get(name)
        if not isinstance(metric, dict):
            metric = {"status": "not_checked"}
        status = metric.get("status")
        if status not in ("pass", "fail", "not_checked", "error") or (status == "pass" and not _measured(metric.get("value"))):
            metric, status = {"status": "error"}, "error"
        record["metrics"][name] = metric
        if status != "pass":
            record["issues"].append(f"{name}: {status}")
    statuses = {item["status"] for item in record["metrics"].values()}
    record["status"] = next(status for status in ("error", "fail", "not_checked", "pass") if status in statuses)
    return record


# Kept here so external reconstruction uses the same feedback entry point.
# Blender opens each file independently; a caller-provided manifest is not proof
# that protected geometry survived a topology-changing local reconstruction.
_CANDIDATE_AUDIT_SCRIPT = r'''
import bpy, hashlib, json, sys
from pathlib import Path

def value(v):
    if v is None or isinstance(v, (str, bool, int, float)): return v
    if isinstance(v, bpy.types.ID): return [v.bl_rna.identifier, v.name]
    try: return [value(x) for x in v]
    except TypeError: return str(v)

def properties(obj):
    result = {}
    for prop in obj.bl_rna.properties:
        if prop.identifier in {'rna_type', 'name', 'name_full', 'users', 'is_updated', 'is_updated_data',
                               'session_uid', 'is_evaluated', 'original'}: continue
        if prop.type in {'BOOLEAN', 'INT', 'FLOAT', 'STRING', 'ENUM'}:
            try: result[prop.identifier] = value(getattr(obj, prop.identifier))
            except (AttributeError, TypeError): pass
        elif prop.type == 'POINTER':
            try:
                target = getattr(obj, prop.identifier)
                if isinstance(target, bpy.types.ID): result[prop.identifier] = value(target)
            except AttributeError: pass
    return result

def digest(data):
    h = hashlib.sha256()
    for chunk in json.JSONEncoder(sort_keys=True, separators=(',', ':')).iterencode(data):
        h.update(chunk.encode())
    return h.hexdigest()

def node_tree(tree, visited=None):
    if not tree: return None
    visited = set() if visited is None else visited
    if tree.name in visited: return {'recursive_group': tree.name}
    visited = visited | {tree.name}
    nodes = []
    for n in sorted(tree.nodes, key=lambda n: n.name):
        entry = {'name': n.name, 'type': n.bl_idname, 'properties': properties(n),
                 'inputs': [[s.identifier, value(s.default_value)] for s in n.inputs if hasattr(s, 'default_value')]}
        if getattr(n, 'node_tree', None): entry['group'] = node_tree(n.node_tree, visited)
        nodes.append(entry)
    links = sorted((l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier) for l in tree.links)
    return {'nodes': nodes, 'links': links}

def material(mat):
    return None if mat is None else {'name': mat.name, 'properties': properties(mat), 'nodes': node_tree(mat.node_tree)}

def mesh(m):
    return {'vertices': [list(v.co) for v in m.vertices],
            'edges': [list(e.vertices) for e in m.edges],
            'faces': [[list(p.vertices), p.material_index, p.use_smooth] for p in m.polygons],
            'uv': [[layer.name, [list(v.uv) for v in layer.data]] for layer in m.uv_layers]}

def snapshot(path):
    bpy.ops.wm.open_mainfile(filepath=path)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    objects = {}
    for obj in bpy.data.objects:
        result = {'type': obj.type, 'world': [list(r) for r in obj.matrix_world],
                  'parent': obj.parent.name if obj.parent else None,
                  'visibility': [obj.hide_render, obj.hide_viewport, obj.hide_get()],
                  'constraints': [properties(c) for c in obj.constraints],
                  'modifiers': [[m.type, properties(m)] for m in obj.modifiers],
                  'materials': [material(s.material) for s in obj.material_slots]}
        if obj.type == 'MESH':
            result['raw_mesh'] = digest(mesh(obj.data))
            ev = obj.evaluated_get(graph); data = ev.to_mesh()
            result['evaluated_mesh'] = digest(mesh(data)); ev.to_mesh_clear()
            if obj.data.shape_keys:
                result['shape_keys'] = [[k.name, k.value, [list(p.co) for p in k.data]] for k in obj.data.shape_keys.key_blocks]
        elif obj.type in {'CURVE', 'SURFACE', 'FONT', 'META'}:
            ev = obj.evaluated_get(graph); data = ev.to_mesh()
            result['evaluated_mesh'] = digest(mesh(data)) if data else None
            ev.to_mesh_clear()
            result['data'] = properties(obj.data)
        elif obj.data:
            result['data'] = properties(obj.data)
        objects[obj.name] = {k: digest(v) for k, v in result.items()}
    scene = bpy.context.scene
    global_state = {'world': material(scene.world), 'frame': scene.frame_current,
                    'view_settings': properties(scene.view_settings),
                    'display_settings': properties(scene.display_settings)}
    return {'objects': objects, 'global_sha256': digest(global_state)}

request = json.loads(Path(sys.argv[-1]).read_text(encoding='utf-8'))
before, after = snapshot(request['source']), snapshot(request['candidate'])
names = sorted(set(before['objects']) | set(after['objects']))
changes = []
for name in names:
    a, b = before['objects'].get(name), after['objects'].get(name)
    if a == b: continue
    changes.append({'name': name, 'change': 'added' if a is None else 'removed' if b is None else 'modified',
                    'fields': sorted(k for k in set(a or {}) | set(b or {}) if (a or {}).get(k) != (b or {}).get(k))})
Path(request['result']).write_text(json.dumps({'changes': changes,
    'global_state_unchanged': before['global_sha256'] == after['global_sha256'],
    'source_object_count': len(before['objects']), 'candidate_object_count': len(after['objects'])}), encoding='utf-8')
'''


def external_candidate(spec, current, output_dir):
    """Audit a local rebuild against the actual reviewed input before previewing.

    source_sha256 is an explicit lineage declaration, not proof of how a file
    was authored. Protection is established separately by opening both assets.
    """
    from .refine import find_blender_executable, _tail
    if spec.get("source_sha256") != current["sha256"]:
        raise ValueError("candidate source_sha256 must match the reviewed current asset")
    allowed = spec.get("allowed_objects")
    if not isinstance(allowed, list) or not allowed or any(not isinstance(p, str) or not p.strip() for p in allowed):
        raise ValueError("candidate needs non-empty allowed_objects names/patterns")
    source = Path(current["path"])
    provided = Path(spec["candidate_path"]).resolve()
    if not provided.is_file() or provided == source.resolve():
        raise ValueError("candidate_path must be a separate existing Blender asset")
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    candidate = out / "candidate.blend"
    if candidate.exists(): raise FileExistsError(f"candidate already exists: {candidate}")
    provided_lock = lock_file(provided)
    shutil.copyfile(provided, candidate)
    verify(provided_lock)
    candidate_lock = lock_file(candidate)
    script = out / "audit-candidate.py"
    script.write_text(_CANDIDATE_AUDIT_SCRIPT, encoding="utf-8")
    result_path = out / "geometry-audit.json"
    request = out / "audit-request.json"
    write(request, {"source": str(source), "candidate": str(candidate), "result": str(result_path)})
    command = [str(find_blender_executable(spec)), "--background", "--factory-startup", "--python-exit-code", "1",
               "--python", str(script), "--", str(request)]
    kwargs = {"stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL, "timeout": float(spec.get("timeout", 300))}
    if os.name == "nt": kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    log_path = out / "audit-candidate.log"
    with log_path.open("wb") as log:
        proc = subprocess.run(command, stdout=log, **kwargs)
    verify(current); verify(candidate_lock)
    if proc.returncode or not result_path.is_file():
        raise RuntimeError(f"Blender candidate audit failed: {_tail(log_path)}")
    audit = json.loads(result_path.read_text(encoding="utf-8"))
    unauthorized = [c["name"] for c in audit["changes"] if not any(fnmatch.fnmatchcase(c["name"], p) for p in allowed)]
    audit["allowed_objects"] = allowed
    audit["unauthorized_objects"] = unauthorized
    write(result_path, audit)
    if unauthorized or not audit["global_state_unchanged"]:
        raise ValueError(f"candidate changed protected objects/global state: {unauthorized}; global unchanged={audit['global_state_unchanged']}")
    report = {"status": "ok" if audit["changes"] else "no_change", "action": "edit", "operation": "external_candidate",
              "input_path": str(source), "input_sha256": current["sha256"], "candidate_path": str(candidate),
              "candidate_sha256": candidate_lock["sha256"], "provided_candidate": provided_lock,
              "allowed_objects": allowed, "changed_objects": audit["changes"], "protection_pass": True,
              "non_target_objects_unchanged": True, "audit_path": str(result_path), "accepted": False,
              "scope": "raw/evaluated geometry, transforms, visibility and Blender material data; not likeness, collision or external texture-content validation",
              "lineage": "caller declaration bound to current hash; independently verified unchanged non-target objects"}
    write(out / "edit.json", report)
    return report


def feedback_action(spec, output_dir):
    from .refine import refinement_action
    out = Path(output_dir)
    op = spec.get("operation")
    if op == "begin":
        reference = str(Path(spec["reference_path"]).resolve())
        data, image = _resolve_reference_image(reference)
        _verify_reference_lock(data, image)
        camera = str(Path(spec["camera_path"]).resolve())
        current = lock_file(spec["blend_path"])
        config = spec.get("preview", {})
        if any(k in config for k in ("blend_path", "output_dir", "camera_path")):
            raise ValueError("preview config cannot override locked blend/camera paths")
        state = {"schema":1, "revision":0, "reference_path":reference, "camera_path":camera,
            "locks":[lock_file(reference), lock_file(image), lock_file(camera)],
            "current":current, "initial":current, "preview":config, "crop":spec.get("crop"),
            "guides":spec.get("guides", []), "trials":[],
            "required_metrics":_required_metrics(spec.get("required_metrics", [])),
            "scope":spec.get("scope", "local refinement"), "current_preview":None}
        path = out/"session.json"
        write(path, state)
        return compact(path, state)
    path = Path(spec["session_path"]).resolve()
    with locked(path):
        state = json.loads(path.read_text(encoding="utf-8"))
        check_state(state)
        if op == "status":
            return compact(path, state)
        if spec.get("expected_revision") != state["revision"]:
            raise ValueError("stale session: supply current expected_revision")
        if op == "trial":
            intent = spec.get("intent", {})
            for key in ("reference_observation", "target_change", "protect", "acceptance"):
                if not isinstance(intent.get(key), str) or not intent[key].strip():
                    raise ValueError(f"trial needs intent.{key}")
            if ("edit" in spec) == ("candidate_path" in spec):
                raise ValueError("trial needs exactly one of edit or candidate_path")
            if "candidate_path" in spec:
                edit = external_candidate(spec, state["current"], out/"edit")
            else:
                edit_spec = dict(spec["edit"])
                if any(k in edit_spec for k in ("blend_path", "output_dir")):
                    raise ValueError("trial input is the reviewed current asset, not caller supplied blend_path")
                edit = refinement_action("edit", {**edit_spec, "blend_path":state["current"]["path"]}, out/"edit")
            config = {**state["preview"], "camera_path":state["camera_path"]}
            before = state["current_preview"]
            if before and before.get("preview_implementation_sha256") != _sha256(Path(__file__).with_name("blender_native_edit.py")):
                before = None
            if before is None:
                before = refinement_action("preview", {**config, "blend_path":state["current"]["path"]}, out/"before")
            else:
                for item in before["images"].values(): verify(item)
            after = refinement_action("preview", {**config, "blend_path":edit["candidate_path"]}, out/"after")
            comparisons = {}
            for label, preview in (("before", before), ("after", after)):
                result = reference_action("compare", {"reference_path":state["reference_path"],
                    "camera_path":state["camera_path"], "render_path":preview["images"]["reference_view"]["path"],
                    "crop":state["crop"]}, out/("compare-"+label))
                comparisons[label] = result["crop_side_by_side_path"] or result["side_by_side_path"]
            board = make_board(state, before, after, out)
            comparisons["reference_before_after"] = str(board)
            trial = {"id":uuid.uuid4().hex[:12], "intent":intent, "base":state["current"],
                "edit":edit, "before":before, "after":after, "comparisons":comparisons,
                "comparison_locks":[lock_file(p) for p in comparisons.values()], "decision":"pending"}
            state["trials"].append(trial)
            state["current_preview"] = before
            state["revision"] += 1
            write(path, state)
            return {**compact(path, state), "trial_id":trial["id"], "edit":edit}
        if op == "review":
            trial = next((t for t in state["trials"] if t["id"] == spec.get("trial_id")), None)
            if trial is None or trial["decision"] != "pending":
                raise ValueError("review requires a pending trial")
            if trial["base"] != state["current"]:
                raise ValueError("trial was made from a superseded baseline")
            decision = spec.get("decision")
            if decision not in ("accept", "reject"):
                raise ValueError("decision must be accept or reject")
            observations = spec.get("observations", {})
            for key in ("reference_comparison", "depth_and_neighbors", "protection", "next_step"):
                if not isinstance(observations.get(key), str) or not observations[key].strip():
                    raise ValueError(f"review needs observations.{key}")
            for preview in (trial["before"], trial["after"]):
                verify({"path":preview["blend_path"], "sha256":preview["blend_sha256"]})
                for item in preview["images"].values(): verify(item)
            for item in trial["comparison_locks"]: verify(item)
            review = {"trial_id": trial["id"], "decision": decision, "observations": observations,
                      "meaning": "local edit review"}
            if decision == "accept":
                if not trial["edit"]["protection_pass"] or trial["edit"]["status"] != "ok":
                    raise ValueError("cannot accept failed/no-change edit")
                candidate = {"path": trial["edit"]["candidate_path"], "sha256": trial["edit"]["candidate_sha256"]}
                verify(candidate)
                if trial["after"]["blend_sha256"] != candidate["sha256"]:
                    raise ValueError("candidate preview belongs to a different revision")
                measurement = _review_measurement(spec.get("measurement_path"), candidate, state.get("required_metrics", []))
                review["measurement"] = measurement
                if "override" in spec:
                    override = spec["override"]
                    if (not isinstance(override, dict) or any(not isinstance(override.get(key), str)
                            or not override[key].strip() for key in ("name", "reason"))):
                        raise ValueError("measurement override requires a name and reason")
                    review["override"] = {key: override[key].strip() for key in ("name", "reason")}
                    review["acceptance"] = "override"
                    review["meaning"] = "local edit accepted by override"
                elif measurement["status"] != "pass":
                    issues = "; ".join(measurement["issues"])
                    raise ValueError(f"accept refused by measurement gate ({measurement['status']}): {issues}")
                else:
                    review["acceptance"] = "measurement"
                state["current"] = candidate
                state["current_preview"] = trial["after"]
                for other in state["trials"]:
                    if other is not trial and other["decision"] == "pending": other["decision"] = "superseded"
            trial["decision"] = decision
            trial["observations"] = observations
            trial["review"] = review
            state["last_review"] = review
            state["revision"] += 1
            write(path, state)
            return compact(path, state)
        raise ValueError("feedback operation must be begin/trial/review/status")


def make_board(state, before, after, out):
    """Evidence composition, not image retouching; original trace shown on all panels."""
    from PIL import Image, ImageDraw
    _, source = _resolve_reference_image(state["reference_path"])
    paths = [source, before["images"]["reference_view"]["path"], after["images"]["reference_view"]["path"]]
    panels = []
    crop = state["crop"]
    for label, path in zip(("ORIGINAL", "BEFORE", "CANDIDATE"), paths):
        image = Image.open(path).convert("RGB")
        draw = ImageDraw.Draw(image)
        for guide in state["guides"]:
            points = [tuple(p) for p in guide["points"]]
            draw.line(points, fill=guide.get("color", "#28c4b8"), width=2)
            if guide.get("label"): draw.text(points[0], guide["label"], fill=guide.get("color", "#28c4b8"))
        if crop:
            x,y,w,h = crop; image = image.crop((x,y,x+w,y+h))
        panel = Image.new("RGB", (image.width,image.height+24), "#20242c")
        panel.paste(image,(0,24)); ImageDraw.Draw(panel).text((8,5),label,fill="white")
        panels.append(panel)
    board = Image.new("RGB", (sum(p.width for p in panels)+8*(len(panels)-1),panels[0].height), "white")
    x=0
    for panel in panels: board.paste(panel,(x,0)); x+=panel.width+8
    path = out/"reference-before-candidate.png"; board.save(path)
    return path
