"""Reusable form-modelling library: named curves, lofted section bodies, seams, and export."""

from .body import SectionBody, bez, closed_mesh, grid, manifold_to_trimesh, skin
from .combine import intersect, project_lines_to_view, seam, subtract, union
from .curves import FormCurve, ease
from .export import save_parts

__all__ = [
    "FormCurve",
    "SectionBody",
    "bez",
    "closed_mesh",
    "ease",
    "grid",
    "intersect",
    "manifold_to_trimesh",
    "project_lines_to_view",
    "save_parts",
    "seam",
    "skin",
    "subtract",
    "union",
]
