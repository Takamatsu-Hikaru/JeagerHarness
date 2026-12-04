"""Closed lofted manifold bodies constructed from named station cross-sections."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from typing import Any

import manifold3d as md
import numpy as np
import trimesh


def grid(n: int, a: float, b: float) -> np.ndarray:
    """Return ``n + 1`` evenly spaced samples from ``a`` to ``b`` inclusive."""
    if n < 1:
        raise ValueError(f"grid subdivision n must be >= 1, got {n}")
    return np.linspace(float(a), float(b), int(n) + 1)


def bez(
    a: Sequence[float],
    b: Sequence[float],
    c: Sequence[float],
    d: Sequence[float],
    t: float,
) -> np.ndarray:
    """Evaluate a cubic Bezier curve at parameter ``t`` in ``[0, 1]``."""
    pa, pb, pc, pd = (np.asarray(p, dtype=float) for p in (a, b, c, d))
    mt = 1.0 - float(t)
    return mt**3 * pa + 3.0 * mt**2 * t * pb + 3.0 * mt * t**2 * pc + t**3 * pd


def _diagnose_mesh_failure(verts: np.ndarray, faces: np.ndarray) -> str:
    """Produce a human-readable explanation when a mesh fails closed-manifold checks."""
    reasons: list[str] = []
    if len(verts) < 4 or len(faces) < 4:
        reasons.append(f"too few elements (verts={len(verts)}, faces={len(faces)})")

    if not np.all(np.isfinite(verts)):
        reasons.append("non-finite vertex coordinates")

    if len(faces) > 0:
        if np.any(faces < 0) or np.any(faces >= len(verts)):
            reasons.append("face vertex index out of range")
        else:
            dup_tri = int(
                np.sum(
                    (faces[:, 0] == faces[:, 1])
                    | (faces[:, 1] == faces[:, 2])
                    | (faces[:, 2] == faces[:, 0])
                )
            )
            if dup_tri:
                reasons.append(f"{dup_tri} degenerate triangles with repeated vertex indices")

            undirected: Counter[tuple[int, int]] = Counter()
            directed: Counter[tuple[int, int]] = Counter()
            for f0, f1, f2 in faces.tolist():
                for u_idx, v_idx in ((f0, f1), (f1, f2), (f2, f0)):
                    edge = (u_idx, v_idx) if u_idx < v_idx else (v_idx, u_idx)
                    undirected[edge] += 1
                    directed[(u_idx, v_idx)] += 1

            boundary_edges = sum(1 for c in undirected.values() if c == 1)
            non_manifold_edges = sum(1 for c in undirected.values() if c > 2)
            inconsistent_winding = sum(
                1 for (u_idx, v_idx), c in directed.items() if c > 1 or directed.get((v_idx, u_idx), 0) != c
            )
            if boundary_edges:
                reasons.append(f"{boundary_edges} open boundary edges (mesh is not closed)")
            if non_manifold_edges:
                reasons.append(f"{non_manifold_edges} non-manifold edges shared by >2 faces")
            if inconsistent_winding and not boundary_edges:
                reasons.append(f"{inconsistent_winding} half-edges with inconsistent orientation")

    return "; ".join(reasons) if reasons else "manifold3d rejected topology or self-intersection"


def closed_mesh(
    verts: Sequence[Sequence[float]] | np.ndarray,
    faces: Sequence[Sequence[int]] | np.ndarray,
    ids: Sequence[int] | None = None,
) -> md.Manifold:
    """Validate orientation, close-ness, and build a watertight ``manifold3d.Manifold``.

    Automatically ensures outward-facing normals (positive signed volume) and raises a
    descriptive ``ValueError`` if the resulting mesh is open, degenerate, or non-manifold.
    """
    v64 = np.asarray(verts, dtype=np.float64)
    f64 = np.asarray(faces, dtype=np.int64)
    if v64.ndim != 2 or v64.shape[1] != 3:
        raise ValueError(f"verts must have shape (N, 3), got {v64.shape}")
    if f64.ndim != 2 or f64.shape[1] != 3:
        raise ValueError(f"faces must have shape (M, 3), got {f64.shape}")
    if len(v64) < 4 or len(f64) < 4:
        raise ValueError(f"Cannot build closed manifold from {len(v64)} verts and {len(f64)} faces")
    if not np.all(np.isfinite(v64)):
        raise ValueError("Mesh contains NaN or Inf vertex coordinates")

    signed_vol6 = float(
        np.einsum("ij,ij->i", v64[f64[:, 0]], np.cross(v64[f64[:, 1]], v64[f64[:, 2]])).sum()
    )
    if abs(signed_vol6) < 1e-12:
        diag = _diagnose_mesh_failure(v64, f64)
        raise ValueError(f"Mesh has zero signed volume (flat or degenerate): {diag}")
    if signed_vol6 < 0.0:
        f64 = f64[:, [0, 2, 1]].copy()

    # Check edge topology before handing off so open/non-manifold meshes always report clearly
    v32 = np.ascontiguousarray(v64, dtype=np.float32)
    f32 = np.ascontiguousarray(f64, dtype=np.uint32)
    attrs: dict[str, Any] = {}
    if ids is not None:
        attrs["face_id"] = np.asarray(ids, dtype=np.uint32)

    obj = md.Manifold(md.Mesh(v32, f32, **attrs))
    if obj.status() != md.Error.NoError:
        diag = _diagnose_mesh_failure(v64, f64)
        raise ValueError(f"Non-closed or invalid manifold ({obj.status()}): {diag}")
    if obj.is_empty() or obj.volume() <= 0.0:
        diag = _diagnose_mesh_failure(v64, f64)
        raise ValueError(f"Manifold has non-positive volume ({obj.volume()}): {diag}")
    return obj


def skin(
    rows: Sequence[Sequence[Sequence[float]]],
    *,
    side_material: Callable[[int], int] | None = None,
    tip_surface: Callable[[float], float] | None = None,
    paired: bool = False,
) -> md.Manifold:
    """Loft a sequence of equal-length closed section rings into a closed manifold.

    Directly mirrors the proven ``skin()`` pattern from ``geometry.py``: connects adjacent
    cross-section rings into quad strips and caps both ends cleanly.
    """
    if len(rows) < 2:
        raise ValueError(f"skin() requires at least 2 cross-section stations, got {len(rows)}")

    arr_rows: list[np.ndarray] = []
    expected_n: int | None = None
    for idx, row in enumerate(rows):
        arr = np.asarray(row, dtype=np.float64)
        if arr.ndim != 2 or arr.shape[1] != 3:
            raise ValueError(f"Station {idx} must have shape (K, 3), got {arr.shape}")
        if arr.shape[0] < 3:
            raise ValueError(f"Station {idx} must have at least 3 points, got {arr.shape[0]}")
        if not np.all(np.isfinite(arr)):
            raise ValueError(f"Station {idx} contains non-finite coordinates")
        if expected_n is None:
            expected_n = arr.shape[0]
        elif arr.shape[0] != expected_n:
            raise ValueError(
                f"Section point count mismatch at station {idx}: expected {expected_n}, got {arr.shape[0]}"
            )
        arr_rows.append(arr)

    assert expected_n is not None
    n = expected_n
    if paired and n % 2 != 0:
        raise ValueError(f"paired=True requires an even point count per station, got {n}")

    verts: list[np.ndarray] = [pt for row in arr_rows for pt in row]
    faces: list[tuple[int, int, int]] = []
    ids: list[int] = []

    for i in range(len(arr_rows) - 1):
        for j in range(n):
            a = i * n + j
            b = i * n + (j + 1) % n
            c = b + n
            e = a + n
            faces.extend([(a, b, c), (a, c, e)])
            if side_material is not None:
                ids.extend([int(side_material(j))] * 2)

    for i, flip in ((0, True), (len(arr_rows) - 1, False)):
        if paired:
            for j in range(n // 2 - 1):
                a = i * n + j
                b = a + 1
                c = i * n + n - 2 - j
                d = c + 1
                cap = [(a, b, c), (a, c, d)]
                faces.extend([tri[::-1] if flip else tri for tri in cap])
                if side_material is not None:
                    ids.extend([int(side_material(j))] * 2)
            continue

        if i and tip_surface is not None:
            rim = arr_rows[i]
            center = rim.mean(axis=0).copy()
            last = i * n
            for t in (0.77, 0.52, 0.27, 0.06):
                ring = center + (rim - center) * t
                for v in ring:
                    v[0] = float(tip_surface(float(v[1]))) - 0.31 * (1.0 - t * t)
                start = len(verts)
                verts.extend(ring)
                for j in range(n):
                    k = (j + 1) % n
                    faces.extend([(last + j, last + k, start + k), (last + j, start + k, start + j)])
                    if side_material is not None:
                        ids.extend([int(side_material(j))] * 2)
                last = start
            center[0] = float(tip_surface(float(center[1]))) - 0.31
            mid = len(verts)
            verts.append(center)
            for j in range(n):
                faces.append((last + j, last + (j + 1) % n, mid))
                if side_material is not None:
                    ids.append(int(side_material(j)))
            continue

        mid = len(verts)
        verts.append(arr_rows[i].mean(axis=0))
        for j in range(n):
            a = i * n + j
            b = i * n + (j + 1) % n
            faces.append((mid, b, a) if flip else (mid, a, b))
            if side_material is not None:
                ids.append(int(side_material(j)))

    return closed_mesh(verts, faces, ids if side_material is not None else None)


def manifold_to_trimesh(solid: md.Manifold) -> trimesh.Trimesh:
    """Convert a ``manifold3d.Manifold`` into a ``trimesh.Trimesh`` without modifying topology."""
    if not isinstance(solid, md.Manifold):
        raise TypeError(f"Expected manifold3d.Manifold, got {type(solid).__name__}")
    if solid.status() != md.Error.NoError:
        raise ValueError(f"Cannot convert invalid manifold ({solid.status()})")
    mesh = solid.to_mesh()
    verts = np.asarray(mesh.vert_properties[:, :3], dtype=np.float64)
    faces = np.asarray(mesh.tri_verts, dtype=np.int64)
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False)


class SectionBody:
    """A closed 3D solid lofted across named stations from a cross-section generator."""

    def __init__(
        self,
        name: str,
        stations: Sequence[float],
        section_fn: Callable[[float], Sequence[Sequence[float]]],
        material: str | None = None,
        *,
        tip_surface: Callable[[float], float] | None = None,
        paired: bool = False,
    ) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("SectionBody name must be a non-empty string")
        station_arr = np.asarray(stations, dtype=float)
        if station_arr.ndim != 1 or len(station_arr) < 2:
            raise ValueError(f"SectionBody {name!r} requires a 1D stations array with >= 2 values")
        if not np.all(np.isfinite(station_arr)):
            raise ValueError(f"SectionBody {name!r} stations contain non-finite values")
        self.name = name.strip()
        self.stations = station_arr
        self.section_fn = section_fn
        self.material = material
        self.tip_surface = tip_surface
        self.paired = paired

    def sample_rows(self) -> list[np.ndarray]:
        """Evaluate ``section_fn(u)`` at every station and validate uniform point counts."""
        rows: list[np.ndarray] = []
        expected_n: int | None = None
        for idx, u_val in enumerate(self.stations):
            pts = np.asarray(self.section_fn(float(u_val)), dtype=np.float64)
            if pts.ndim != 2 or pts.shape[1] != 3:
                raise ValueError(
                    f"SectionBody {self.name!r} station {idx} (u={u_val:.4f}) returned shape {pts.shape}, expected (K, 3)"
                )
            if pts.shape[0] < 3:
                raise ValueError(
                    f"SectionBody {self.name!r} station {idx} (u={u_val:.4f}) returned {pts.shape[0]} points, need >= 3"
                )
            if expected_n is None:
                expected_n = pts.shape[0]
            elif pts.shape[0] != expected_n:
                raise ValueError(
                    f"SectionBody {self.name!r} section point count mismatch at station {idx} "
                    f"(u={u_val:.4f}): expected {expected_n}, got {pts.shape[0]}"
                )
            rows.append(pts)
        return rows

    def to_manifold(self) -> md.Manifold:
        """Loft all stations, cap both ends, and return a verified closed manifold."""
        rows = self.sample_rows()
        return skin(rows, tip_surface=self.tip_surface, paired=self.paired)

    def to_mesh(self) -> trimesh.Trimesh:
        """Build the closed manifold and return it as a ``trimesh.Trimesh``."""
        return manifold_to_trimesh(self.to_manifold())
