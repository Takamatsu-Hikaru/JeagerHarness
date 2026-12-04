"""Load one editable guide station from the shared ring library."""
import bpy
import sr

RADIUS = 40.0
DISPLAY_X = {"lattice": -98.0, "star": 0.0, "clamp": 98.0}


def load_ring(variant, name, radius, loc=(0, 0, 0), rot=(0, 0, 0)):
    offset = DISPLAY_X[variant]
    root = sr.asset.load("ring", name=name, loc=loc, rot=rot, scale=radius / RADIUS)
    for child in list(root.children):
        if child.get("ring_variant") == variant:
            child.location.x -= offset
        else:
            bpy.data.objects.remove(child, do_unlink=True)
    root["ring_variant"] = variant
    return root
