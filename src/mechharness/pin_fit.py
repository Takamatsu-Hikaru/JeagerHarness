"""Review physical pin support along a solved revolute joint using native STEP faces."""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import product

import numpy as np

from . import backend, kinematics


@dataclass(frozen=True)
class CylindricalBand:
    radius: float
    axis: np.ndarray
    ends: np.ndarray


def _bounded(value, name, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError(f"invalid {name}: {value!r}")
    return float(value)


def _cylindrical_bands(shape, radius, radius_tolerance, *, bore):
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_IN, TopAbs_REVERSED
    from OCP.gp import gp_Pnt2d

    bands = []
    for solid in shape.solids():
        for face in solid.faces():
            if (face.wrapped.Orientation() == TopAbs_REVERSED) != bore:
                continue
            surface = BRepAdaptor_Surface(face.wrapped)
            if surface.GetType() != GeomAbs_Cylinder:
                continue
            cylinder = surface.Cylinder()
            if abs(cylinder.Radius() - radius) > radius_tolerance:
                continue
            if surface.LastUParameter() - surface.FirstUParameter() < math.tau - 1e-5:
                continue
            origin = np.asarray(cylinder.Location().Coord())
            axis = np.asarray(cylinder.Axis().Direction().Coord())
            # A non-seam trim may interrupt circumferential support. Exclude
            # its entire projected bounding interval, then classify one UV
            # point in each remaining interval. With no trim crossing there,
            # a full-period face cannot change containment around the ring.
            v0, v1 = surface.FirstVParameter(), surface.LastVParameter()
            trims = []
            for edge in face.edges():
                if BRep_Tool.IsClosed_s(edge.wrapped, face.wrapped):
                    continue
                bounds = edge.bounding_box()
                corners = np.array(list(product((bounds.min.X, bounds.max.X),
                                                (bounds.min.Y, bounds.max.Y),
                                                (bounds.min.Z, bounds.max.Z))))
                projected = (corners - origin) @ axis
                trims.append((max(v0, float(projected.min()) - 1e-8), min(v1, float(projected.max()) + 1e-8)))
            u = (surface.FirstUParameter() + surface.LastUParameter()) / 2
            for start, stop in sorted(trims) + [(v1, v1)]:
                if start - v0 > 1e-7:
                    classifier = BRepClass_FaceClassifier(face.wrapped, gp_Pnt2d(u, (start + v0) / 2), 1e-8)
                    if classifier.State() == TopAbs_IN:
                        ends = np.array([origin + axis * v0, origin + axis * start])
                        bands.append(CylindricalBand(float(cylinder.Radius()), axis, ends))
                v0 = max(v0, stop)
    return bands


def _project(bands, transform, origin, axis):
    report = []
    matrix = np.asarray(transform, dtype=float)
    for band in bands:
        v = matrix[:3, :3] @ band.axis
        ends = (band.ends @ matrix[:3, :3].T) + matrix[:3, 3] - origin
        signed = ends @ axis
        offset = np.linalg.norm(ends - signed[:, None] * axis, axis=1)
        report.append({
            "radius_mm": band.radius,
            "interval_mm": sorted(signed.tolist()),
            "max_datum_offset_mm": float(offset.max()),
            "angle_deg": float(np.degrees(np.arctan2(np.linalg.norm(np.cross(v, axis)), abs(v @ axis)))),
        })
    return report


def _select_feature(bands, feature):
    if feature is None:
        return bands
    anchor = np.asarray(feature["anchor_mm"], dtype=float)
    if anchor.shape != (3,) or not np.isfinite(anchor).all():
        raise ValueError("feature.anchor_mm must be a finite point in the part's local coordinates")
    radius = _bounded(feature["search_mm"], "feature.search_mm", positive=True)
    # Select once in part space. A selected feature must remain in the review
    # even when motion takes it away from the joint datum.
    return [band for band in bands if np.linalg.norm(np.cross(anchor - band.ends[0], band.axis)) <= radius]


def _union(intervals):
    output = []
    for low, high in sorted(intervals):
        if high - low <= 1e-9:
            continue
        if output and low <= output[-1][1] + 1e-7:
            output[-1][1] = max(output[-1][1], high)
        else:
            output.append([low, high])
    return output


def review_pin_fit(manifest: dict, spec: dict) -> dict:
    """Quantify engagement and clearance for declared cylindrical support bands."""
    idx = kinematics.validate_scene(manifest)
    joint = idx["joints"].get(spec["joint"])
    if not joint or joint["type"] != "revolute":
        raise ValueError("pin_fit requires an existing revolute joint")
    pin = spec["pin"]
    supports = spec["supports"]
    if not isinstance(supports, list) or not supports:
        raise ValueError("pin_fit requires at least one declared support bore")
    names = [pin["instance"], *(s["instance"] for s in supports)]
    if len(names) != len(set(names)) or any(n not in idx["instances"] for n in names):
        raise ValueError("pin and supports must identify distinct existing instances")
    tolerances = spec.get("tolerances", {})
    offset_limit = _bounded(tolerances.get("max_axis_offset_mm", .03), "max_axis_offset_mm")
    angle_limit = _bounded(tolerances.get("max_axis_angle_deg", .15), "max_axis_angle_deg")
    radius_search = _bounded(tolerances.get("radius_search_mm", .02), "radius_search_mm", positive=True)
    min_radial = _bounded(tolerances.get("min_radial_clearance_mm", 0), "min_radial_clearance_mm")
    pin_radius_tolerance = _bounded(pin.get("radius_tolerance_mm", 0), "pin radius_tolerance_mm")
    shapes = backend.load_shapes(manifest)
    bands = {}
    selectors = {}
    for index, entry in enumerate([pin, *supports]):
        instance = entry["instance"]
        shape = shapes[idx["instances"][instance]["definition_id"]]
        radius = _bounded(entry["radius_mm"], f"{instance} radius_mm", positive=True)
        matching = _cylindrical_bands(shape, radius, radius_search, bore=index != 0)
        feature = entry.get("feature")
        bands[instance] = _select_feature(matching, feature)
        selectors[instance] = {"feature": feature, "radius_matches": len(matching), "selected": len(bands[instance])}
    limits = []
    for support in supports:
        count = support.get("min_bands", 1)
        if type(count) is not int or count < 1:
            raise ValueError("min_bands must be a positive integer")
        limits.append((support["instance"], count,
                       _bounded(support["min_each_band_mm"], "min_each_band_mm", positive=True),
                       _bounded(support.get("radius_tolerance_mm", 0), "bore radius_tolerance_mm")))

    samples = spec.get("samples", [{"t": 0, "drivers": {}}])
    if not isinstance(samples, list) or not samples:
        raise ValueError("pin_fit samples must be a non-empty list")
    origin_local = np.array(joint.get("origin", [0, 0, 0]), dtype=float)
    axis_local = np.array(joint.get("axis", [0, 0, 1]), dtype=float)
    axis_local /= np.linalg.norm(axis_local)
    rows = []
    for sample in samples:
        t = _bounded(sample["t"], "sample time")
        drivers = {**(manifest.get("drivers") or {}), **sample.get("drivers", {})}
        _, transforms, issues = kinematics.solve(manifest, drivers)
        datum = np.asarray(transforms[joint["parent"]])
        origin = datum[:3, :3] @ origin_local + datum[:3, 3]
        axis = datum[:3, :3] @ axis_local
        shaft = _project(bands[names[0]], transforms[names[0]], origin, axis)
        for name, count, min_length, bore_radius_tolerance in limits:
            bore = _project(bands[name], transforms[name], origin, axis)
            row = {"t": t, "drivers": drivers, "support": name, "shaft": shaft, "bore": bore, "issues": issues}
            if not shaft or not bore:
                row.update(status="not_checked", reasons=["no matching complete cylinder for the native feature selector"])
            else:
                engagement = _union([[max(s["interval_mm"][0], b["interval_mm"][0]),
                                      min(s["interval_mm"][1], b["interval_mm"][1])] for s in shaft for b in bore])
                min_clearance = min(b["radius_mm"] - s["radius_mm"] - b["max_datum_offset_mm"] - s["max_datum_offset_mm"]
                                    for s in shaft for b in bore) - pin_radius_tolerance - bore_radius_tolerance
                matching = sum(high - low >= min_length - 1e-7 for low, high in engagement)
                reasons = []
                if issues:
                    reasons.append("joint_limit_violation")
                if any(f["max_datum_offset_mm"] > offset_limit or f["angle_deg"] > angle_limit for f in shaft + bore):
                    reasons.append("cylinder_off_joint_axis")
                if matching < count:
                    reasons.append("insufficient_engaged_support_bands")
                if min_clearance < min_radial - 1e-7:
                    reasons.append("radial_clearance_below_limit")
                row.update(status="fail" if reasons else "pass", reasons=reasons,
                           engaged_intervals_mm=engagement, matching_bands=matching, required_bands=count,
                           minimum_band_length_mm=min_length, conservative_radial_clearance_mm=min_clearance)
            rows.append(row)
    status = next((s for s in ("fail", "not_checked") if any(r["status"] == s for r in rows)), "pass")
    return {"status": status, "summary": {"joint": spec["joint"], "samples": len(samples), "support_checks": len(rows),
                                           "first_issue": next((r for r in rows if r["status"] != "pass"), None)},
            "coverage": {"geometry": "native_trimmed_cylinders", "axis": "solved_joint_datum", "pose": "sampled_poses_only",
                         "axial_retention": "not_checked", "insertion_path": "not_checked", "load": "not_checked"},
            "feature_selection": selectors, "results": rows}
