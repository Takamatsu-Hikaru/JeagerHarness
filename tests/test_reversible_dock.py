import runpy
from pathlib import Path

import pytest


def test_prismatic_dock_has_a_verified_route_and_directional_lock(tmp_path):
    method = Path(__file__).resolve().parents[1] / "examples" / "reversible_dock" / "verify.py"
    result = runpy.run_path(str(method))["verify"](tmp_path)
    assert result["status"] == "pass"
    assert result["matches_expected"]
    assert {name for name, row in result["cases"].items() if row["matches_expected"]} == {
        "nominal", "premature_insertion", "partly_seated_gate_closure", "off_seat_datum", "locked_withdrawal_probe"}
    assert result["removed_axial_gap_mm"] == pytest.approx(2)
    assert result["assembly_clearance"]["summary"]["min_proved_clearance_mm"] > .05
    assert result["assembly_clearance"]["summary"]["unresolved_count"] == 0
    assert result["disassembly_clearance"]["summary"]["unresolved_count"] == 0
    witness = result["blocked_insertion"]["summary"]["first_collision"]
    assert (witness["a"], witness["b"]) == ("tongue", "gate")
    assert witness["midpoint_s"] == pytest.approx(.75)
    assert witness["overlap_mm3"] == pytest.approx(30)
    assert result["locked_probe"]["summary"]["first_collision"]["overlap_mm3"] == pytest.approx(12)
    assert result["released_probe"]["status"] == "pass"
    assert result["mode_sequences"]["assemble"]["event"]["engage"] == ["seat_0", "seat_1", "seat_2"]
    assert result["mode_sequences"]["disassemble"]["event"]["drivers"] == {"slide": 0, "lift": 6}
