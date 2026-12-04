"""Tests for mechharness.form.curves (ease and FormCurve)."""

from __future__ import annotations

import numpy as np
import pytest

from mechharness.form.curves import FormCurve, ease


def test_ease_smoothstep_boundaries_and_monotonicity() -> None:
    assert ease(0.2, 0.8, 0.0) == pytest.approx(0.0)
    assert ease(0.2, 0.8, 0.2) == pytest.approx(0.0)
    assert ease(0.2, 0.8, 0.5) == pytest.approx(0.5)
    assert ease(0.2, 0.8, 0.8) == pytest.approx(1.0)
    assert ease(0.2, 0.8, 1.2) == pytest.approx(1.0)

    xs = np.linspace(0.2, 0.8, 25)
    ys = ease(0.2, 0.8, xs)
    assert np.all(np.diff(ys) >= -1e-12)


def test_form_curve_knot_values_slopes_and_clamping() -> None:
    knots = [
        (-0.20, 40.0, 0.0),
        (0.19, 40.9, 0.0),
        (0.64, 25.2, -56.0),
        (0.81, 15.9, -34.0),
    ]
    curve = FormCurve("roof", knots, doc="Upper crown profile")

    # Exact values and derivatives at every knot (both analytical and finite-difference)
    eps = 1e-5
    for idx, (u, val, slope) in enumerate(knots):
        assert curve(u) == pytest.approx(val, abs=1e-9)
        assert curve.derivative(u) == pytest.approx(slope, abs=1e-6)
        if 0 < idx < len(knots) - 1:
            fd = (curve(u + eps) - curve(u - eps)) / (2.0 * eps)
            assert fd == pytest.approx(slope, abs=1e-3)

    # Clamping outside knot domain returns exact endpoint values
    assert curve(-1.5) == pytest.approx(40.0)
    assert curve(2.5) == pytest.approx(15.9)
    assert curve.derivative(-1.5) == pytest.approx(0.0)
    assert curve.derivative(2.5) == pytest.approx(0.0)

    # Vectorised evaluation matches scalar evaluation
    us = np.array([-0.5, 0.19, 0.64, 1.2])
    vals = curve(us)
    assert vals.shape == (4,)
    assert vals[0] == pytest.approx(40.0)
    assert vals[1] == pytest.approx(40.9)
    assert vals[2] == pytest.approx(25.2)
    assert vals[3] == pytest.approx(15.9)


def test_form_curve_describe_contains_name_and_trends() -> None:
    curve = FormCurve(
        "roof",
        [(0.19, 40.9, 0.0), (0.64, 25.2, -56.0), (0.81, 15.9, -34.0)],
        doc="Crown height along length",
    )
    desc = curve.describe()
    assert "roof" in desc
    assert "0.19" in desc
    assert "平" in desc
    assert "陡降" in desc
    assert "-56" in desc


def test_form_curve_rejects_invalid_knots() -> None:
    with pytest.raises(ValueError, match="at least 2 knots"):
        FormCurve("bad", [(0.0, 1.0, 0.0)])

    with pytest.raises(ValueError, match="strictly increasing"):
        FormCurve("bad", [(0.5, 1.0, 0.0), (0.5, 2.0, 0.0)])

    with pytest.raises(ValueError, match="non-empty"):
        FormCurve("  ", [(0.0, 0.0, 0.0), (1.0, 1.0, 0.0)])
