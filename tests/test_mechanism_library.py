import json
import shutil
from pathlib import Path

import pytest

from mechharness.mechanism_library import LIBRARY_PATH, action


def test_relocated_catalog_keeps_importable_open_asset(tmp_path):
    destination = tmp_path / "relocated library"
    shutil.copytree(LIBRARY_PATH, destination)

    found = action("search", {"query": "滑轨", "tier": "inspected_asset", "library_path": destination})
    assert [entry["id"] for entry in found["entries"]] == ["freecad.lm8uu"]
    details = action("get", {"id": "freecad.lm8uu", "library_path": destination})["entry"]
    assert details["source"]["license"] == "CC-BY-3.0"
    assert all((destination / file).is_file() for file in details["files"].values())

    measured = action("verify", {"id": "freecad.lm8uu", "library_path": destination})
    assert measured["status"] == "pass"
    assert measured["solid_count"] == 1
    assert measured["extent_mm"] == pytest.approx((15.0, 15.0, 24.0))
    assert measured["nominal_bore_faces"][0]["diameter_mm"] == pytest.approx(8)

    reference = action("verify", {"id": "reference.g1-inset-dual-axis", "library_path": destination})
    assert reference["status"] == "not_checked"


def test_captured_hinge_distinguishes_nominal_from_withdrawn_pin(tmp_path):
    report = action("verify", {"id": "native.captured-hinge", "case": "all", "output_dir": tmp_path})

    assert report["status"] == "pass"
    assert report["matches_expected"]
    nominal = report["cases"]["nominal"]
    assert nominal["status"] == "pass"
    assert nominal["motion"]["status"] == "pass"
    assert {row["matching_bands"] for row in nominal["pin_fit"]["results"] if row["support"] == "fork"} == {2}
    assert Path(nominal["motion"]["evidence_path"]).is_file()
    assert Path(nominal["pin_fit_evidence_path"]).is_file()

    bad = report["cases"]["bad"]
    assert bad["status"] == "fail"
    assert {mode["status"] for mode in bad["mode_mates"].values()} == {"pass"}
    first_issue = bad["pin_fit"]["summary"]["first_issue"]
    assert first_issue["support"] == "fork"
    assert first_issue["matching_bands"] == 1
    assert first_issue["required_bands"] == 2
    assert first_issue["reasons"] == ["insufficient_engaged_support_bands"]
    # The counterexample fails only for the declared reason: no incidental overlap.
    assert bad["motion"]["status"] == "pass"
    assert report["negative_controls"]["bad"]["matched"] and report["negative_controls"]["bad"]["other_checks_pass"]
    assert report["expected"]["bad"]["support"] == "fork"


@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("收纳", [
            "native.recessed-double-axis",
            "reference.g1-inset-dual-axis",
            "reference.demo3-hatch-stowed-head",
            "reference.demo3-folding-foot-slab",
            "reference.demo3-toe-flap",
            "reference.demo3-sliding-fist",
        ]),
        ("翻折", [
            "native.captured-hinge",
            "native.recessed-double-axis",
            "reference.g1-inset-dual-axis",
            "reference.boxee-snap-latch",
            "reference.joint-schematics",
            "reference.demo3-flip-crank",
            "reference.demo3-u-channel",
            "reference.demo3-hatch-stowed-head",
            "reference.demo3-folding-foot-slab",
            "reference.demo3-toe-flap",
        ]),
        ("滑动遮盖", [
            "reference.demo3-sliding-band",
        ]),
        ("关节换位", [
            "reference.demo3-flip-crank",
        ]),
        ("单向限位", [
            "reference.demo3-u-channel",
        ]),
        ("可拆", [
            "native.reversible-dock",
            "reference.demo3-removable-helmet",
        ]),
        ("两轴关节", [
            "native.recessed-double-axis",
            "reference.g1-inset-dual-axis",
            "reference.demo3-cap-clevis",
        ]),
        ("末端切换", [
            "reference.demo3-roll-sleeve",
            "reference.demo3-folding-foot-slab",
            "reference.demo3-toe-flap",
            "reference.demo3-sliding-fist",
        ]),
        ("直线导向", [
            "native.reversible-dock",
            "freecad.lm8uu",
            "reference.bosl2-dovetail",
            "reference.demo3-sliding-band",
            "reference.demo3-sliding-fist",
        ]),
        ("同步联动", [
            "reference.bosl2-gears",
            "reference.fourbar-pmks",
        ]),
        ("轴向止脱", [
            "native.captured-hinge",
            "native.recessed-double-axis",
            "native.reversible-dock",
            "reference.boxee-snap-latch",
            "reference.twisty-snap-rotation",
        ]),
        ("轴向旋转", [
            "reference.twisty-snap-rotation",
            "reference.demo3-roll-sleeve",
        ]),
    ],
)
def test_search_by_use_tag(tag, expected):
    result = action("search", {"query": tag})
    assert result["status"] == "pass"
    assert result["count"] == len(expected)
    assert [entry["id"] for entry in result["entries"]] == expected
    assert all(tag in entry["uses"] for entry in result["entries"])


def test_catalog_uses_and_external_evidence_level():
    catalog = json.loads((LIBRARY_PATH / "catalog.json").read_text(encoding="utf-8"))
    vocabulary = set(catalog["use_tags"])
    hits = action("search")["entries"]
    assert len({hit["id"] for hit in hits}) == len(catalog["entries"])
    assert all(hit["uses"] and set(hit["uses"]) <= vocabulary for hit in hits)
    assert {tag for hit in hits for tag in hit["uses"]} == vocabulary
    assert not action("search", {"query": "可拆", "tier": "inspected_asset"})["entries"]

    demo_entries = action("search", {"query": "demo3", "tier": "reference"})["entries"]
    assert len(demo_entries) == 10
    for hit in demo_entries:
        details = action("get", {"id": hit["id"]})["entry"]
        assert details["status"] == "demo 级，未做反例"
        assert details["source"]["path"] and details["source"]["functions"]
        assert details["coverage"]
        assert action("verify", {"id": hit["id"]})["status"] == "not_checked"


def test_search_still_handles_catalog_without_use_tags(tmp_path):
    legacy_entry = {"id": "reference.old", "title": "小试件", "tier": "reference",
                    "tags": ["测试"], "summary": "目录迁移前的条目"}
    (tmp_path / "catalog.json").write_text(
        json.dumps({"schema": "mechharness.mechanism_library/v1", "entries": [legacy_entry]}),
        encoding="utf-8",
    )
    result = action("search", {"query": "测试", "library_path": tmp_path})
    assert result["entries"] == [legacy_entry]
