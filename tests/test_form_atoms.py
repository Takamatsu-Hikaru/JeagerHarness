"""Tests for the three form-library atomic parts: frustum-interlock, stepped-block, mirror-twin."""

from __future__ import annotations

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import manifold3d as md
import pytest
from PIL import Image

from mechharness.form.combine import seam
from mechharness.form.curves import FormCurve
from mechharness.vision import render_views

REPO_ROOT = Path(__file__).resolve().parents[1]
FORM_LIB = REPO_ROOT / "methods" / "form-library"


def _load_mod(slug: str, filename: str):
    path = FORM_LIB / slug / filename
    assert path.is_file(), f"Missing {path}"
    spec = spec_from_file_location(f"_test_form_{slug.replace('-', '_')}_{filename[:-3]}", path)
    assert spec is not None and spec.loader is not None
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _assert_unified_envelope(res: dict) -> None:
    for key in ("ok", "status", "coverage", "evidence_path", "reason"):
        assert key in res, f"Missing unified result key {key!r}"
    assert res["ok"] is True
    assert res["status"] in ("pass", "fail", "not_checked", "error")
    assert Path(res["evidence_path"]).is_file()


# ---------------------------------------------------------------------------
# 1. frustum-interlock
# ---------------------------------------------------------------------------

def test_frustum_interlock_curves_and_nominal_seam(tmp_path: Path) -> None:
    entry = _load_mod("frustum-interlock", "entry.py")
    checks = _load_mod("frustum-interlock", "checks.py")

    curves = entry.CURVES()
    assert 1 <= len(curves) <= 6
    for c in curves:
        assert isinstance(c, FormCurve)
        assert c.name
        assert c.doc

    parts = entry.build()
    assert set(parts) == {"lower", "upper"}
    for solid in parts.values():
        assert solid.status() == md.Error.NoError
        assert solid.volume() > 0.0

    side_seam = seam(parts["lower"], parts["upper"], tol=0.5, view="side", side_filter="neg_y")
    assert len(side_seam["lines"]) >= 1
    assert side_seam["lines"][0]["kind"] == "intersection"

    res = checks.run("nominal", tmp_path / "fi_nominal", run_glance=True)
    _assert_unified_envelope(res)
    assert res["status"] == "pass", f"Expected nominal pass, got: {res}"
    assert res["seam_eval"]["rear_level"] is True
    assert res["seam_eval"]["post_descending"] is True
    assert res["glance_eval"]["passed"] is True


def test_frustum_interlock_negative_no_inset(tmp_path: Path) -> None:
    checks = _load_mod("frustum-interlock", "checks.py")
    res = checks.run("no_inset", tmp_path / "fi_no_inset")
    _assert_unified_envelope(res)
    assert res["status"] == "fail"
    assert res["reason"] == "seam_missing_or_degenerate"


def test_frustum_interlock_negative_early_slope_break_glance(tmp_path: Path) -> None:
    checks = _load_mod("frustum-interlock", "checks.py")
    res = checks.run("early_slope_break", tmp_path / "fi_early_break")
    _assert_unified_envelope(res)
    assert res["status"] == "fail"
    assert res["reason"] == "seam_offset"
    assert res["glance_eval"] is not None
    assert res["glance_eval"]["passed"] is False
    assert res["glance_eval"]["max_offset_px"] > 8.0


# ---------------------------------------------------------------------------
# 2. stepped-block
# ---------------------------------------------------------------------------

def test_stepped_block_nominal_and_negative_no_step(tmp_path: Path) -> None:
    entry = _load_mod("stepped-block", "entry.py")
    checks = _load_mod("stepped-block", "checks.py")

    parts = entry.build()
    assert "block" in parts
    assert parts["block"].status() == md.Error.NoError
    assert parts["block"].volume() > 0.0

    nom = checks.run("nominal", tmp_path / "sb_nominal")
    _assert_unified_envelope(nom)
    assert nom["status"] == "pass"
    assert nom["step_eval"]["has_step"] is True
    assert nom["step_eval"]["two_height_levels"] is True

    bad = checks.run("no_step", tmp_path / "sb_no_step")
    _assert_unified_envelope(bad)
    assert bad["status"] == "fail"
    assert bad["reason"] == "无台阶"


# ---------------------------------------------------------------------------
# 3. mirror-twin
# ---------------------------------------------------------------------------

def test_mirror_twin_nominal_and_negative_mirrored_exception(tmp_path: Path) -> None:
    entry = _load_mod("mirror-twin", "entry.py")
    checks = _load_mod("mirror-twin", "checks.py")

    nom = checks.run("nominal", tmp_path / "mt_nominal")
    _assert_unified_envelope(nom)
    assert nom["status"] == "pass"
    assert nom["mirror_eval"]["bbox_symmetric"] is True
    assert nom["mirror_eval"]["bbox_max_error"] < 1e-2
    assert all(e["passed"] for e in nom["mirror_eval"]["exceptions"])

    bad = checks.run("mirrored_exception", tmp_path / "mt_bad")
    _assert_unified_envelope(bad)
    assert bad["status"] == "fail"
    assert bad["reason"] == "exception_mirrored"
    assert any(e["reason"] == "exception_mirrored" for e in bad["mirror_eval"]["exceptions"])

    # Also verify mirroring an external source_entry with a custom exception hole
    sb_entry = _load_mod("stepped-block", "entry.py")
    custom_exc = [
        {
            "name": "right_pin_hole",
            "kind": "hole",
            "target": "block",
            "u_ratio": 0.40,
            "z_ratio": 0.50,
            "radius_ratio": 0.08,
            "depth_ratio": 0.35,
        }
    ]
    meta = entry.build_with_meta(
        source_entry=sb_entry,
        params={"plane": "xz", "plane_offset_ratio": 0.65},
        exceptions=custom_exc,
    )
    eval_ext = checks.verify_mirror_meta(meta, entry)
    assert eval_ext["passed"] is True
    assert eval_ext["bbox_symmetric"] is True


# ---------------------------------------------------------------------------
# 4. Previews verification for all three atoms
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("slug", ["frustum-interlock", "stepped-block", "mirror-twin"])
def test_form_library_previews_present_non_black_and_sized(slug: str) -> None:
    preview_dir = FORM_LIB / slug / "previews"
    for view in ("side", "front", "top", "three_quarter"):
        img_path = preview_dir / f"{view}.png"
        assert img_path.is_file(), f"Missing preview {img_path}"
        assert not render_views.is_black_image(img_path), f"Preview {img_path} is black"
        with Image.open(img_path) as im:
            assert im.size == (512, 512), f"Unexpected size {im.size} for {img_path}"
