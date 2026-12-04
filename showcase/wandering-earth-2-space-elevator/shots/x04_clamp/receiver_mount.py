"""Stationary underside of the SEV-02 guide pod and its load-bearing socket saddle."""

import math
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import sr
from mathutils import Euler, Vector


FOCAL_PX = 1280 * 40 / 36
POD_SCALE = .55
POD_ROTATION = (-90, -29, 16)
# Native +X end of pod D, on the outer steel floor of its booster bay.
POD_DATUM = Vector((43.2, -14.7, -6.7 + .95))


def mount_point(u, v, depth):
    return Vector(((u - 640) * depth / FOCAL_PX, depth, (282 - v) * depth / FOCAL_PX))


def casting(name, profile, front, back, mat, bevel):
    """One constant-section casting. The front and rear face share a real extrusion axis."""
    face = [mount_point(x, y, front) for x, y in profile]
    rear = [p + Vector((0, back - front, 0)) for p in face]
    n = len(face)
    vertices = face + rear
    # Screen-clockwise -> outward rear normal (+Y).
    faces = [list(reversed(range(n))), list(range(n, 2*n))]
    faces += [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(mat)
    mod = obj.modifiers.new("Cast edge radius", "BEVEL")
    mod.width, mod.segments = bevel, 3
    mod.harden_normals = True
    obj.modifiers.new("Cast face normals", "WEIGHTED_NORMAL")
    return obj


def build_mount(M):
    """Place the native car and a stepped saddle. Socket datum (617,342) is at Y=4.48."""
    rotation = Euler(tuple(map(math.radians, POD_ROTATION)))
    floor_edge = mount_point(543, 350, 5.98)
    root = sr.asset.load("car", name="SEV-02 docked", rot=POD_ROTATION, scale=POD_SCALE,
                         loc=floor_edge - rotation.to_matrix() @ (POD_SCALE * POD_DATUM))
    pieces = []

    def part(name, footprint, near, far, surface, bevel=.008):
        ob = casting(name, footprint, near, far, M[surface], bevel)
        pieces.append(ob)
        return ob

    # The flanged perimeter carries load into the pod skin. Its lower return turns down
    # under the two fastening ears. Gaps between these castings stay open from the side.
    part("Receiver perimeter weldment",
         [(64,54),(108,63),(449,151),(469,159),(486,185),(491,211),
          (515,243),(524,338),(553,376),(580,382),(641,441),(658,462),
          (662,498),(637,508),(504,355),(470,280),(448,202),(97,114)],
         5.28, 6.23, "car", .015)
    part("Receiver inset upper rail",
         [(91,78),(446,164),(463,175),(480,202),(480,215),(460,188),(443,179),(91,91)],
         5.245, 5.31, "hull_mid", .005)
    part("Receiver lower forged foot",
         [(496,292),(524,307),(548,353),(573,370),(627,416),(654,453),
          (654,474),(636,477),(524,369),(500,336)], 4.87, 5.48, "metal_soft", .013)
    part("Receiver shoe edge",
         [(546,361),(573,370),(628,415),(650,448),(650,460),(621,428),(562,382)],
         4.845, 4.885, "hull_mid", .006)

    # Behind the bolt-on cheek a narrow triangular web carries the spindle load to
    # the bottom of the saddle. The bright gap above its diagonal is visible when open.
    part("Socket diagonal web",
         [(548,199),(561,201),(581,229),(609,282),(615,314),(608,322),
          (594,295),(569,248),(549,230)], 4.75, 5.19, "car_shadow", .007)
    part("Socket load pad",
         [(586,275),(599,277),(610,291),(617,308),(625,311),(625,365),
          (611,383),(596,370),(584,333)], 4.47, 5.08, "metal", .008)
    part("Receiver upright casting",
         [(496,207),(509,197),(550,193),(566,201),(577,217),(581,337),
          (577,359),(566,373),(531,372),(517,361),(514,323),(506,295),(495,279)],
         4.82, 5.29, "car_shadow", .018)
    part("Receiver retaining strap",
         [(496,200),(519,199),(533,207),(531,240),(524,253),(523,314),
          (518,320),(504,315),(502,285),(501,249),(491,242)],
         4.76, 4.90, "metal_soft", .007)
    for u, v, radius in [(509,220,.024), (513,303,.019)]:
        p = mount_point(u, v, 4.752)
        pieces.append(sr.geo.cyl("Receiver strap rivet", radius, .021, p, (90,0,0),
                                 verts=24, bevel=.004, mat=M["metal"]))
    bpy.context.view_layer.update()
    for obj in pieces:
        obj.parent = root
        obj.matrix_parent_inverse = root.matrix_world.inverted()
    return root
