"""Asset libraries: build/assets/<asset>.blend holds one collection named after the asset."""
import os

import bpy

from .util import ROOT, die, vec3, euler_deg, link

ASSET_DIR = os.path.join(ROOT, "build", "assets")


def path_of(asset_name):
    return os.path.join(ASSET_DIR, f"{asset_name}.blend")


def save(collection, asset_name):
    """Write build/assets/<asset_name>.blend containing `collection` (renamed to asset_name),
    all its objects, child collections and everything they use (meshes, materials, images)."""
    if isinstance(collection, str):
        c = bpy.data.collections.get(collection)
        if c is None:
            die(f"asset.save: no collection named '{collection}'")
        collection = c
    if not isinstance(collection, bpy.types.Collection):
        die(f"asset.save: first argument must be a collection, got {type(collection)}")
    objs = list(collection.all_objects)
    if not objs:
        die(f"asset.save: collection '{collection.name}' is empty")
    if collection.name != asset_name:
        other = bpy.data.collections.get(asset_name)
        if other is not None and other != collection:
            other.name = asset_name + "_old"
        collection.name = asset_name
    bpy.context.view_layer.update()
    os.makedirs(ASSET_DIR, exist_ok=True)
    p = path_of(asset_name)
    tmp = p + ".tmp.blend"
    blocks = {collection} | set(objs) | set(collection.children_recursive)
    bpy.data.libraries.write(tmp, blocks, path_remap='ABSOLUTE', fake_user=True, compress=False)
    os.replace(tmp, p)
    mn, mx = _bbox(objs)
    print(f"[sr] asset '{asset_name}' saved: {p}  objects={len(objs)}  "
          f"bbox size=({mx[0]-mn[0]:.2f}, {mx[1]-mn[1]:.2f}, {mx[2]-mn[2]:.2f}) m")
    return p


def _bbox(objs):
    from mathutils import Vector
    mn = [1e30] * 3
    mx = [-1e30] * 3
    for o in objs:
        if o.type not in {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META'}:
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for i in range(3):
                mn[i] = min(mn[i], w[i])
                mx[i] = max(mx[i], w[i])
    if mn[0] > mx[0]:
        return [0, 0, 0], [0, 0, 0]
    return mn, mx


def _template(asset_name):
    """The appended (not scene-linked) source collection for an asset, appended once per file."""
    key = f"__src__{asset_name}"
    for c in bpy.data.collections:
        if c.get("sr_template") == key:
            return c
    p = path_of(asset_name)
    if not os.path.isfile(p):
        die(f"asset.load: {p} not found - build the asset first (bash tools/bl.sh assets/{asset_name}/build.py)")
    with bpy.data.libraries.load(p, link=False) as (src, dst):
        if asset_name in src.collections:
            dst.collections = [asset_name]
        elif src.collections:
            print(f"[sr] WARNING asset.load: {p} has no collection '{asset_name}', using '{src.collections[0]}'")
            dst.collections = [src.collections[0]]
        else:
            die(f"asset.load: {p} contains no collection")
    c = dst.collections[0]
    c["sr_template"] = key
    c.use_fake_user = False
    for o in c.all_objects:
        o.use_fake_user = False
    return c


def load(asset_name, name=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Put a copy of the asset into the scene under a new empty and return the empty.
    The copy lives in its own collection (named `name` or asset_name, Blender adds .001 on repeats).
    Objects are real, editable objects; meshes/materials are shared between copies of the same
    asset (editing one copy's mesh data changes all copies - use obj.data = obj.data.copy() first)."""
    tpl = _template(asset_name)
    nm = name or asset_name
    sc = bpy.context.scene
    coll = bpy.data.collections.new(nm)
    sc.collection.children.link(coll)
    coll["sr_asset"] = asset_name
    root = bpy.data.objects.new(nm, None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 1.0
    root["sr_asset"] = asset_name
    coll.objects.link(root)
    root.location = vec3(loc, "loc")
    root.rotation_euler = euler_deg(rot)
    root.scale = vec3(scale, "scale")
    src_objs = list(tpl.all_objects)
    mapping = {}
    for o in src_objs:
        n = o.copy()
        mapping[o] = n
        coll.objects.link(n)
    for o, n in mapping.items():
        # parenting inside the asset
        if o.parent in mapping:
            n.parent = mapping[o.parent]
            n.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        else:
            # matrix_basis (loc/rot/scale), not matrix_world: the stored world matrix of
            # appended, never-evaluated objects can be stale (identity)
            n.parent = root
            n.matrix_parent_inverse.identity()
            n.matrix_basis = o.matrix_basis.copy()
        # remap object references (constraints, modifiers) to the copies
        for con in getattr(n, "constraints", []):
            t = getattr(con, "target", None)
            if t in mapping:
                con.target = mapping[t]
        for md in getattr(n, "modifiers", []):
            for prop in md.bl_rna.properties:
                if prop.type == 'POINTER' and not prop.is_readonly:
                    v = getattr(md, prop.identifier, None)
                    if isinstance(v, bpy.types.Object) and v in mapping:
                        setattr(md, prop.identifier, mapping[v])
    print(f"[sr] asset '{asset_name}' loaded as '{root.name}' ({len(mapping)} objects)")
    return root
