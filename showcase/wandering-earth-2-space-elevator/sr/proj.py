"""Screen-space placement helpers (DESIGN.md section 14).

Pixel coordinates are in the 1280x564 REFERENCE frame, origin top-left, x right, y down - regardless
of the scene's render percentage. depth = distance along the camera's view axis (not along the ray).
The camera is evaluated at `frame` (animated location / rotation / shake / lens / shift)."""
import bpy
from mathutils import Matrix, Vector

from .util import die, vec3, link, set_material

W, H = 1280, 564


def _cam_at(cam, frame):
    """(view matrix world->camera, projection matrix) of the camera evaluated at `frame`."""
    if cam is None or cam.type != 'CAMERA':
        die("proj: cam must be a camera object")
    sc = bpy.context.scene
    keep = (sc.frame_current, sc.frame_subframe)
    sc.frame_set(int(frame))
    dg = bpy.context.evaluated_depsgraph_get()
    ce = cam.evaluated_get(dg)
    view = ce.matrix_world.inverted()
    P = ce.calc_matrix_camera(dg, x=W, y=H, scale_x=1.0, scale_y=1.0)
    sc.frame_set(keep[0], subframe=keep[1])
    return view, P


def project(cam, frame, point):
    """World point -> (px, py, depth) in the reference frame at `frame`. depth < 0 = behind camera."""
    view, P = _cam_at(cam, frame)
    pc = view @ vec3(point, "point")
    c = P @ Vector((pc.x, pc.y, pc.z, 1.0))
    w = c.w if abs(c.w) > 1e-12 else 1e-12
    return ((c.x / w + 1.0) * 0.5 * W, (1.0 - c.y / w) * 0.5 * H, -pc.z)


def _unproject_with(view, P, px, depth):
    xn = 2.0 * float(px[0]) / W - 1.0
    yn = 1.0 - 2.0 * float(px[1]) / H
    z = -float(depth)
    w = P[3][2] * z + P[3][3]
    x = (xn * w - P[0][2] * z - P[0][3]) / P[0][0]
    y = (yn * w - P[1][2] * z - P[1][3]) / P[1][1]
    return view.inverted() @ Vector((x, y, z))


def unproject(cam, frame, px, depth):
    """Pixel (x, y) in the reference frame + depth along the view axis -> world point."""
    if depth <= 0:
        die(f"unproject: depth must be > 0, got {depth}")
    view, P = _cam_at(cam, frame)
    return _unproject_with(view, P, px, depth)


def _bbox_world(obj):
    bpy.context.view_layer.update()
    pts = []
    for o in [obj] + list(obj.children_recursive):
        if o.type in {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META'}:
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    return pts


def place_at(obj, cam, frame, px, depth, height_px=None):
    """Move obj so its origin projects to pixel px at `depth`. If height_px is given, also scale it
    uniformly (about its origin) so its bounding box (incl. children) spans height_px pixels
    vertically at that frame. Returns obj."""
    target = unproject(cam, frame, px, depth)
    mw = obj.matrix_world.copy()
    mw.translation = target
    obj.matrix_world = mw
    if height_px:
        if height_px <= 0:
            die("place_at: height_px must be > 0")
        view, P = _cam_at(cam, frame)
        for _ in range(4):                      # perspective makes span non-linear in scale: iterate
            pts = _bbox_world(obj)
            if not pts:
                die(f"place_at: '{obj.name}' has no geometry to measure height_px")
            ys = []
            for p in pts:
                pc = view @ p
                c = P @ Vector((pc.x, pc.y, pc.z, 1.0))
                ys.append((1.0 - c.y / c.w) * 0.5 * H)
            span = max(ys) - min(ys)
            if span < 1e-6:
                die(f"place_at: '{obj.name}' has zero projected height")
            f = height_px / span
            if abs(f - 1.0) < 1e-4:
                break
            obj.scale = obj.scale * f          # scaling about the origin keeps the origin on target
    return obj


def quad_at(name, cam, frame, corners_px, depths, mat=None):
    """Quad mesh whose 4 corners project to corners_px (list of 4 (x, y), in order around the quad)
    at depths (one number or 4). Has a UV map (corner order -> (0,0),(1,0),(1,1),(0,1)), so
    sr.mat.image(..., coords="uv") maps an image onto it. Origin at the centroid."""
    if len(corners_px) != 4:
        die("quad_at: corners_px needs 4 points")
    ds = [depths] * 4 if isinstance(depths, (int, float)) else list(depths)
    if len(ds) != 4:
        die("quad_at: depths must be one number or 4 numbers")
    view, P = _cam_at(cam, frame)
    pts = [_unproject_with(view, P, c, d) for c, d in zip(corners_px, ds)]
    return _mesh_from(name, pts, [(0, 1, 2, 3)], mat, uv=True)


def box_at(name, cam, frame, rect_px, depth, thickness, mat=None):
    """Camera-facing box: its front face at `depth` covers the pixel rectangle rect_px = (x0, y0, x1, y1);
    it extends `thickness` metres away from the camera. Origin at the front-face centre."""
    x0, y0, x1, y1 = [float(v) for v in rect_px]
    view, P = _cam_at(cam, frame)
    front = [_unproject_with(view, P, c, depth) for c in ((x0, y1), (x1, y1), (x1, y0), (x0, y0))]
    fwd = (view.inverted().to_3x3() @ Vector((0, 0, -1))).normalized()
    back = [p + fwd * float(thickness) for p in front]
    faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    return _mesh_from(name, front + back, faces, mat, origin=sum(front, Vector()) / 4)


def _mesh_from(name, pts, faces, mat, uv=False, origin=None):
    o_w = origin if origin is not None else sum(pts, Vector()) / len(pts)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p - o_w) for p in pts], [], faces)
    if uv:
        uvl = me.uv_layers.new(name="UVMap")
        for loop, uvv in zip(me.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            uvl.data[loop.index].uv = uvv
    me.update()
    me.validate()
    obj = bpy.data.objects.new(name, me)
    obj.location = o_w
    link(obj)
    set_material(obj, mat)
    return obj


def anchor(name, world_point_or_obj, parent=None):
    """Create or move the empty 'anchor:<name>'. Given an object, the anchor sits at its origin and is
    parented to it; given a point, it sits there (parented to `parent` if given, keeping its world
    position). tools/anchors.py projects these against LINES.json. Returns the empty."""
    nm = f"anchor:{name}"
    e = bpy.data.objects.get(nm)
    if e is None:
        e = bpy.data.objects.new(nm, None)
        e.empty_display_type = 'SPHERE'
        e.empty_display_size = 0.1
        link(e, bpy.context.scene.collection)
    bpy.context.view_layer.update()
    if isinstance(world_point_or_obj, bpy.types.Object):
        par = world_point_or_obj
        wp = par.matrix_world.translation.copy()
    else:
        par = parent
        wp = vec3(world_point_or_obj, "world point")
    e.parent = None
    e.matrix_world = Matrix.Translation(wp)
    if par is not None:
        e.parent = par
        e.matrix_parent_inverse = par.matrix_world.inverted()
    return e
