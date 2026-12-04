"""Named 1D form curves driven by cubic Hermite interpolation and smoothstep easing."""

from __future__ import annotations

from collections.abc import Sequence
from typing import overload

import numpy as np
from scipy.interpolate import CubicHermiteSpline


@overload
def ease(a: float, b: float, u: float) -> float: ...


@overload
def ease(a: float, b: float, u: np.ndarray) -> np.ndarray: ...


def ease(a: float, b: float, u: float | np.ndarray) -> float | np.ndarray:
    """Cubic smoothstep transition from 0 at ``u <= a`` to 1 at ``u >= b``."""
    arr = np.asarray(u, dtype=float)
    span = float(b) - float(a)
    if abs(span) < 1e-12:
        out = np.where(arr >= float(b), 1.0, 0.0)
    else:
        t = np.clip((arr - float(a)) / span, 0.0, 1.0)
        out = t * t * (3.0 - 2.0 * t)
    if np.ndim(u) == 0:
        return float(out)
    return out


class FormCurve:
    """Named cubic Hermite profile ``u -> value`` clamped to endpoint values outside its knots.

    Each knot is ``(u, value, slope)`` where ``u`` is a monotonic proportion along the part.
    """

    def __init__(
        self,
        name: str,
        knots: Sequence[tuple[float, float, float]],
        doc: str = "",
    ) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("FormCurve name must be a non-empty string")
        if len(knots) < 2:
            raise ValueError(f"FormCurve {name!r} requires at least 2 knots, got {len(knots)}")

        cleaned: list[tuple[float, float, float]] = []
        for idx, knot in enumerate(knots):
            if len(knot) != 3:
                raise ValueError(f"FormCurve {name!r} knot {idx} must be (u, value, slope), got {knot!r}")
            u_val, y_val, slope = float(knot[0]), float(knot[1]), float(knot[2])
            if not (np.isfinite(u_val) and np.isfinite(y_val) and np.isfinite(slope)):
                raise ValueError(f"FormCurve {name!r} knot {idx} contains non-finite values: {knot!r}")
            if cleaned and u_val <= cleaned[-1][0]:
                raise ValueError(
                    f"FormCurve {name!r} knot u values must be strictly increasing "
                    f"(knot {idx}: {u_val} <= {cleaned[-1][0]})"
                )
            cleaned.append((u_val, y_val, slope))

        self.name = name.strip()
        self.knots: tuple[tuple[float, float, float], ...] = tuple(cleaned)
        self.doc = str(doc).strip()

        us = [k[0] for k in cleaned]
        ys = [k[1] for k in cleaned]
        slopes = [k[2] for k in cleaned]
        self._u_min = us[0]
        self._u_max = us[-1]
        self._spline = CubicHermiteSpline(us, ys, slopes)
        self._deriv = self._spline.derivative()

    @property
    def domain(self) -> tuple[float, float]:
        """Return ``(u_min, u_max)`` covered by the curve knots."""
        return (self._u_min, self._u_max)

    @overload
    def __call__(self, u: float) -> float: ...

    @overload
    def __call__(self, u: np.ndarray) -> np.ndarray: ...

    def __call__(self, u: float | np.ndarray) -> float | np.ndarray:
        """Evaluate the curve at ``u``, clamping out-of-range ``u`` to endpoint values."""
        arr = np.asarray(u, dtype=float)
        clipped = np.clip(arr, self._u_min, self._u_max)
        val = self._spline(clipped)
        if np.ndim(u) == 0:
            return float(val)
        return np.asarray(val, dtype=float)

    def derivative(self, u: float | np.ndarray) -> float | np.ndarray:
        """Evaluate ``d(value)/du`` at ``u`` (0 outside the knot domain)."""
        arr = np.asarray(u, dtype=float)
        clipped = np.clip(arr, self._u_min, self._u_max)
        d = np.asarray(self._deriv(clipped), dtype=float)
        outside = (arr < self._u_min) | (arr > self._u_max)
        d = np.where(outside, 0.0, d)
        if np.ndim(u) == 0:
            return float(d)
        return d

    def describe(self) -> str:
        """Return a concise human-readable one-line summary of the curve and its knots."""
        us = [k[0] for k in self.knots]
        ys = [k[1] for k in self.knots]
        u_span = max(us[-1] - us[0], 1e-9)
        y_span = max(max(ys) - min(ys), 1e-9)

        parts: list[str] = []
        for u_val, y_val, slope in self.knots:
            ns = slope * u_span / y_span
            if abs(slope) < 1e-6 or abs(ns) < 0.08:
                trend = "平"
            elif ns >= 1.2:
                trend = f"陡升({slope:+.4g})"
            elif ns > 0:
                trend = f"缓升({slope:+.4g})"
            elif ns <= -1.2:
                trend = f"陡降({slope:.4g})"
            else:
                trend = f"缓降({slope:.4g})"
            parts.append(f"{u_val:.2f}→{y_val:.4g} {trend}")

        summary = f"{self.name}: " + ", ".join(parts)
        if self.doc:
            summary += f" ({self.doc})"
        return summary

    def __repr__(self) -> str:
        return f"FormCurve(name={self.name!r}, knots={len(self.knots)}, domain={self.domain})"
