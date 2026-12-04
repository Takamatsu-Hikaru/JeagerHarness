"""Fit a candidate fixed revolute axis to 3D landmarks of the same rigid part."""

from __future__ import annotations

import math

import numpy as np


def fit_revolute_axis(spec: dict) -> dict:
    """Use rigid registration followed by a common-axis least-squares fit.

    Observations are corresponding 3D points in the same parent coordinate
    frame, in millimetres, with the first pose as the reference. A fit is a
    candidate datum for CAD; it does not select a mechanism or validate a mate.
    """
    frames = spec["frames"]
    if not isinstance(frames, list) or len(frames) < 3:
        raise ValueError("axis_fit requires a reference plus at least two other poses")
    ids = [f["id"] for f in frames]
    if not all(isinstance(i, str) and i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("axis_fit requires unique non-empty frame ids")
    landmark_ids = sorted(frames[0]["landmarks"])
    if len(landmark_ids) < 3:
        raise ValueError("axis_fit requires at least three matching landmark ids")
    points = []
    for frame in frames:
        if set(frame["landmarks"]) != set(landmark_ids):
            raise ValueError(f"{frame['id']}: landmark ids differ from reference")
        p = np.array([frame["landmarks"][key] for key in landmark_ids], dtype=float)
        if p.shape != (len(landmark_ids), 3) or not np.isfinite(p).all():
            raise ValueError(f"{frame['id']}: landmarks must be finite 3D coordinates in mm")
        points.append(p)
    tolerance = float(spec.get("max_rms_error_mm", .1))
    min_angle = float(spec.get("min_observed_rotation_deg", 12))
    if not math.isfinite(tolerance) or tolerance <= 0 or not math.isfinite(min_angle) or not 0 < min_angle < 180:
        raise ValueError("axis_fit needs a positive finite RMS tolerance and a rotation threshold between 0 and 180 degrees")
    coverage = {"observations": "matching_3d_landmarks_in_parent_frame", "fit": "single_fixed_revolute_axis",
                "support": "not_checked", "collision": "not_checked"}
    reference = points[0]
    center = reference.mean(axis=0)
    base = reference - center
    if np.linalg.matrix_rank(base) < 2:
        return {"status": "not_checked", "summary": {"reason": "reference landmarks are collinear"}, "coverage": coverage}
    transforms = []
    identity = np.eye(3)
    for frame_id, observed in zip(ids[1:], points[1:]):
        obs_center = observed.mean(axis=0)
        u, _, vt = np.linalg.svd(base.T @ (observed - obs_center))
        correction = np.diag([1.0, 1.0, np.linalg.det(vt.T @ u.T)])
        rotation = vt.T @ correction @ u.T
        translation = obs_center - rotation @ center
        angle = math.degrees(math.acos(np.clip((np.trace(rotation) - 1) / 2, -1, 1)))
        rigid_error = np.linalg.norm(reference @ rotation.T + translation - observed, axis=1)
        transforms.append((frame_id, rotation, translation, angle, float(np.sqrt(np.mean(rigid_error**2)))))
    max_angle = max(row[3] for row in transforms)
    if max_angle < min_angle:
        return {"status": "not_checked", "summary": {"reason": "too little observed rotation to localize the axis",
                                                      "observed_rotation_deg": max_angle}, "coverage": coverage}
    equations = np.vstack([identity - rotation for _, rotation, *_ in transforms])
    _, singular, axes = np.linalg.svd(equations, full_matrices=False)
    axis = axes[-1]
    if axis[np.argmax(np.abs(axis))] < 0:
        axis = -axis
    xyz, *_ = np.linalg.lstsq(np.vstack([equations, axis]), np.r_[np.concatenate([row[2] for row in transforms]), 0.0], rcond=None)
    residuals = []
    for (frame_id, _, _, _, rigid_rms), observed in zip(transforms, points[1:]):
        # Extract the closest allowed angle by aligning in the plane normal to
        # the common axis, then score the constrained motion against the input.
        projected = reference - xyz
        observed_rel = observed - xyz
        radial = projected - (projected @ axis)[:, None] * axis
        phase = math.atan2(np.sum(np.cross(radial, observed_rel) @ axis), np.sum(radial * observed_rel))
        estimate = (projected - radial) + radial * math.cos(phase) + np.cross(axis, radial) * math.sin(phase) + xyz
        error = np.linalg.norm(estimate - observed, axis=1)
        residuals.append({"frame": frame_id, "angle_deg": math.degrees(phase), "rigid_registration_rms_mm": rigid_rms,
                          "fixed_axis_rms_mm": float(np.sqrt(np.mean(error**2))), "max_landmark_error_mm": float(error.max())})
    worst = max(residuals, key=lambda row: row["fixed_axis_rms_mm"])
    return {"status": "pass" if worst["fixed_axis_rms_mm"] <= tolerance else "fail", "coverage": coverage,
            "summary": {"axis_origin_mm": xyz.tolist(), "axis_direction": axis.tolist(), "worst_pose": worst,
                        "rms_limit_mm": tolerance, "observed_rotation_deg": max_angle},
            "poses": residuals, "common_axis_singular_values": singular.tolist()}
