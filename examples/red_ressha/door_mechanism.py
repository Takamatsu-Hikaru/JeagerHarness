"""Video-grounded carrier topology; hidden pivot dimensions remain approximate mm.

c437... video 14--20 s: the black arm turns through a horizontal helmet slot,
carrying the grey panel rigidly. Each side moves independently. The visible
open panel placement is retained; the inferred inner pivot replaces the old
outer-edge hinge. Both CAD and Blender use these dimensions.
"""
PIVOT_X=10.35
PIVOT_Y=-6.0
ARM_BOTTOM=19.0
ARM_TOP=22.4
PIN_RADIUS=.75
BORE_RADIUS=.85
ARM_OUTLINE=[(1.4,-9.9),(3.3,-12.1),(22.25,-12.1),(22.25,-9.5),(12.2,-9.5),
             (12.2,-3.4),(9.,-3.4),(9.,-9.5),(3.3,-9.5),(1.4,-7.8)]
SLOT_BOTTOM=18.7
SLOT_TOP=22.7
SLOT_BACK=8.4
CLOSED_DEGREES=100.

def angle(sign,legacy_doors):
    return sign*(10.-legacy_doors)*CLOSED_DEGREES/80.
