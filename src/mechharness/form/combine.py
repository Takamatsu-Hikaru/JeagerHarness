"""Boolean combination helpers and natural body-to-body seam extraction."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from typing import Any

import manifold3d as md
import numpy as np
from scipy.spatial import cKDTree

from mechharness.vision import lines as vision_lines

from .body import SectionBody, manifold_to_trimesh

VIEW_DIRECTIONS: dict[str, tuple[float, float, float]] = {
    "side": (0.0, -1.0, 0.0),
    "front": (-1.0, 0.0, 0.0),
    "top": (0.0, 0.0, 1.0),
    "three_quarter": (-0.65, -1.0, 0.55),
    "back": (1.0, 0.0, 0.0),
    "right": (0.0, 1.0, 0.0),
    "bottom": (0.0, 0.0, -1.0),
}


def _as_manifold(obj: md.Manifold | SectionBody) -> md.Manifold:
    if isinstance(obj, SectionBody):
        return obj.to_manifold()
    if isinstance(obj, md.Manifold):
        return obj
    raise TypeError(f"Expected manifold3d.Manifold or SectionBody, got {type(obj).__name__}")


def _flatten_solids(args: Sequence[Any]) -> list[md.Manifold]:
    solids: list[md.Manifold] = []
    for item in args:
        if isinstance(item, (list, tuple)):
            solids.extend(_as_manifold(s) for s in item)
        else:
            solids.append(_as_manifold(item))
    if not solids:
        raise ValueError("At least one solid is required")
    return solids


def union(*solids: md.Manifold | SectionBody | Sequence[md.Manifold | SectionBody]) -> md.Manifold:
    """Boolean union of one or more manifolds."""
    items = _flatten_solids(solids)
    out = items[0]
    for s in items[1:]:
        out = out + s
    return out


def subtract(
    a: md.Manifold | SectionBody,
    *cutters: md.Manifold | SectionBody | Sequence[md.Manifold | SectionBody],
) -> md.Manifold:
    """Boolean difference ``a - union(*cutters)``."""
    base = _as_manifold(a)
    if not cutters:
        return base
    return base - union(*cutters)


def intersect(*solids: md.Manifold | SectionBody | Sequence[md.Manifold | SectionBody]) -> md.Manifold:
    """Boolean intersection of one or more manifolds."""
    items = _flatten_solids(solids)
    out = items[0]
    for s in items[1:]:
        out = out ^ s
    return out


def _point_to_triangles_min_dist(
    points: np.ndarray,
    tri_verts: np.ndarray,
    *,
    k_nearest: int = 16,
) -> np.ndarray:
    """Exact Euclidean distance from each point in ``points`` to the triangle soup ``tri_verts``."""
    if len(points) == 0:
        return np.zeros((0,), dtype=np.float64)
    if len(tri_verts) == 0:
        return np.full((len(points),), np.inf, dtype=np.float64)

    a = tri_verts[:, 0, :]
    b = tri_verts[:, 1, :]
    c = tri_verts[:, 2, :]
    centroids = (a + b + c) / 3.0
    k = min(max(1, int(k_nearest)), len(centroids))
    tree = cKDTree(centroids)
    _, idx = tree.query(points, k=k)
    if k == 1:
        idx = idx[:, None]

    # Vectorised exact point-to-triangle distance over the k candidate triangles per point
    p = points[:, None, :]  # (N, 1, 3)
    ta = a[idx]  # (N, k, 3)
    tb = b[idx]
    tc = c[idx]

    ab = tb - ta
    ac = tc - ta
    ap = p - ta

    d1 = np.einsum("ijk,ijk->ij", ab, ap)
    d2 = np.einsum("ijk,ijk->ij", ac, ap)
    bp = p - tb
    d3 = np.einsum("ijk,ijk->ij", ab, bp)
    d4 = np.einsum("ijk,ijk->ij", ac, bp)
    cp = p - tc
    d5 = np.einsum("ijk,ijk->ij", ab, cp)
    d6 = np.einsum("ijk,ijk->ij", ac, cp)

    # Start with vertex A, overwrite by Voronoi region masks
    closest = ta.copy()

    # Region B
    m_b = (d3 >= 0.0) & (d4 <= d3)
    closest[m_b] = tb[m_b]

    # Region AB edge
    vc = d1 * d4 - d3 * d2
    m_ab = (vc <= 0.0) & (d1 >= 0.0) & (d3 <= 0.0)
    denom_ab = np.where(m_ab, d1 - d3, 1.0)
    v_ab = np.where(m_ab, d1 / np.where(np.abs(denom_ab) > 1e-15, denom_ab, 1.0), 0.0)
    closest[m_ab] = (ta + v_ab[..., None] * ab)[m_ab]

    # Region C
    m_c = (d6 >= 0.0) & (d5 <= d6)
    closest[m_c] = tc[m_c]

    # Region AC edge
    vb = d5 * d2 - d1 * d6
    m_ac = (vb <= 0.0) & (d2 >= 0.0) & (d6 <= 0.0)
    denom_ac = np.where(m_ac, d2 - d6, 1.0)
    w_ac = np.where(m_ac, d2 / np.where(np.abs(denom_ac) > 1e-15, denom_ac, 1.0), 0.0)
    closest[m_ac] = (ta + w_ac[..., None] * ac)[m_ac]

    # Region BC edge
    va = d3 * d6 - d5 * d4
    m_bc = (va <= 0.0) & ((d4 - d3) >= 0.0) & ((d5 - d6) >= 0.0)
    denom_bc = np.where(m_bc, (d4 - d3) + (d5 - d6), 1.0)
    w_bc = np.where(m_bc, (d4 - d3) / np.where(np.abs(denom_bc) > 1e-15, denom_bc, 1.0), 0.0)
    closest[m_bc] = (tb + w_bc[..., None] * (tc - tb))[m_bc]

    # Interior of triangle
    m_a = (d1 <= 0.0) & (d2 <= 0.0)
    m_int = ~(m_a | m_b | m_c | m_ab | m_ac | m_bc)
    denom = np.where(m_int, va + vb + vc, 1.0)
    denom = np.where(np.abs(denom) > 1e-15, denom, 1.0)
    v_int = vb / denom
    w_int = vc / denom
    closest[m_int] = (ta + v_int[..., None] * ab + w_int[..., None] * ac)[m_int]

    dists = np.linalg.norm(p - closest, axis=2)
    return dists.min(axis=1)


def _chain_edges(edges: Sequence[tuple[int, int]]) -> list[tuple[list[int], bool]]:
    """Chain undirected vertex-index edges into maximal connected polylines (open or closed)."""
    if not edges:
        return []

    adj: dict[int, list[int]] = defaultdict(list)
    unique_edges: set[tuple[int, int]] = set()
    for u_idx, v_idx in edges:
        if u_idx == v_idx:
            continue
        key = (u_idx, v_idx) if u_idx < v_idx else (v_idx, u_idx)
        if key not in unique_edges:
            unique_edges.add(key)
            adj[u_idx].append(v_idx)
            adj[v_idx].append(u_idx)

    visited: set[tuple[int, int]] = set()
    chains: list[tuple[list[int], bool]] = []

    def _edge_key(a: int, b: int) -> tuple[int, int]:
        return (a, b) if a < b else (b, a)

    # First trace open chains starting from vertices with degree != 2 (endpoints or junctions)
    starts = [v for v, nbrs in adj.items() if len(nbrs) != 2]
    for start in starts:
        for nxt in list(adj[start]):
            ek = _edge_key(start, nxt)
            if ek in visited:
                continue
            path = [start, nxt]
            visited.add(ek)
            curr = nxt
            while len(adj[curr]) == 2:
                candidates = [nb for nb in adj[curr] if _edge_key(curr, nb) not in visited]
                if not candidates:
                    break
                nb = candidates[0]
                visited.add(_edge_key(curr, nb))
                path.append(nb)
                curr = nb
                if curr == start:
                    break
            closed = len(path) >= 4 and path[0] == path[-1]
            if closed:
                path = path[:-1]
            chains.append((path, closed))

    # Then trace any remaining closed loops where every vertex has degree 2
    for start in list(adj):
        for nxt in list(adj[start]):
            ek = _edge_key(start, nxt)
            if ek in visited:
                continue
            path = [start, nxt]
            visited.add(ek)
            curr = nxt
            while True:
                candidates = [nb for nb in adj[curr] if _edge_key(curr, nb) not in visited]
                if not candidates:
                    break
                nb = candidates[0]
                visited.add(_edge_key(curr, nb))
                path.append(nb)
                curr = nb
                if curr == start:
                    break
            closed = len(path) >= 4 and path[0] == path[-1]
            if closed:
                path = path[:-1]
            chains.append((path, closed))

    return chains


def _project_3d_to_2d(pts_3d: np.ndarray, view: str) -> np.ndarray:
    """Project 3D world coordinates to 2D orthographic view coordinates."""
    if view == "side":
        return pts_3d[:, [0, 2]]
    if view == "front":
        return np.column_stack([-pts_3d[:, 1], pts_3d[:, 2]])
    if view == "top":
        return pts_3d[:, [0, 1]]
    if view in VIEW_DIRECTIONS:
        d = np.asarray(VIEW_DIRECTIONS[view], dtype=float)
        d /= np.linalg.norm(d)
        up_hint = np.array([0.0, 1.0, 0.0]) if abs(d[2]) > 0.99 else np.array([0.0, 0.0, 1.0])
        right = np.cross(up_hint, d)
        right /= np.linalg.norm(right)
        cam_up = np.cross(d, right)
        cam_up /= np.linalg.norm(cam_up)
        return np.column_stack([pts_3d @ right, pts_3d @ cam_up])
    raise ValueError(f"Unknown view {view!r}; expected one of {sorted(VIEW_DIRECTIONS)}")


def project_lines_to_view(
    line_doc: dict[str, Any],
    bounds: tuple[Sequence[float], Sequence[float]],
    *,
    view: str = "side",
    size: tuple[int, int] = (512, 512),
    margin: float = 1.25,
    photo: str = "",
) -> dict[str, Any]:
    """Project a seam document's ``pts_3d`` into pixel coordinates matching ``clay_views.py``.

    Returns a validated unified ``mechharness.vision.lines`` document ready for
    ``vision.glance.check_named_lines`` or ``vision.lines.draw``.
    """
    if view not in VIEW_DIRECTIONS:
        raise ValueError(f"Unknown view {view!r}; expected one of {sorted(VIEW_DIRECTIONS)}")

    lo = np.asarray(bounds[0], dtype=float)
    hi = np.asarray(bounds[1], dtype=float)
    center = 0.5 * (lo + hi)
    res_x, res_y = int(size[0]), int(size[1])

    d = np.asarray(VIEW_DIRECTIONS[view], dtype=float)
    d /= np.linalg.norm(d)
    up_hint = np.array([0.0, 1.0, 0.0]) if abs(d[2]) > 0.99 else np.array([0.0, 0.0, 1.0])
    right = np.cross(up_hint, d)
    right /= np.linalg.norm(right)
    cam_up = np.cross(d, right)
    cam_up /= np.linalg.norm(cam_up)

    corners = np.array(
        [[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])],
        dtype=float,
    ) - center
    span_r = float(np.max(np.abs(corners @ right))) * 2.0
    span_u = float(np.max(np.abs(corners @ cam_up))) * 2.0
    aspect = res_x / max(1, res_y)
    if aspect >= 1.0:
        ortho_scale = max(span_r, span_u * aspect) * float(margin)
        view_w = ortho_scale
        view_h = ortho_scale / aspect
    else:
        ortho_scale = max(span_u, span_r / aspect) * float(margin)
        view_h = ortho_scale
        view_w = ortho_scale * aspect

    projected_lines: list[dict[str, Any]] = []
    for item in line_doc.get("lines", []):
        if "pts_3d" not in item:
            raise ValueError(f"Line {item.get('id')!r} has no 'pts_3d' to project")
        pts3 = np.asarray(item["pts_3d"], dtype=float)
        if len(pts3) < 2:
            continue
        rel = pts3 - center
        u_cam = rel @ right
        v_cam = rel @ cam_up
        px = (u_cam / view_w + 0.5) * res_x
        py = (0.5 - v_cam / view_h) * res_y
        projected_lines.append(
            {
                "id": item["id"],
                "kind": item.get("kind", "intersection"),
                "pts": [[round(float(x), 3), round(float(y), 3)] for x, y in zip(px, py)],
                "closed": bool(item.get("closed", False)),
            }
        )

    doc = {"photo": str(photo), "lines": projected_lines}
    return vision_lines.normalize(doc)


def _extract_union_seam_edges(
    a_solid: md.Manifold,
    b_solid: md.Manifold,
    *,
    min_crease_deg: float,
) -> tuple[np.ndarray, list[tuple[int, int]]]:
    """Extract exterior edges on ``a + b`` shared between an ``a``-face and a ``b``-face."""
    a_orig = a_solid.as_original()
    b_orig = b_solid.as_original()
    a_id = int(a_orig.original_id())
    b_id = int(b_orig.original_id())
    u_solid = a_orig + b_orig
    m = u_solid.to_mesh()

    verts = np.asarray(m.vert_properties[:, :3], dtype=np.float64)
    tris = np.asarray(m.tri_verts, dtype=np.int64)
    if len(tris) == 0:
        return verts, []

    run_idx = np.asarray(m.run_index, dtype=np.int64)
    run_orig = np.asarray(m.run_original_id, dtype=np.int64)
    tri_owner = np.full(len(tris), -1, dtype=np.int64)
    for k, oid in enumerate(run_orig):
        start_tri = int(run_idx[k]) // 3
        end_tri = int(run_idx[k + 1]) // 3
        tri_owner[start_tri:end_tri] = int(oid)

    # Compute unit face normals for dihedral crease check
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    normals = np.cross(v1 - v0, v2 - v0)
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = np.divide(normals, np.where(norms > 1e-12, norms, 1.0))

    cos_limit = float(np.cos(np.radians(max(0.0, float(min_crease_deg)))))

    edge_faces: dict[tuple[int, int], list[int]] = defaultdict(list)
    for ti, (i0, i1, i2) in enumerate(tris.tolist()):
        for p, q in ((i0, i1), (i1, i2), (i2, i0)):
            ek = (p, q) if p < q else (q, p)
            edge_faces[ek].append(ti)

    seam_edges: list[tuple[int, int]] = []
    for ek, face_ids in edge_faces.items():
        if len(face_ids) != 2:
            continue
        f0, f1 = face_ids
        o0, o1 = int(tri_owner[f0]), int(tri_owner[f1])
        if {o0, o1} != {a_id, b_id}:
            continue
        if min_crease_deg > 0.0:
            cos_ang = float(np.clip(np.dot(normals[f0], normals[f1]), -1.0, 1.0))
            if cos_ang > cos_limit:
                # Flush/coplanar faces across the two bodies: no physical step or crease
                continue
        seam_edges.append(ek)

    return verts, seam_edges


def _extract_proximity_seam_edges(
    a_solid: md.Manifold,
    b_solid: md.Manifold,
    tol: float,
) -> tuple[np.ndarray, list[tuple[int, int]]]:
    """Fallback: vertices of ``a`` within ``tol`` of ``b``'s surface, linked by ``a``'s edges."""
    ma = manifold_to_trimesh(a_solid)
    mb = manifold_to_trimesh(b_solid)
    verts = np.asarray(ma.vertices, dtype=np.float64)
    faces = np.asarray(ma.faces, dtype=np.int64)
    tri_b = np.asarray(mb.vertices, dtype=np.float64)[np.asarray(mb.faces, dtype=np.int64)]

    dists = _point_to_triangles_min_dist(verts, tri_b)
    near_mask = dists <= float(tol)
    if int(near_mask.sum()) < 2:
        return verts, []

    seam_edges: list[tuple[int, int]] = []
    seen: set[tuple[int, int]] = set()
    for f0, f1, f2 in faces.tolist():
        for p, q in ((f0, f1), (f1, f2), (f2, f0)):
            if near_mask[p] and near_mask[q]:
                ek = (p, q) if p < q else (q, p)
                if ek not in seen:
                    seen.add(ek)
                    seam_edges.append(ek)
    return verts, seam_edges


def seam(
    a: md.Manifold | SectionBody,
    b: md.Manifold | SectionBody,
    tol: float = 0.5,
    *,
    view: str = "side",
    id_prefix: str = "seam",
    min_crease_deg: float = 5.0,
    min_points: int = 2,
    side_filter: str | None = None,
) -> dict[str, Any]:
    """Extract the surface intersection seam between two bodies in unified ``vision.lines`` format.

    Primary path uses the exact exterior intersection edges on ``a + b`` (filtering out flush
    coplanar faces with dihedral angle below ``min_crease_deg``); when the two bodies only touch
    within ``tol`` without boolean overlap, falls back to vertices of ``a`` within ``tol`` of
    ``b``'s surface chained by mesh connectivity.

    Args:
        a: First body (typically the lower/base body).
        b: Second body (typically the riding/upper body).
        tol: Distance tolerance for proximity matching (must be >= 0).
        view: Orthographic projection for 2D ``pts`` (default ``"side"`` -> ``[x, z]``).
        id_prefix: Prefix for generated line IDs.
        min_crease_deg: Minimum dihedral angle (degrees) between ``a`` and ``b`` faces to count
            as a visible step/crease seam (flush coplanar walls have ~0 deg and are ignored).
        min_points: Discard polylines with fewer than this many points.
        side_filter: Optional ``"neg_y"`` or ``"pos_y"`` filter to keep only one flank of a
            symmetric body (useful for side-view inspection).

    Returns:
        Unified ``mechharness.vision.lines`` document with ``kind="intersection"`` on every line
        plus ``pts_3d`` carrying exact 3D polyline vertices.
    """
    if tol < 0:
        raise ValueError(f"tol must be >= 0, got {tol}")
    a_solid = _as_manifold(a)
    b_solid = _as_manifold(b)

    verts, edges = _extract_union_seam_edges(a_solid, b_solid, min_crease_deg=min_crease_deg)

    # Only fall back to proximity matching when a and b do not physically overlap at all
    if not edges:
        overlap = a_solid ^ b_solid
        if overlap.is_empty() or overlap.volume() <= 1e-9:
            verts, edges = _extract_proximity_seam_edges(a_solid, b_solid, tol)

    if side_filter is not None and edges:
        if side_filter == "neg_y":
            edges = [(p, q) for p, q in edges if verts[p, 1] <= 1e-3 and verts[q, 1] <= 1e-3]
        elif side_filter == "pos_y":
            edges = [(p, q) for p, q in edges if verts[p, 1] >= -1e-3 and verts[q, 1] >= -1e-3]
        else:
            raise ValueError(f"side_filter must be None, 'neg_y', or 'pos_y', got {side_filter!r}")

    chains = _chain_edges(edges)

    # Sort longest chains first for deterministic IDs
    def _chain_length(item: tuple[list[int], bool]) -> float:
        idxs = item[0]
        if len(idxs) < 2:
            return 0.0
        pts = verts[idxs]
        return float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())

    chains.sort(key=_chain_length, reverse=True)

    line_items: list[dict[str, Any]] = []
    for idxs, closed in chains:
        if len(idxs) < max(2, int(min_points)):
            continue
        pts3 = verts[idxs]
        pts2 = _project_3d_to_2d(pts3, view)
        line_items.append(
            {
                "id": f"{id_prefix}_{len(line_items)}",
                "kind": "intersection",
                "pts": [[round(float(x), 4), round(float(y), 4)] for x, y in pts2],
                "pts_3d": [[round(float(x), 4), round(float(y), 4), round(float(z), 4)] for x, y, z in pts3],
                "closed": bool(closed),
            }
        )

    doc: dict[str, Any] = {
        "photo": "",
        "view": view,
        "lines": line_items,
    }
    # Validate compatibility with mechharness.vision.lines schema
    vision_lines.normalize(doc)
    return doc
