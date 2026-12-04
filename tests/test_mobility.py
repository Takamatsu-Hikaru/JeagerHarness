import math

from mechharness.mobility import review_mobility


def test_port_constraint_removes_one_of_two_tree_coordinates():
    scene = {
        "definitions": [{"id": "piece", "ports": {"p": {"position": [0, 0, 0], "axis": [0, 0, 1]}}}],
        "instances": [{"id": name, "definition_id": "piece"} for name in ("base", "x_body", "y_body")],
        "relations": [
            {"id": name, "type": "prismatic", "parent": "base", "child": part, "axis": axis}
            for name, part, axis in (("x", "x_body", [1, 0, 0]), ("y", "y_body", [0, 1, 0]))
        ],
        "mates": [{"id": "mate", "type": "coincident", "a": "base.p", "b": "x_body.p"}],
        "modes": [{"id": "seated", "mates": ["mate"]}],
    }
    # The scene declares a mate, so the open-tree count without a mode is not the mechanism's
    # mobility; it used to report "pass" for 2 here by silently ignoring the mate.
    unmoded = review_mobility(scene, {"expected_dof": 2})
    assert unmoded["status"] == "not_checked" and unmoded["summary"]["declared_mates"] == ["mate"]
    del scene["mates"], scene["modes"]
    assert review_mobility(scene, {"expected_dof": 2})["status"] == "pass"
    scene["mates"] = [{"id": "mate", "type": "coincident", "a": "base.p", "b": "x_body.p"}]
    scene["modes"] = [{"id": "seated", "mates": ["mate"]}]
    seated = review_mobility(scene, {"mode": "seated", "expected_dof": 1})
    assert seated["status"] == "pass" and seated["summary"]["constraint_rank"] == 1
    assert review_mobility(scene, {"mode": "seated", "expected_dof": 2})["status"] == "fail"
    scene["mates"][0]["type"] = "rigid"
    assert review_mobility(scene, {"mode": "seated", "expected_dof": 1})["status"] == "not_checked"


def four_bar(scale=1.0):
    """Planar crank-rocker closed by a coincident mate; one degree of freedom when the loop is closed."""
    g, c, k, r = 40 * scale, 15 * scale, 40 * scale, 30 * scale
    a = 1.0
    cx, cy = c * math.cos(a), c * math.sin(a)
    dx, dy = g - cx, -cy
    d = math.hypot(dx, dy)
    along = (k * k - r * r + d * d) / (2 * d)
    h = math.sqrt(k * k - along * along)
    bx, by = cx + along * dx / d - h * dy / d, cy + along * dy / d + h * dx / d
    rocker = math.atan2(by, bx - g)
    coupler = math.atan2(by - cy, bx - cx) - a
    return {
        "definitions": [{"id": "g", "ports": {}}, {"id": "crank", "ports": {}},
                        {"id": "coupler", "ports": {"end": {"position": [k, 0, 0], "axis": [0, 0, 1]}}},
                        {"id": "rocker", "ports": {"end": {"position": [r, 0, 0], "axis": [0, 0, 1]}}}],
        "instances": [{"id": n, "definition_id": n} for n in ("g", "crank", "coupler", "rocker")],
        "relations": [{"id": "j_crank", "type": "revolute", "parent": "g", "child": "crank"},
                      {"id": "j_rocker", "type": "revolute", "parent": "g", "child": "rocker", "origin": [g, 0, 0]},
                      {"id": "j_coupler", "type": "revolute", "parent": "crank", "child": "coupler", "origin": [c, 0, 0]}],
        "mates": [{"id": "close", "type": "coincident", "a": "coupler.end", "b": "rocker.end"}],
        "modes": [{"id": "loop", "mates": ["close"], "drivers": {"j_crank": a, "j_rocker": rocker, "j_coupler": coupler}}],
    }


def test_four_bar_without_mode_is_not_checked():
    scene = four_bar()
    assert review_mobility(scene, {"mode": "loop", "expected_dof": 1})["status"] == "pass"
    result = review_mobility(scene, {"expected_dof": 3})
    assert result["status"] == "not_checked"
    assert result["coverage"]["closure"] == "not_checked"


def test_rank_tolerance_scales_with_the_mechanism():
    # The same four-bar at micrometre scale: its constraint Jacobian is a million times smaller, so a
    # fixed 1e-4 cut-off would discard both closure rows and report 3 DOF.
    small = review_mobility(four_bar(1e-6), {"mode": "loop", "expected_dof": 1})
    assert small["status"] == "pass", small["summary"]
    assert small["summary"]["constraint_rank"] == 2 and small["summary"]["rank_threshold_kind"] == "relative"
    large = review_mobility(four_bar(1e4), {"mode": "loop", "expected_dof": 1})
    assert large["status"] == "pass", large["summary"]
    explicit = review_mobility(four_bar(1e-6), {"mode": "loop", "expected_dof": 1, "rank_tolerance": 1e-4})
    assert explicit["status"] == "fail" and explicit["summary"]["rank_threshold_kind"] == "absolute"
