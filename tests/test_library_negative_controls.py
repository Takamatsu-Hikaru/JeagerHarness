"""Library verify honours case, resolves files in its own directory and judges
negative controls by their declared reason rather than by status alone."""

import runpy
import shutil
import sys
from pathlib import Path

import pytest

from mechharness.mechanism_library import LIBRARY_PATH, action


NATIVE = LIBRARY_PATH / "native"
DOCK_NEGATIVES = {"premature_insertion", "partly_seated_gate_closure", "off_seat_datum", "locked_withdrawal_probe"}


def _relocated(tmp_path):
    destination = tmp_path / "relocated library"
    shutil.copytree(LIBRARY_PATH, destination, ignore=shutil.ignore_patterns("__pycache__"))
    return destination


def test_dock_verify_honours_case_with_the_common_result_shape(tmp_path):
    bad = action("verify", {"id": "native.reversible-dock", "case": "bad", "output_dir": tmp_path / "bad"})
    # Before: case was ignored and the full nominal verdict "pass" came back.
    assert bad["status"] == "fail"
    assert bad["matches_expected"] is True
    assert set(bad["cases"]) == set(bad["expected"]) == DOCK_NEGATIVES
    for name, row in bad["cases"].items():
        assert row["status"] == "fail" and row["matches_expected"], (name, row)
    witness = bad["cases"]["premature_insertion"]["observed"]["witnesses"][0]
    assert (witness["a"], witness["b"]) == ("tongue", "gate") and witness["overlap_mm3"] == pytest.approx(30)
    assert {m["mate"] for m in bad["cases"]["off_seat_datum"]["observed"]["failing_mates"]} == {"seat_0", "seat_1", "seat_2"}

    single = action("verify", {"id": "native.reversible-dock", "case": "locked_withdrawal_probe"})
    assert set(single["cases"]) == {"locked_withdrawal_probe"}
    assert single["status"] == "fail" and single["matches_expected"] is True

    nominal = action("verify", {"id": "native.reversible-dock", "case": "nominal"})
    assert nominal["status"] == "pass" and nominal["matches_expected"] is True
    assert set(nominal["cases"]) == {"nominal"}
    with pytest.raises(ValueError, match="case must be one of"):
        action("verify", {"id": "native.reversible-dock", "case": "withdrawn"})


def test_dock_files_resolve_in_the_relocated_library_and_a_wrong_reason_is_not_a_match(tmp_path):
    library = _relocated(tmp_path)
    entry = library / "native" / "reversible_dock" / "entry.py"
    source = entry.read_text(encoding="utf-8")
    # A gate wider than its housing slot: insertion with the gate down still
    # fails, but now also because the gate overlaps the housing.
    assert "gate = Pos(0, 0, 1) * Box(2, gate_width, 3)" in source
    entry.write_text(source.replace("Box(2, gate_width, 3)", "Box(2, 7, 3)"), encoding="utf-8")
    report = action("verify", {"id": "native.reversible-dock", "case": "premature_insertion",
                               "library_path": library, "output_dir": tmp_path / "out"})
    row = report["cases"]["premature_insertion"]
    assert report["status"] == row["status"] == "fail"
    assert report["matches_expected"] is False
    assert ("housing", "gate") in {(w["a"], w["b"]) for w in row["observed"]["witnesses"]}


def test_hinge_negative_with_an_incidental_overlap_does_not_match(tmp_path):
    library = _relocated(tmp_path)
    # The pre-fix counterexample kept the pin head, which then sits inside the
    # lower ear: support loss is present, but so is a fork/pin solid overlap.
    checks = library / "native" / "captured_hinge" / "checks.py"
    checks.write_text(checks.read_text(encoding="utf-8").replace('"pin_head": False', '"pin_head": True'),
                      encoding="utf-8")
    report = action("verify", {"id": "native.captured-hinge", "case": "all", "library_path": library})
    bad = report["cases"]["bad"]
    assert bad["pin_fit"]["summary"]["first_issue"]["reasons"] == ["insufficient_engaged_support_bands"]
    assert bad["motion"]["status"] == "fail"
    assert report["negative_controls"]["bad"] == {"matched": True, "other_checks_pass": False, "failing_rows": [
        {"support": "fork", "status": "fail", "reasons": ["insufficient_engaged_support_bands"]}]}
    assert report["matches_expected"] is False
    assert report["status"] == "fail"


def test_recessed_negative_with_an_incidental_collision_does_not_match(tmp_path):
    library = _relocated(tmp_path)
    entry = library / "native" / "recessed_double_axis" / "entry.py"
    # Withdrawn trunnion plus a lug on the arm socket that overlaps the pivot
    # at every pose: the declared pivot support loss is still the first issue.
    source = entry.read_text(encoding="utf-8")
    target = "    socket = (eye + limb) - along_x(horizontal_bore, socket_start - 0.2, socket_start + socket_span + 0.2)"
    assert target in source
    entry.write_text(
        source.replace(
            target,
            target + "\n    if horizontal_withdrawal_mm > 0:\n        socket = socket + Pos(6, 0, 2.2) * Box(0.6, 0.6, 0.6)",
        ),
        encoding="utf-8",
    )
    report = action("verify", {"id": "native.recessed-double-axis", "case": "all", "library_path": library})
    row = report["cases"]["bad"]
    assert row["horizontal"]["summary"]["first_issue"]["support"] == "pivot"
    assert row["trajectory"]["status"] == "fail"
    assert report["negative_controls"]["bad"]["matched"] is True
    assert report["negative_controls"]["bad"]["other_checks_pass"] is False
    assert report["matches_expected"] is False
    assert report["status"] == "fail"


def test_native_siblings_load_by_path_even_when_another_assembly_is_imported(monkeypatch):
    hinge = runpy.run_path(str(NATIVE / "captured_hinge" / "entry.py"))
    impostor = type(sys)("entry")
    impostor.__dict__.update(build_parts=hinge["build_parts"])
    monkeypatch.syspath_prepend(str(NATIVE / "captured_hinge"))
    monkeypatch.setitem(sys.modules, "entry", impostor)
    # Each entry loads its own sibling by path even when sys.modules["entry"] is shadowed.
    shoulder = runpy.run_path(str(NATIVE / "recessed_double_axis" / "entry.py"))["build_parts"](
        horizontal_withdrawal_mm=4.0
    )
    pin = next(i for i in shoulder["instances"] if i["id"] == "horizontal_pin")
    assert pin["pose"]["position"] == [4.0, 0, 0]
    monkeypatch.setitem(sys.modules, "entry", type(sys)("entry"))
    withdrawn = runpy.run_path(str(NATIVE / "captured_hinge" / "entry.py"))["build_parts"](
        pin_axial_shift_mm=4.0, pin_head=False
    )
    assert next(i for i in withdrawn["instances"] if i["id"] == "pin")["pose"]["position"] == [0, 0, 4.0]
    assert sys.modules["entry"].__dict__.get("build_parts") is None
