"""Local lower-helmet reconstruction: one connected red/silver skin per side.

Load the reviewed asset, replace only the named lower covers and unsupported
temple clips, then save a candidate. No face, optics, top helmet or joint edit.
The hand-authored sections are the editable shape controls, not cylinders.
"""
from pathlib import Path
import argparse, hashlib, json, math, sys
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0, str(Path(__file__).parent))
from geometry import mesh

ALLOWED = [f'{p} {s}' for p in ('temple red cheek', 'temple silver casting') for s in (-1, 1)] + [
    'goggle temple retaining tab', 'goggle temple retaining tab.001']

# z, inner x, outer x, front y, rib relief, silver below next row.
# Transverse rails and the short neck share the red cover's actual vertices.
SECTIONS = [
    (1.15, 8.90, 14.05, -9.85, 0),
    (1.35, 8.65, 14.30, -10.25, 0),
    (1.65, 8.50, 14.45, -10.60, 0),
    (2.20, 8.50, 14.45, -10.68, 0),
    (2.55, 8.62, 14.30, -10.48, 0),
    (2.85, 8.72, 14.20, -10.05, .35),
    (3.15, 8.72, 14.20, -10.02, .40),
    (6.60, 8.72, 14.20, -10.02, .40),
    (6.90, 8.55, 14.40, -10.40, .06),
    (7.15, 8.45, 14.50, -10.65, 0),
    (7.65, 8.45, 14.50, -10.65, 0),
    (7.95, 8.58, 14.38, -10.40, 0),
    (8.20, 8.72, 14.20, -10.02, .28),
    (10.15, 8.72, 14.20, -10.02, .28),
    (10.40, 8.65, 14.25, -10.17, .08),
    (10.55, 8.60, 14.30, -10.45, 0),
    (10.80, 8.60, 14.30, -10.62, 0),
    (11.30, 8.65, 14.30, -10.68, 0),
    (13.00, 9.00, 14.25, -10.72, 0),
    (15.80, 9.60, 14.10, -10.60, 0),
    (16.75, 9.85, 13.90, -10.20, 0),
    (17.10, 10.00, 13.60, -9.90, 0),
]
U = [0, .025, .065, .13, .20, .26, .30, 1/3, .365, .40,
     .465, .535, .60, .635, 2/3, .70, .74, .80, .87, .935, .975, 1]


def signature(o):
    d = {'type': o.type, 'parent': o.parent.name if o.parent else None,
         'matrix': [v for row in o.matrix_world for v in row]}
    if o.type == 'MESH':
        d.update(vertices=[list(v.co) for v in o.data.vertices],
                 faces=[list(p.vertices) for p in o.data.polygons],
                 materials=[m.name if m else None for m in o.data.materials])
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()


def make_cover(sign, root, red, silver):
    rings = []
    for z, lo, hi, y, relief in SECTIONS:
        front = []
        for u in U:
            # Three broad flutes separated by two recessed valleys, all on
            # the same moulded surface. The outer third wraps rearward.
            arch = math.sin(math.pi * (u * 3 % 1)) ** 1.3
            wrap = .25 * (1-u)**3 + 1.20 * u**3
            front.append((sign*(lo+(hi-lo)*u), y+wrap-relief*arch, z))
        outer_y = front[-1][1]
        inner_y = front[0][1]
        # Smooth front-to-side turn, silver wrapping to y=-5.8, red to back.
        rings.append(front + [
            (sign*(hi+.13), outer_y+.30, z),
            (sign*(hi+.18), -7.5, z),
            (sign*(hi+.12), -5.8, z),
            (sign*(hi-.05), -1.0, z),
            (sign*(hi-.70), 3.0, z),
            (sign*(lo+.40), 3.0, z),
            (sign*lo, -.50, z),
            (sign*(lo-.05), -6.0, z),
            (sign*(lo-.08), inner_y+.35, z)])
    n = len(rings[0]); verts = [p for row in rings for p in row]
    faces = []; materials = []
    for j in range(len(rings)-1):
        for i in range(n):
            faces.append((j*n+i, j*n+(i+1)%n, (j+1)*n+(i+1)%n, (j+1)*n+i))
            # No silver front plate / red backing plate boundary. The paint
            # boundary uses shared mesh edges at z=10.40 and side y=-5.8.
            silver_region = SECTIONS[j+1][0] <= 10.40 and (i < len(U)+2 or i >= n-2)
            materials.append(int(silver_region))
    faces += [tuple(reversed(range(n))), tuple(range((len(rings)-1)*n, len(rings)*n))]
    materials += [1, 0]
    ob = mesh(f'temple red cheek {sign}', verts, faces, red, root, smooth=True)
    ob.data.materials.append(silver)
    for p, m in zip(ob.data.polygons, materials): p.material_index = m
    mod = ob.modifiers.new('small moulded profile edge radius', 'BEVEL')
    mod.width = .07; mod.segments = 3; mod.limit_method = 'ANGLE'; mod.angle_limit = .45
    # This cage remains small and available for subsequent native local edits.
    for name, predicate in [
        ('red visor end wrap', lambda v: v.co.z >= 10.4),
        ('silver neck and rails', lambda v: v.co.z <= 10.4),
        ('rear connection', lambda v: v.co.y >= -.5),
    ]:
        group = ob.vertex_groups.new(name=name)
        group.add([v.index for v in ob.data.vertices if predicate(v)], 1.0, 'REPLACE')
    ob['construction'] = 'one closed connected control shell; shared red/silver boundary; integral flutes and rails'
    ob['control_sections'] = json.dumps(SECTIONS)
    ob['reference'] = 'photo11 and photo13 front; 6f463cdd low front; 49cf3fcd side'
    return ob


def inspect(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    seen = set(); components = 0
    for v in bm.verts:
        if v in seen: continue
        components += 1; stack = [v]; seen.add(v)
        while stack:
            for e in stack.pop().link_edges:
                for w in e.verts:
                    if w not in seen: seen.add(w); stack.append(w)
    report = {'vertices': len(bm.verts), 'connected_components': components,
              'nonmanifold_edges': sum(not e.is_manifold for e in bm.edges),
              'red_silver_shared_edges': sum(e.is_manifold and len({f.material_index for f in e.link_faces}) == 2 for e in bm.edges)}
    bm.free()
    return report


def tree(ob):
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
    result = BVHTree.FromPolygons([ob.matrix_world @ v.co for v in me.vertices], [list(p.vertices) for p in me.polygons])
    ev.to_mesh_clear(); return result


def shorten_neck(out):
    """Native selected-row translation on the accepted connected mesh."""
    source = Path(bpy.data.filepath)
    names = [f'temple red cheek {s}' for s in (-1, 1)]
    protected = {o.name: signature(o) for o in bpy.data.objects if o.name not in names}
    movements = {13: -.65, 14: -.75, 15: -.75, 16: -.75, 17: -.50, 18: -.20}
    report = {}
    for name in names:
        ob = bpy.data.objects[name]
        if bpy.context.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
        original = [v.co.copy() for v in ob.data.vertices]
        rows = json.loads(ob['control_sections']); n = len(original)//len(rows)
        if len(original) != n*len(rows): raise ValueError('Control rows unavailable')
        for row, dz in movements.items():
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_mode(type='VERT')
            bpy.ops.mesh.select_all(action='DESELECT')
            bm = bmesh.from_edit_mesh(ob.data); bm.verts.ensure_lookup_table()
            for i in range(row*n, (row+1)*n): bm.verts[i].select_set(True)
            bmesh.update_edit_mesh(ob.data)
            world_delta = ob.matrix_world.to_3x3() @ Vector((0, 0, dz))
            bpy.ops.transform.translate(value=world_delta, orient_type='GLOBAL', use_proportional_edit=False)
            bpy.ops.object.mode_set(mode='OBJECT')
            rows[row][0] += dz
        ob['control_sections'] = json.dumps(rows)
        ob['last_edit'] = 'native selected-row Z translation; red/silver junction -0.75; upper rail and lower body fixed'
        for v, p in zip(ob.data.vertices, original):
            if abs(v.co.x-p.x)+abs(v.co.y-p.y) > 1e-6: raise RuntimeError('Lateral/depth protection failed')
            if v.index//n not in movements and (v.co-p).length > 1e-6: raise RuntimeError('Rail/body moved')
            expected = Vector((0, 0, movements.get(v.index//n, 0)))
            if (v.co-p-expected).length > 2e-6: raise RuntimeError('Native displacement amplitude failed')
        report[name] = dict(inspect(ob), moved_vertices=n*len(movements),
                            protected_raw_vertices=len(original)-n*len(movements),
                            max_xy_displacement=0, upper_rail_and_body_displacement=0)
    bpy.context.view_layer.update()
    if protected != {o.name: signature(o) for o in bpy.data.objects if o.name not in names}:
        raise RuntimeError('Protected scene changed')
    data = {'source': str(source), 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'allowed_objects': names, 'protected_objects': len(protected), 'protection_pass': True,
            'tools': ['native bpy.ops.transform.translate on selected section rows'],
            'row_deltas_mm': movements, 'checks': report,
            'reference_observation': 'Silver neck visible around 40px instead of original 20-30px. Keep upper transverse rail position; extend red wrap downward only.',
            'acceptance': 'pending original/before/after review'}
    (out/'construction.json').write_text(json.dumps(data, indent=2), encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'candidate.blend'))
    print(json.dumps(report))


def main():
    p = argparse.ArgumentParser(); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--shorten-neck', action='store_true')
    a = p.parse_args(sys.argv[sys.argv.index('--')+1:]); a.out.mkdir(parents=True, exist_ok=True)
    if a.shorten_neck:
        shorten_neck(a.out); return
    source = Path(bpy.data.filepath); root = bpy.data.objects['HEAD_sculpture']
    before = {o.name: signature(o) for o in bpy.data.objects if o.name not in ALLOWED}
    red = bpy.data.objects['temple red cheek 1'].data.materials[0]
    silver = bpy.data.objects['temple silver casting 1'].data.materials[0]
    for name in ALLOWED:
        ob = bpy.data.objects.get(name)
        if ob is None: raise ValueError(f'missing expected object {name}')
        bpy.data.objects.remove(ob, do_unlink=True)
    covers = [make_cover(s, root, red, silver) for s in (-1, 1)]
    bpy.context.view_layer.update()
    if before != {o.name: signature(o) for o in bpy.data.objects if o.name not in ALLOWED}:
        raise RuntimeError('Protected object changed')
    checks = {o.name: inspect(o) for o in covers}
    back = bpy.data.objects['head back casting']; backtree = tree(back)
    for o in covers:
        checks[o.name]['rear_casting_intersecting_surface_pairs'] = len(tree(o).overlap(backtree))
        if checks[o.name]['nonmanifold_edges'] or checks[o.name]['connected_components'] != 1:
            raise RuntimeError('Lower cover is not one closed connected surface')
    evidence = {'source': str(source), 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
        'allowed_objects': ALLOWED, 'protected_objects': len(before), 'protection_pass': True,
        'checks': checks, 'sections': SECTIONS,
        'reference_observation': 'Wide red cheek wraps the visor end; short silver neck, transverse rail, flutes and bottom rail continue this same envelope. Original shows no two suspended cylinders or uniform red backing frame.',
        'tools': ['hand-authored connected section mesh', 'per-face paint regions', 'native BEVEL', 'semantic vertex groups', 'BMesh connectivity', 'evaluated BVH surface intersection'],
        'scope': 'Local replacement of lower covers and invented visible clips. Shared surface proves continuity; rear surface intersections prove connection to back casting, not complete assembly clearance or likeness.',
        'acceptance': 'pending original/before/after, low view and side review'}
    (a.out/'construction.json').write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'candidate.blend'))
    print(json.dumps(checks))

if __name__ == '__main__': main()
