"""Compare placed native STEP and mesh parts in a fixed millimetre frame."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

from .render import _tessellate, _vector_to_list


def _number(value, name, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if value < 0 or (positive and value == 0):
        raise ValueError(f"{name} must be {'positive' if positive else 'nonnegative'}")
    return float(value)


def _vector(value, name):
    vector = np.asarray(value, dtype=float)
    if vector.shape != (3,) or not np.isfinite(vector).all():
        raise ValueError(f"{name} must contain three finite coordinates")
    return vector


def _placement(value):
    transform = np.asarray(value, dtype=float)
    if transform.shape != (4, 4) or not np.isfinite(transform).all():
        raise ValueError("transform must be a finite 4x4 rigid placement")
    rotation = transform[:3, :3]
    if (not np.allclose(transform[3], [0, 0, 0, 1], atol=1e-8, rtol=0)
            or not np.allclose(rotation.T @ rotation, np.eye(3), atol=1e-8, rtol=0)
            or not np.isclose(np.linalg.det(rotation), 1.0, atol=1e-8, rtol=0)):
        raise ValueError("transform must preserve length and orientation")
    return transform


def _read_mesh(source, tolerance):
    path = Path(source["path"]).resolve(strict=True)
    suffix = path.suffix.lower()
    native = None
    if suffix in {".step", ".stp"}:
        import build123d
        from OCP.BRepCheck import BRepCheck_Analyzer

        shape = build123d.import_step(str(path))
        native = {"valid_brep": bool(BRepCheck_Analyzer(shape.wrapped).IsValid()),
                  "solid_count": len(shape.solids()), "tessellation_mm": tolerance}
        vertices, faces = _tessellate(shape, tolerance)
        mesh = trimesh.Trimesh(vertices=[_vector_to_list(v) for v in vertices], faces=faces, process=False)
    elif suffix in {".stl", ".obj", ".ply"}:
        mesh = trimesh.load_mesh(str(path), process=False)
    else:
        raise ValueError(f"expected STEP, STL, OBJ or PLY for {path}")
    if not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces):
        raise ValueError(f"no triangulated surface in {path}")
    if not np.isfinite(mesh.vertices).all():
        raise ValueError(f"nonfinite surface coordinates in {path}")
    transform = _placement(source.get("transform", np.eye(4)))
    mesh.apply_transform(transform)
    # STL/STEP tessellations can repeat exactly coincident coordinates across
    # faces. Weld these for edge incidence checks without repairing the input.
    mesh.merge_vertices(merge_tex=True, merge_norm=True, digits_vertex=8)
    mesh.remove_unreferenced_vertices()
    good = mesh.nondegenerate_faces(height=1e-10)
    edge_counts = np.bincount(mesh.edges_unique_inverse)
    info = {
        "path": str(path), "placement": transform.tolist(), "native": native, "bounds_mm": mesh.bounds.tolist(),
        "face_count": len(mesh.faces), "degenerate_face_count": int((~good).sum()),
        "duplicate_face_count": int((~mesh.unique_faces()).sum()),
        "boundary_edge_count": int((edge_counts == 1).sum()),
        "nonmanifold_edge_count": int((edge_counts > 2).sum()),
        "watertight": bool(mesh.is_watertight), "winding_consistent": bool(mesh.is_winding_consistent),
        "signed_volume_mm3": float(mesh.volume),
    }
    if not good.any():
        raise ValueError(f"no nondegenerate surface in {path}")
    mesh.update_faces(good)
    mesh.remove_unreferenced_vertices()
    return mesh, info


def _surface_samples(mesh, count):
    # Systematic area sampling plus deterministic barycentric coordinates.
    rng = np.random.default_rng(0)
    area = np.cumsum(mesh.area_faces)
    face_ids = np.searchsorted(area, (np.arange(count) + 0.5) / count * area[-1])
    a, b = rng.random((2, count))
    radius = np.sqrt(a)
    weights = np.stack((1 - radius, radius * (1 - b), radius * b), axis=1)
    points = (mesh.triangles[face_ids] * weights[:, :, None]).sum(axis=1)
    return points, mesh.face_normals[face_ids]


class _NearestTriangles:
    """Get exact closest points on the target tessellation without optional rtree."""

    def __init__(self, mesh):
        self.triangles = mesh.triangles
        self.normals = mesh.face_normals
        self.vertices = cKDTree(mesh.vertices)
        centres = self.triangles.mean(axis=1)
        radii = np.linalg.norm(self.triangles - centres[:, None], axis=2).max(axis=1)
        # Group by enclosing sphere size so one long triangle does not expand
        # every search. Every face is in exactly one group.
        bands = np.floor(np.log2(radii)).astype(int)
        self.bands = []
        for band in np.unique(bands):
            faces = np.flatnonzero(bands == band)
            self.bands.append((faces, cKDTree(centres[faces]), radii[faces].max()))

    def compare(self, points, normals):
        upper = self.vertices.query(points)[0]
        nearest = np.empty_like(points)
        triangle_ids = np.full(len(points), -1, dtype=int)
        for faces, tree, radius in self.bands:
            # Any face which can beat the current upper bound has its centre
            # no farther than upper + radius by the triangle inequality.
            neighborhoods = tree.query_ball_point(points, upper + radius + 1e-9)
            for sample, local_ids in enumerate(neighborhoods):
                if not local_ids:
                    continue
                ids = faces[np.asarray(local_ids)]
                source = np.broadcast_to(points[sample], (len(ids), 3))
                projected = trimesh.triangles.closest_point(self.triangles[ids], source)
                distances = np.linalg.norm(source - projected, axis=1)
                best = int(np.argmin(distances))
                if distances[best] <= upper[sample] + 1e-9:
                    upper[sample] = distances[best]
                    nearest[sample] = projected[best]
                    triangle_ids[sample] = ids[best]
        if (triangle_ids < 0).any():
            raise RuntimeError("closest point search did not resolve all samples")
        dots = np.einsum("ij,ij->i", normals, self.normals[triangle_ids])
        angles = np.degrees(np.arccos(np.clip(dots, -1, 1)))
        worst = int(np.argmax(upper))
        return {
            "mean_mm": float(upper.mean()), "p95_mm": float(np.percentile(upper, 95)),
            "max_sampled_mm": float(upper[worst]), "normal_p95_deg": float(np.percentile(angles, 95)),
            "worst_sample": {"source_mm": points[worst].tolist(), "target_mm": nearest[worst].tolist(),
                             "source_face_normal": normals[worst].tolist(),
                             "target_face_normal": self.normals[triangle_ids[worst]].tolist()},
        }


def _sections(mesh, definition):
    origin = _vector(definition["origin_mm"], "section.origin_mm")
    normal = _vector(definition["normal"], "section.normal")
    norm = np.linalg.norm(normal)
    if not norm:
        raise ValueError("section.normal must be nonzero")
    normal /= norm
    edges = trimesh.intersections.mesh_plane(mesh, normal, origin)
    edges = edges[np.linalg.norm(edges[:, 1] - edges[:, 0], axis=1) > 1e-10]
    if not len(edges):
        return None
    # Use common plane coordinates for both shapes. Construction uses the
    # requested plane, never the independently fitted mesh bounds.
    axis = np.eye(3)[np.argmin(abs(normal))]
    u = np.cross(normal, axis)
    u /= np.linalg.norm(u)
    v = np.cross(normal, u)
    uv = (edges - origin) @ np.stack((u, v), axis=1)
    return {"origin_mm": origin.tolist(), "basis_uv": [u.tolist(), v.tolist()],
            "segments_uv_mm": uv.tolist(),
            "bounds_uv_mm": [uv.min(axis=(0, 1)).tolist(), uv.max(axis=(0, 1)).tolist()],
            "contour_length_mm": float(np.linalg.norm(uv[:, 1] - uv[:, 0], axis=1).sum())}


def _section_depth(section, candidate, reference, candidate_regions, reference_regions):
    """Measure intersections of parallel probe lines and the saved section contours."""
    depth = section["depth"]
    origin = _vector(section["origin_mm"], "section.origin_mm")
    normal = _vector(section["normal"], "section.normal")
    normal /= np.linalg.norm(normal)
    direction = _vector(depth["direction"], "depth.direction")
    size = np.linalg.norm(direction)
    if not size or abs(direction @ normal) > 1e-8 * size:
        raise ValueError("depth.direction must be nonzero and in the section plane")
    direction /= size
    across = np.cross(normal, direction)
    basis = np.column_stack((across, direction))

    def on_section(value):
        point = _vector(value, "depth location") - origin
        if abs(point @ normal) > 1e-7:
            raise ValueError("depth locations and datum points must be in the section plane")
        return point @ basis

    def contour_segments(contour):
        if contour is None:
            return np.empty((0, 2, 2))
        uv = np.asarray(contour["segments_uv_mm"])
        return uv @ (np.asarray(contour["basis_uv"]) @ basis)

    def intersect(segments, station, side="max"):
        # At a collinear segment either endpoint can be the extreme hit.
        left, right = segments.transpose(1, 0, 2)
        width = right[:, 0] - left[:, 0]
        parallel = abs(width) <= 1e-10
        covering = (~parallel & (station >= np.minimum(left[:, 0], right[:, 0]) - 1e-9)
                    & (station <= np.maximum(left[:, 0], right[:, 0]) + 1e-9))
        fraction = np.clip((station - left[covering, 0]) / width[covering], 0, 1)
        hits = left[covering, 1] + fraction * (right[covering, 1] - left[covering, 1])
        collinear = parallel & (abs(station - left[:, 0]) <= 1e-9)
        hits = np.concatenate((hits, segments[collinear, :, 1].ravel()))
        if len(hits):
            return float(hits.max() if side == "max" else hits.min())
        return None

    def side_of(definition):
        side = definition.get("side", "max")
        if side not in ("min", "max"):
            raise ValueError("depth side must be min or max along direction")
        return side

    def stations(definition):
        if ("location_mm" in definition) == ("span_mm" in definition):
            raise ValueError("depth probe needs exactly one location_mm or span_mm")
        if "location_mm" in definition:
            return [float(on_section(definition["location_mm"])[0])]
        start, end = map(on_section, definition["span_mm"])
        count = definition.get("samples", 5)
        if type(count) is not int or not 2 <= count <= 1024 or abs(start[0] - end[0]) <= 1e-9:
            raise ValueError("depth span needs distinct stations and 2–1024 samples")
        return np.linspace(start[0], end[0], count).tolist()

    def compute_datum(station, definition, regions):
        if ("points_mm" in definition) == ("region" in definition):
            raise ValueError("depth datum needs exactly one pair of points_mm or named region")
        if "points_mm" in definition:
            start, end = map(on_section, definition["points_mm"])
        else:
            segments = regions[definition["region"]]
            side = side_of(definition)
            anchors = definition.get("anchors_mm")
            if anchors is None:
                return intersect(segments, station, side)
            if len(anchors) not in (1, 2):
                raise ValueError("named depth datum accepts one or two anchors_mm")
            positions = [float(on_section(anchor)[0]) for anchor in anchors]
            hits = [(position, intersect(segments, position, side)) for position in positions]
            if any(hit is None for _, hit in hits):
                return None
            if len(hits) == 1:
                return hits[0][1]
            start, end = hits
        if abs(end[0] - start[0]) <= 1e-9:
            raise ValueError("depth datum points must define distinct transverse stations")
        # A two-point datum is the infinite line through the two witnesses.
        return float(start[1] + (station - start[0]) * (end[1] - start[1]) / (end[0] - start[0]))

    def point(station, ordinate):
        return None if ordinate is None else (origin + across * station + direction * ordinate).tolist()

    def region_sections(regions):
        return {name: _sections(mesh, section) for name, mesh in regions.items()}

    contours = region_sections(candidate_regions)
    ref_contours = region_sections(reference_regions)
    regions = {name: contour_segments(value) for name, value in contours.items()}
    ref_regions = {name: contour_segments(value) for name, value in ref_contours.items()}
    full = contour_segments(candidate)
    ref_full = contour_segments(reference)
    datum = depth["datum"]
    definitions = depth["probes"]
    ids = [probe["id"] for probe in definitions]
    if not ids or any(not isinstance(pid, str) or not pid for pid in ids) or len(set(ids)) != len(ids):
        raise ValueError("depth probes need unique nonempty IDs in each section")

    probes = []
    for definition in definitions:
        region = definition.get("region")
        surface = full if region is None else regions[region]
        side = side_of(definition)
        target = definition.get("target")
        bounds = {}
        ref_target = None
        if "target" in definition:
            if not isinstance(target, dict) or not target:
                raise ValueError("depth target requires min, max or reference")
            if "reference" in target:
                ref_target = target["reference"]
                if (set(target) != {"reference"} or not isinstance(ref_target, dict)
                        or set(ref_target) - {"tolerance_mm", "region", "datum"}):
                    raise ValueError("invalid reference depth target")
                if "tolerance_mm" in ref_target:
                    _number(ref_target["tolerance_mm"], "reference tolerance_mm")
            else:
                for key, value in target.items():
                    if key not in ("min", "max") or type(value) not in (int, float) or not np.isfinite(value):
                        raise ValueError("depth min/max must be finite signed millimetres")
                    bounds[key] = value
                if bounds.get("min", -np.inf) > bounds.get("max", np.inf):
                    raise ValueError("depth min exceeds max")
        samples = []
        for station in stations(definition):
            surface_hit = intersect(surface, station, side)
            datum_hit = compute_datum(station, datum, regions)
            value = None if surface_hit is None or datum_hit is None else surface_hit - datum_hit
            sample = {"datum_mm": point(station, datum_hit), "surface_mm": point(station, surface_hit),
                      "station_mm": station, "value_mm": value, "status": "not_checked"}
            if bounds and value is not None:
                sample["status"] = "pass" if bounds.get("min", -np.inf) <= value <= bounds.get("max", np.inf) else "fail"
            if ref_target is not None:
                ref_region = ref_target.get("region", region)
                ref_surface = ref_full if ref_region is None else ref_regions.get(ref_region)
                ref_datum = ref_target.get("datum", datum)
                hit = None if ref_surface is None else intersect(ref_surface, station, side)
                base = (compute_datum(station, ref_datum, ref_regions)
                        if "region" not in ref_datum or ref_datum["region"] in ref_regions else None)
                measured = None if hit is None or base is None else hit - base
                sample["reference_mm"] = measured
                if value is not None and measured is not None:
                    limit = ref_target.get("tolerance_mm", max(.3, abs(measured) * .15))
                    delta = value - measured
                    sample.update({"delta_mm": delta, "limit_mm": limit,
                                   "status": "pass" if abs(delta) <= limit else "fail"})
            samples.append(sample)
        status = _aggregate_status(sample["status"] for sample in samples)
        probes.append({"id": definition["id"], "region": region, "side": side, "target": target,
                       "status": status, "samples": samples})
    return {"direction": direction.tolist(), "transverse_direction": across.tolist(), "datum": datum,
            "candidate_regions": contours, "reference_regions": ref_contours, "probes": probes}


def _aggregate_status(values):
    statuses = set(values)
    for status in ("error", "fail", "not_checked", "pass"):
        if status in statuses:
            return status
    return "not_checked"

def _section_distances(source, target):
    sample_count = 1024
    lengths = np.linalg.norm(source[:, 1] - source[:, 0], axis=1)
    offsets = np.cumsum(lengths)
    positions = (np.arange(sample_count) + .5) / sample_count * offsets[-1]
    ids = np.searchsorted(offsets, positions)
    fractions = (positions - offsets[ids] + lengths[ids]) / lengths[ids]
    points = source[ids, 0] + fractions[:, None] * (source[ids, 1] - source[ids, 0])
    points = np.concatenate((points, source.reshape(-1, 2)))
    vectors = target[:, 1] - target[:, 0]
    squares = np.einsum("ij,ij->i", vectors, vectors)
    distances, witnesses = [], []
    chunk_size = max(1, min(128, 32768 // len(target)))
    for offset in range(0, len(points), chunk_size):
        chunk = points[offset:offset + chunk_size]
        delta = chunk[:, None] - target[:, 0]
        coeff = np.einsum("ijk,jk->ij", delta, vectors) / squares
        coeff = np.clip(coeff, 0, 1)
        delta -= coeff[:, :, None] * vectors
        squared = np.einsum("ijk,ijk->ij", delta, delta)
        nearest = squared.argmin(axis=1)
        row = np.arange(len(chunk))
        distances.extend(np.sqrt(squared[row, nearest]).tolist())
        witnesses.extend((chunk - delta[row, nearest]).tolist())
    worst = int(np.argmax(distances))
    return {"length_sampled_p95_mm": float(np.percentile(distances[:sample_count], 95)),
            "max_sampled_mm": distances[worst],
            "worst_sample": {"source_uv_mm": points[worst].tolist(), "target_uv_mm": witnesses[worst]}}


def _max_check(checks, key, value, tolerances):
    if key in tolerances:
        limit = _number(tolerances[key], key)
        checks[key] = {"value": value, "limit": limit, "status": "not_checked" if value is None else
                       ("pass" if value <= limit else "fail")}


def _verdict(checks):
    return _aggregate_status(value["status"] for value in checks.values())


def _review_part(part, count, tessellation):
    reference, ref_info = _read_mesh(part["reference"], tessellation) if "reference" in part else (None, None)
    candidate, cand_info = _read_mesh(part["candidate"], tessellation)
    sections_spec = part.get("sections", [])
    if reference is None and not any("depth" in section for section in sections_spec):
        raise ValueError("3D review without reference geometry requires a depth section")
    regions = [{name: _read_mesh(source, tessellation) for name, source in part.get(key, {}).items()}
               for key in ("regions", "reference_regions")]
    candidate_regions, reference_regions = ({name: mesh for name, (mesh, _) in side.items()} for side in regions)
    checks = {}
    tolerances = part.get("tolerances", {})
    valid_keys = {"max_directed_p95_mm", "max_sampled_distance_mm", "max_normal_p95_deg", "require_closed"}
    if not isinstance(tolerances, dict) or set(tolerances) - valid_keys:
        raise ValueError(f"unknown 3D tolerance for {part['id']}")
    directions, metrics = {}, {}
    if reference is not None:
        directions = {
            "reference_to_candidate": _NearestTriangles(candidate).compare(*_surface_samples(reference, count)),
            "candidate_to_reference": _NearestTriangles(reference).compare(*_surface_samples(candidate, count)),
        }
        stats = tuple(directions.values())
        metrics = {
            "symmetric_sampled_chamfer_l1_mm": sum(d["mean_mm"] for d in stats) / 2,
            "directed_p95_mm": max(d["p95_mm"] for d in stats),
            "max_sampled_distance_mm": max(d["max_sampled_mm"] for d in stats),
            "directed_normal_p95_deg": max(d["normal_p95_deg"] for d in stats),
            "bounds_delta_mm": (np.asarray(cand_info["bounds_mm"]) - ref_info["bounds_mm"]).tolist(),
        }
    _max_check(checks, "max_directed_p95_mm", metrics.get("directed_p95_mm"), tolerances)
    _max_check(checks, "max_sampled_distance_mm", metrics.get("max_sampled_distance_mm"), tolerances)
    _max_check(checks, "max_normal_p95_deg", metrics.get("directed_normal_p95_deg"), tolerances)
    if "require_closed" in tolerances and type(tolerances["require_closed"]) is not bool:
        raise ValueError("require_closed must be boolean")
    for side, info in (("reference", ref_info), ("candidate", cand_info)):
        if info is None:
            continue
        if info["native"] and not info["native"]["valid_brep"]:
            checks[f"{side}.valid_brep"] = {"status": "fail"}
        if tolerances.get("require_closed"):
            closed = (info["watertight"] and info["winding_consistent"] and info["signed_volume_mm3"] > 0
                      and not info["degenerate_face_count"] and not info["duplicate_face_count"])
            checks[f"{side}.closed_oriented_mesh"] = {"status": "pass" if closed else "fail"}
    sections = []
    used_sections = set()
    for section in sections_spec:
        section_id = section["id"]
        if not isinstance(section_id, str) or not section_id or section_id in used_sections:
            raise ValueError("each section needs a unique nonempty id")
        used_sections.add(section_id)
        contours = {"reference": None if reference is None else _sections(reference, section),
                    "candidate": _sections(candidate, section)}
        left, right = contours.values()
        delta = None if left is None or right is None else (
            np.asarray(right["bounds_uv_mm"]) - left["bounds_uv_mm"]).tolist()
        distances = {}
        if left is not None and right is not None:
            left_edges = np.asarray(left["segments_uv_mm"])
            right_edges = np.asarray(right["segments_uv_mm"])
            distances["reference_to_candidate"] = _section_distances(left_edges, right_edges)
            distances["candidate_to_reference"] = _section_distances(right_edges, left_edges)
        values = {
            "max_bound_delta_mm": np.abs(delta).max().item() if delta else None,
            "max_contour_p95_mm": max((d["length_sampled_p95_mm"] for d in distances.values()), default=None),
            "max_sampled_contour_distance_mm": max((d["max_sampled_mm"] for d in distances.values()), default=None),
        }
        for metric, value in values.items():
            if metric in section:
                key = f"section.{section_id}.{metric}"
                _max_check(checks, key, value, {key: section[metric]})
                if reference is not None and (left is None) != (right is None):
                    checks[key]["status"] = "fail"
        result = {"id": section_id, **contours, "bounds_delta_uv_mm": delta, "distances": distances}
        if "depth" in section:
            result["depth"] = _section_depth(section, right, left, candidate_regions, reference_regions)
            for probe in result["depth"]["probes"]:
                values = [sample["value_mm"] for sample in probe["samples"]]
                checks[f"section.{section_id}.depth.{probe['id']}"] = {
                    "status": probe["status"], "value": values[0] if len(values) == 1 else values,
                    "unit": "mm", "target": probe["target"],
                }
        sections.append(result)
    return {"id": part["id"], "status": _verdict(checks), "checks": checks,
            "reference": ref_info, "candidate": cand_info, "directions": directions,
            "metrics": metrics, "sections": sections,
            "regions": {name: info for name, (_, info) in regions[0].items()},
            "reference_regions": {name: info for name, (_, info) in regions[1].items()}}


def geometry_review_3d(spec: dict, output_dir: str | Path) -> dict:
    """Check placed surface distances, normals, edge topology and declared section bounds."""
    count = spec.get("samples", 4096)
    if type(count) is not int or not 16 <= count <= 32768:
        raise ValueError("samples must be an integer from 16 through 32768 per direction and part")
    tessellation = _number(spec.get("tessellation_mm", .03), "tessellation_mm", positive=True)
    parts = spec["parts"]
    if not isinstance(parts, list) or not parts:
        raise ValueError("3D review requires at least one part pair")
    ids = [part["id"] for part in parts]
    if any(not isinstance(pid, str) or not pid for pid in ids) or len(ids) != len(set(ids)):
        raise ValueError("3D part pairs need unique nonempty IDs")
    results = [_review_part(part, count, tessellation) for part in parts]
    status = _aggregate_status(part["status"] for part in results)
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    path = out / "geometry-review-3d.json"
    report = {
        "schema": "mechharness.geometry-review-3d/v1", "status": status, "report_path": str(path),
        "coverage": {"coordinates": "caller-specified rigid placement and millimetres", "automatic_alignment": "not_checked",
                     "surface": "area-sampled bidirectional exact nearest distance on target triangles",
                     "normals": "signed angles of paired triangle normals; edges can have ambiguous normal",
                     "topology": "edge incidence, winding and native BRep validity; mesh self-intersection not checked",
                     "sections": "declared planes through triangle meshes, bounds, contour length and sampled directional distances",
                     "depth": "signed separation of contour intersections along the requested section direction in mm",
                     "unsampled_maximum": "not_checked"},
        "samples_per_direction": count, "step_tessellation_mm": tessellation,
        "summary": {"parts": [{"id": part["id"], "status": part["status"], **part["metrics"]} for part in results]},
        "parts": results,
    }
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    return report
