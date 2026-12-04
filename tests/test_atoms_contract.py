"""Contract tests for unified native mechanism atoms and subassembly reuse."""

from __future__ import annotations

import json
import math
import runpy
import shutil
from pathlib import Path

import numpy as np
import pytest

from mechharness import backend, kinematics
from mechharness.mechanism_library import LIBRARY_PATH, action, instantiate, merge
from mechharness.runtime import Runtime


REPO = Path(__file__).resolve().parents[1]
NATIVE_IDS = (
    "native.captured-hinge",
    "native.recessed-double-axis",
    "native.reversible-dock",
)


def _collect_all_ids(scene: dict) -> set[str]:
    """Collect every declared and referenced identifier in a scene fragment."""
    ids: set[str] = set()
    for d in scene.get("definitions") or []:
        ids.add(d["id"])
    for inst in scene.get("instances") or []:
        ids.add(inst["id"])
        ids.add(inst["definition_id"])
        if inst.get("parent_id") is not None:
            ids.add(inst["parent_id"])
    for rel in scene.get("relations") or []:
        ids.add(rel["id"])
        for key in ("parent", "child", "input", "output"):
            if key in rel and rel[key] is not None:
                ids.add(rel[key])
    ids.update((scene.get("drivers") or {}).keys())
    ids.update((scene.get("states") or {}).keys())
    for mate in scene.get("mates") or []:
        ids.add(mate["id"])
        for side in ("a", "b"):
            ids.add(mate[side].rsplit(".", 1)[0])
    for mode in scene.get("modes") or []:
        ids.add(mode["id"])
        ids.update(mode.get("mates") or [])
        ids.update((mode.get("drivers") or {}).keys())
    for trans in scene.get("transitions") or []:
        ids.add(trans["id"])
        ids.add(trans["from"])
        ids.add(trans["to"])
        for step in trans.get("steps") or []:
            ids.update(step.get("engage") or [])
            ids.update(step.get("release") or [])
    return ids


@pytest.mark.parametrize("entry_id", NATIVE_IDS)
def test_native_entry_conforms_to_unified_atom_contract(entry_id):
    entry = action("get", {"id": entry_id})["entry"]
    files = entry["files"]
    assert set(files) == {"entry", "checks", "readme"}
    for rel in files.values():
        assert (LIBRARY_PATH / rel).is_file(), rel

    entry_dir = (LIBRARY_PATH / files["entry"]).parent
    actual_py_md = sorted(
        p.name for p in entry_dir.iterdir()
        if p.is_file() and p.suffix in {".py", ".md"}
    )
    assert actual_py_md == ["README.md", "checks.py", "entry.py"]

    entry_mod = runpy.run_path(str(LIBRARY_PATH / files["entry"]))
    assert isinstance(entry_mod["INTERFACE"], str) and entry_mod["INTERFACE"].strip()
    assert callable(entry_mod["build_parts"])

    params = entry_mod["PARAMS"]
    assert isinstance(params, dict) and params
    for pname, spec in params.items():
        assert {"default", "unit", "range", "doc"} <= set(spec), (pname, spec)
        lo, hi = spec["range"]
        assert lo <= spec["default"] <= hi, (pname, spec)

    ports = entry_mod["PORTS"]
    assert isinstance(ports, dict) and ports
    nominal = entry_mod["build_parts"]()
    instance_ids = {inst["id"] for inst in nominal["instances"]}
    for port_name, port in ports.items():
        assert {"instance", "position", "axis", "ref"} <= set(port), (port_name, port)
        assert port["instance"] in instance_ids
        assert len(port["position"]) == 3 and len(port["axis"]) == 3 and len(port["ref"]) == 3

    checks_mod = runpy.run_path(str(LIBRARY_PATH / files["checks"]))
    cases = checks_mod["CASES"]
    assert callable(checks_mod["run"])
    assert isinstance(cases, dict) and len(cases) >= 2
    assert any(c["expected"] == "pass" for c in cases.values())
    assert any(c["expected"] == "fail" for c in cases.values())
    for cname, cspec in cases.items():
        assert {"params", "expected", "reason"} <= set(cspec), (cname, cspec)
        assert cspec["expected"] in ("pass", "fail")
        if cspec["expected"] == "fail":
            assert isinstance(cspec["reason"], str) and cspec["reason"].strip()


@pytest.mark.parametrize("entry_id", NATIVE_IDS)
def test_prefix_applies_to_all_ids_with_zero_overlap(entry_id):
    frag_a = instantiate(entry_id, prefix="alpha_")
    frag_b = instantiate(entry_id, prefix="beta_")

    for frag in (frag_a, frag_b):
        assert {"definitions", "instances", "relations", "drivers", "states"} <= set(frag)

    ids_a = _collect_all_ids(frag_a)
    ids_b = _collect_all_ids(frag_b)
    assert ids_a and ids_b
    assert ids_a.isdisjoint(ids_b), f"overlapping ids: {ids_a & ids_b}"
    assert all(identifier.startswith("alpha_") for identifier in ids_a)
    assert all(identifier.startswith("beta_") for identifier in ids_b)

    combined = merge(frag_a, frag_b)
    kinematics.validate_scene(combined)


@pytest.mark.parametrize("entry_id", NATIVE_IDS)
def test_every_negative_control_fails_with_declared_reason(entry_id, tmp_path):
    entry = action("get", {"id": entry_id})["entry"]
    checks_mod = runpy.run_path(str(LIBRARY_PATH / entry["files"]["checks"]))
    report = action("verify", {"id": entry_id, "case": "all", "output_dir": tmp_path})
    assert report["ok"] is True
    assert report["status"] == "pass"
    assert report["matches_expected"] is True

    for cname, cspec in checks_mod["CASES"].items():
        row = report["cases"][cname]
        assert {"ok", "status", "coverage", "evidence_path", "reason"} <= set(row)
        assert row["evidence_path"] and Path(row["evidence_path"]).is_file()
        assert row["status"] == cspec["expected"]
        assert row["matches_expected"] is True
        if cspec["expected"] == "fail":
            assert cspec["reason"] in (row["reason"] or "")


def test_instantiate_rejects_out_of_range_and_unknown_params():
    with pytest.raises(ValueError, match="out of range"):
        instantiate("native.captured-hinge", "h_", params={"pin_radius_mm": 0.1})
    with pytest.raises(ValueError, match="out of range"):
        instantiate("native.captured-hinge", "h_", params={"pin_radius_mm": 99.0})
    with pytest.raises(ValueError, match="out of range"):
        instantiate("native.recessed-double-axis", "s_", params={"ear_gap_mm": 2.0})
    with pytest.raises(ValueError, match="out of range"):
        instantiate("native.reversible-dock", "d_", params={"gate_width_mm": 10.0})
    with pytest.raises(ValueError, match="Unknown parameter"):
        instantiate("native.captured-hinge", "h_", params={"nonexistent_mm": 1.0})
    with pytest.raises(ValueError, match="finite number"):
        instantiate("native.captured-hinge", "h_", params={"pin_radius_mm": float("nan")})


def test_instantiate_at_port_aligns_position_axis_and_ref():
    target_pos = [40.0, -15.0, 22.0]
    target_axis = [1.0, 0.0, 0.0]
    target_ref = [0.0, 1.0, 0.0]
    frag = instantiate(
        "native.captured-hinge",
        prefix="p_",
        at_port={
            "port": "mount",
            "position": target_pos,
            "axis": target_axis,
            "ref": target_ref,
        },
    )
    entry_mod = runpy.run_path(str(LIBRARY_PATH / "native" / "captured_hinge" / "entry.py"))
    port = entry_mod["PORTS"]["mount"]
    tf = np.asarray(kinematics.evaluate(frag)["transforms"]["p_fork"], dtype=float)
    world_pos = tf[:3, :3] @ np.asarray(port["position"]) + tf[:3, 3]
    world_axis = tf[:3, :3] @ np.asarray(port["axis"])
    world_ref = tf[:3, :3] @ np.asarray(port["ref"])
    assert world_pos == pytest.approx(target_pos, abs=1e-6)
    assert world_axis == pytest.approx(target_axis, abs=1e-6)
    assert world_ref == pytest.approx(target_ref, abs=1e-6)


def test_merge_detects_and_lists_id_conflicts():
    a = instantiate("native.captured-hinge", prefix="same_")
    b = instantiate("native.captured-hinge", prefix="same_")
    with pytest.raises(ValueError, match="ID conflict") as excinfo:
        merge(a, b)
    message = str(excinfo.value)
    assert "same_fork" in message
    assert "same_fold" in message


def test_library_files_enter_cache_fingerprint_and_source_snapshot(tmp_path):
    relocated = tmp_path / "lib"
    shutil.copytree(LIBRARY_PATH, relocated, ignore=shutil.ignore_patterns("__pycache__"))

    project_dir = tmp_path / "proj"
    project_dir.mkdir()
    scene_file = project_dir / "scene.py"
    scene_file.write_text(
        "from mechharness.mechanism_library import instantiate\n"
        "def build():\n"
        f"    return instantiate('native.captured-hinge', 'h_', library_path={str(relocated)!r})\n",
        encoding="utf-8",
    )

    out_dir = tmp_path / "cache_build"
    first = backend.build_scene(scene_file, out_dir)
    lib_files = first["metadata"]["source"].get("library_files") or []
    rel_names = {item["relative"] for item in lib_files}
    assert rel_names == {
        "native/captured_hinge/entry.py",
        "native/captured_hinge/checks.py",
    }

    # Identical inputs hit cache cleanly.
    second = backend.build_scene(scene_file, out_dir)
    assert second == first

    # Editing checks.py invalidates the cache key.
    checks_path = relocated / "native" / "captured_hinge" / "checks.py"
    checks_path.write_text(checks_path.read_text(encoding="utf-8") + "\n# touch checks\n", encoding="utf-8")
    third = backend.build_scene(scene_file, out_dir)
    assert third["metadata"]["cache_key"] != first["metadata"]["cache_key"]

    # Editing entry.py also invalidates the cache key.
    entry_path = relocated / "native" / "captured_hinge" / "entry.py"
    entry_path.write_text(entry_path.read_text(encoding="utf-8") + "\n# touch entry\n", encoding="utf-8")
    fourth = backend.build_scene(scene_file, out_dir)
    assert fourth["metadata"]["cache_key"] != third["metadata"]["cache_key"]

    # Runtime.build snapshots both entry.py and checks.py alongside the project source.
    runtime = Runtime(tmp_path / "wb")
    runtime.project("create", name="Snapshot test", project_id="snap")
    built = runtime.build("snap", scene_file)
    snap_root = Path(built["output_dir"]) / "source" / "_library" / "native" / "captured_hinge"
    assert (snap_root / "entry.py").is_file()
    assert (snap_root / "checks.py").is_file()


def test_two_hinges_example_passes_and_same_prefix_conflicts(tmp_path):
    mod = runpy.run_path(str(REPO / "examples" / "two_hinges" / "build.py"))
    report = mod["verify"](tmp_path / "two_hinges")

    assert report["status"] == "pass"
    for side in ("left", "right"):
        assert report["hinges"][side]["pin_fit"]["status"] == "pass", report["hinges"][side]["pin_fit"]
        assert report["hinges"][side]["trajectory"]["status"] == "pass", report["hinges"][side]["trajectory"]
    assert report["conflict_negative"]["raised"] is True
    assert "dup_fork" in report["conflict_negative"]["error"]

    with pytest.raises(ValueError, match="dup_fork"):
        mod["build_conflicting"]()
