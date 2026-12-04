"""A boolean that fails must never be reported as zero interference."""

import pytest

from mechharness import backend


class _Raises:
    """A shape whose high-level intersect fails, as build123d does on a null boolean result."""

    def __init__(self, shape):
        self.wrapped = shape.wrapped

    def intersect(self, other):
        raise ValueError("Null TopoDS_Shape object")


def _boxes():
    from build123d import Box, Pos

    return Box(10, 10, 10), Pos(5, 0, 0) * Box(10, 10, 10)


def _fake_common(mode):
    from OCP.TopoDS import TopoDS_Shape

    class Fake:
        def __init__(self, *args):
            pass

        def SetArguments(self, value):
            pass

        def SetTools(self, value):
            pass

        def SetRunParallel(self, value):
            pass

        def SetFuzzyValue(self, value):
            pass

        def Build(self):
            if mode == "build-error":
                raise RuntimeError("injected")

        def IsDone(self):
            return mode != "not-done"

        def HasErrors(self):
            return mode == "has-errors"

        def Shape(self):
            return TopoDS_Shape()          # null shape: zero mass

    return Fake


def test_fallback_gives_the_real_overlap_when_the_high_level_boolean_raises():
    a, b = _boxes()
    assert backend._intersection_volume(_Raises(a), b) == pytest.approx(500.0, rel=1e-6)


def test_disjoint_solids_still_measure_zero():
    from build123d import Box, Pos

    assert backend._intersection_volume(Box(4, 4, 4), Pos(20, 0, 0) * Box(4, 4, 4)) == 0.0
    assert backend._occ_common_volume(Box(4, 4, 4), Pos(20, 0, 0) * Box(4, 4, 4)) == 0.0


@pytest.mark.parametrize("mode", ["done-null", "build-error", "has-errors", "not-done"])
def test_failed_boolean_is_an_error_not_zero(monkeypatch, mode):
    import OCP.BRepAlgoAPI

    a, b = _boxes()
    monkeypatch.setattr(OCP.BRepAlgoAPI, "BRepAlgoAPI_Common", _fake_common(mode))
    with pytest.raises(backend.BooleanFailure):
        backend._intersection_volume(_Raises(a), b)
