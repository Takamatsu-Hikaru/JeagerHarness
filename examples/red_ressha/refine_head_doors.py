"""Rebuild only the reference-defined surface features of the two head doors.

Blender: --background INPUT.blend --python-exit-code 1 --python THIS.py --
  --out D:/cadjeagerbench-runtime/red-ressha/head-rebuild/c7-01

The original hierarchy, carrier, fixed pin, animation and frame transforms are
retained. This makes an independent, unaccepted candidate, with no rendering.
The same edit can be replayed on a newer reviewed input .blend.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import sys

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
from geometry import mesh, profile, box, cylinder


REFERENCES = [
    'D:/Temp/codex-clipboard-0a82f8f1-5cdd-4b1a-916e-dd276084343a.jpg',
    'D:/Temp/codex-clipboard-6f463cdd-d3ce-4fd1-8c79-1cf2c7b01e25.jpg',
    'D:/Temp/codex-clipboard-d6f0f1d9-8300-4dc9-b7b5-8d88e31fb52c.jpg',
]
PROTECTED = ['HEAD_door_L', 'HEAD_door_R', 'DOOR_panel_frame_-1',
             'DOOR_panel_frame_1', 'black rotating door carrier -1',
             'black rotating door carrier 1', 'door fixed internal pivot -1',
             'door fixed internal pivot 1']
OUTLINE = [(0, 2), (18.5, 2), (19.2, 29), (14.9, 34.3), (2.2, 35), (0, 32)]
POCKET = [(2.65, 16.3), (16.15, 16.3), (16.15, 29.2),
          (13.35, 32.1), (2.65, 32.1)]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fingerprint(value):
    return hashlib.sha256(repr(value).encode('utf-8')).hexdigest()


def allowed_existing(name):
    prefixes = ('door moulded silver ', 'door upper recessed field ',
                'door raised border ', 'door lower field ',
                'door leading mould rib ', 'door front recessed fastener ',
                'door surface ')
    return name.startswith(prefixes)


def snapshot():
    """Hash actual evaluated geometry, world transforms, parents and materials."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    result = {}
    for obj in bpy.data.objects:
        if allowed_existing(obj.name):
            continue
        value = {'world': [tuple(row) for row in obj.matrix_world],
                 'local': [tuple(row) for row in obj.matrix_local],
                 'parent': obj.parent.name if obj.parent else None,
                 'type': obj.type, 'hidden': (obj.hide_render, obj.hide_viewport),
                 'materials': [m.name if m else None for m in obj.data.materials]
                 if obj.type in ('MESH', 'CURVE') else []}
        if obj.type == 'MESH':
            ev = obj.evaluated_get(depsgraph)
            data = ev.to_mesh()
            value['evaluated'] = ([tuple(v.co) for v in data.vertices],
                                  [tuple(p.vertices) for p in data.polygons])
            value['raw'] = ([tuple(v.co) for v in obj.data.vertices],
                            [tuple(p.vertices) for p in obj.data.polygons])
            ev.to_mesh_clear()
        result[obj.name] = fingerprint(value)
    return result


def materials_snapshot():
    result = {}
    for mat in bpy.data.materials:
        value = [tuple(mat.diffuse_color), mat.use_nodes]
        if mat.use_nodes:
            for node in mat.node_tree.nodes:
                sockets = []
                for socket in node.inputs:
                    if hasattr(socket, 'default_value'):
                        val = socket.default_value
                        try:
                            val = tuple(val)
                        except TypeError:
                            pass
                        sockets.append((socket.name, val))
                value.append((node.name, node.bl_idname, sockets))
            value.append([(l.from_node.name, l.from_socket.name, l.to_node.name,
                           l.to_socket.name) for l in mat.node_tree.links])
        result[mat.name] = fingerprint(value)
    return result


def apply_modifiers(obj):
    for other in bpy.context.selected_objects:
        other.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)


def boolean(target, cutter, operation='DIFFERENCE'):
    apply_modifiers(cutter)
    apply_modifiers(target)
    bpy.context.view_layer.objects.active = target
    mod = target.modifiers.new('reference surface ' + operation.lower(), 'BOOLEAN')
    mod.operation = operation
    mod.solver = 'EXACT'
    mod.object = cutter
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def round_poly(points, distance=.65, steps=5):
    """Round a planar corner by a quadratic arc; retains clipped top corner."""
    values = [Vector(p) for p in points]
    result = []
    for i, at in enumerate(values):
        before, after = values[i - 1], values[(i + 1) % len(values)]
        d = min(distance, (before-at).length*.3, (after-at).length*.3)
        start = at + (before-at).normalized()*d
        end = at + (after-at).normalized()*d
        for j in range(steps + 1):
            t = j/steps
            result.append(tuple((1-t)**2*start + 2*(1-t)*t*at + t*t*end))
    return result


def cavity(target, name, points, sign, floor, parent, bevel=.13):
    lo, hi = sorted((sign*floor, sign*2.5))
    cutter = profile(name, round_poly(points), lo, hi, None, parent,
                     plane='YZ', bevel=bevel)
    boolean(target, cutter)


def floor_grain(sign, parent, material):
    """Low-amplitude, real relief on the pocket floor, not a raised plaque.

    The 0.03 mm amplitude is an explicit visual hypothesis, not a measurement.
    Border tapers to zero and its underside is embedded in the pocket floor.
    """
    verts = []
    faces = []
    ny, nz = 85, 101
    for j in range(nz):
        z = 16.9 + j/(nz-1)*14.5
        ymax = 15.55 - max(0, z-28.8)
        for i in range(ny):
            y = 3.25 + i/(ny-1)*(ymax-3.25)
            edge = min(i, ny-1-i, j, nz-1-j)
            fade = min(1, edge/2)
            n = math.sin(i*12.9898 + j*78.233)*43758.5453
            n -= math.floor(n)
            verts.append((sign*(.800 + (.007+.030*n)*fade), y, z))
    for j in range(nz-1):
        for i in range(ny-1):
            a = j*ny+i
            faces.extend(((a, a+1, a+ny+1), (a, a+ny+1, a+ny)))
    obj = mesh(f'door surface grained pocket floor {sign}', verts, faces,
               material, parent, smooth=True)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    if sum(f.normal.x for f in bm.faces)*sign < 0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    solid = obj.modifiers.new('embedded pocket-floor skin', 'SOLIDIFY')
    solid.thickness = .06
    solid.offset = -1
    apply_modifiers(obj)
    return obj


def rebuild(sign):
    parent = bpy.data.objects[f'DOOR_panel_frame_{sign}']
    material = bpy.data.materials['gray_plastic']
    target = profile(f'door moulded silver {sign}', OUTLINE, -1.45, 1.45,
                     material, parent, plane='YZ', bevel=.43)
    apply_modifiers(target)
    cavity(target, f'door upper pocket cutter {sign}', POCKET, sign, .80, parent)
    # Middle band is surviving surface between these cuts, not an added block.
    cavity(target, f'door lower groove cutter {sign}',
           [(1.05, 11.65), (17.95, 11.65), (17.95, 12.13), (1.05, 12.13)],
           sign, 1.04, parent, bevel=.055)
    # The underside of the inset remains broad and almost flat in the photo.
    cavity(target, f'door lower panel cutter {sign}',
           [(1.25, 3.0), (17.6, 3.0), (17.85, 11.25), (1.25, 11.25)],
           sign, 1.29, parent, bevel=.065)
    # A continuous raised leading-edge field receives five cuts, leaving six
    # connected lands. This gives a moulded rib field instead of separate bars.
    rib_field = box(f'door rib field cutter {sign}', (0, -.03, 7.6),
                    (2.78, .66, 7.9), material, parent, bevel=.28)
    boolean(target, rib_field, 'UNION')
    for j in range(5):
        groove = box(f'door rib groove cutter {sign} {j}', (0, -.48, 4.95+j*1.25),
                     (3.6, 1.15, .43), None, parent, bevel=.12)
        boolean(target, groove)
    # Small top fastener is sunk into a chamfered seat in the frontal strip.
    seat = box(f'door fastener seat cutter {sign}', (0, .05, 27.8),
               (1.7, .90, 2.05), None, parent, bevel=.20)
    boolean(target, seat)
    bore = cylinder(f'door fastener bore cutter {sign}', (0, .48, 27.8),
                    .48, 1.1, None, parent, axis=(0,1,0), segments=24, bevel=.04)
    boolean(target, bore)
    fastener = cylinder(f'door front recessed fastener {sign}', (0, .50, 27.8),
                        .38, .20, bpy.data.materials['gunmetal'], parent,
                        axis=(0,1,0), segments=24, bevel=.045)
    apply_modifiers(fastener)
    # Soften newly cut feature lips; preserve a visibly defined moulded edge.
    mod = target.modifiers.new('small cut-edge radius', 'BEVEL')
    mod.width = .055
    mod.segments = 2
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(25)
    apply_modifiers(target)
    norm = target.modifiers.new('weighted mould normals', 'WEIGHTED_NORMAL')
    norm.keep_sharp = True
    norm.weight = 40
    target['surface_reference'] = REFERENCES[0]
    target['surface_construction'] = 'boolean pocket / band groove / fused ribs / sunken screw seat'
    target['kinematics_changed'] = False
    floor = floor_grain(sign, parent, material)
    # Join the embedded skin to the pocket floor. The earlier loose skin made
    # a visible perimeter seam under cavity lighting and is not retained.
    boolean(target, floor, 'UNION')
    return target, None, fastener


def actual_checks(sign, target):
    apply_modifiers(target)
    bm = bmesh.new()
    bm.from_mesh(target.data)
    topology = {'vertices': len(bm.verts), 'faces': len(bm.faces),
                'nonmanifold_edges': sum(not e.is_manifold for e in bm.edges),
                'zero_area_faces': sum(f.calc_area() < 1e-10 for f in bm.faces)}
    tree = BVHTree.FromBMesh(bm)
    hits = {}
    for key, y, z, expected in [('upper_pocket_floor', 3.0, 24, .80),
                               ('middle_band', 9, 14, 1.45),
                               ('horizontal_groove', 9, 11.89, 1.04),
                               ('lower_field', 9, 7, 1.29)]:
        point, normal, index, distance = tree.ray_cast(Vector((sign*4, y, z)), Vector((-sign,0,0)))
        x = sign*point.x if point is not None else None
        hits[key] = {'measured_outer_coordinate_mm': x,
                     'expected_coordinate_mm': expected,
                     'depth_below_outer_surface_mm': 1.45-x if x is not None else None,
                     'pass': x is not None and abs(x-expected) < .02}
    point, _, _, _ = tree.ray_cast(Vector((sign*4, 9, 24)), Vector((-sign,0,0)))
    grain_x = sign*point.x if point is not None else None
    hits['grained_floor'] = {'measured_outer_coordinate_mm': grain_x,
                             'expected_coordinate_range_mm': [.800,.838],
                             'pass': grain_x is not None and .799 <= grain_x <= .838}
    # Front-facing seat ray is along +Y (front is negative local Y).
    point, _, _, _ = tree.ray_cast(Vector((.65, -4, 27.8)), Vector((0,1,0)))
    seat_y = point.y if point is not None else None
    hits['fastener_seat'] = {'measured_y_mm': seat_y,
                             'pass': seat_y is not None and seat_y > .25}
    bm.free()
    return {'topology': topology, 'surface_rays': hits,
            'pass': topology['nonmanifold_edges'] == 0 and topology['zero_area_faces'] == 0
                    and all(v['pass'] for v in hits.values())}


def render_review(out):
    """Temporary isolated gray views, with no changes saved to the blend."""
    out.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    parent = bpy.data.objects['DOOR_panel_frame_1']
    for obj in bpy.data.objects:
        obj.hide_render = not (allowed_existing(obj.name) and obj.parent == parent)
    cam_data = bpy.data.cameras.new('temporary door review camera')
    cam = bpy.data.objects.new('temporary door review camera', cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.hide_render = False
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = 40*parent.matrix_world.to_scale().z
    cam_data.clip_start = .01*parent.matrix_world.to_scale().z
    cam_data.clip_end = 200*parent.matrix_world.to_scale().z
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.render.resolution_x = 600
    scene.render.resolution_y = 760
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.film_transparent = False
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.studiolight_rotate_z = .5
    scene.display.shading.color_type = 'SINGLE'
    scene.display.shading.single_color = (.62, .65, .68)
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = 'BOTH'
    scene.display.shading.curvature_ridge_factor = 1.1
    scene.display.shading.curvature_valley_factor = 1.1
    scene.display.shading.show_specular_highlight = True
    scene.display.shading.background_type = 'WORLD'
    scene.world.color = (.14,.14,.14)
    scene.view_settings.view_transform = 'Standard'
    target = parent.matrix_world @ Vector((0,9,18))
    for name, local_position in [('outer_side', (80,9,18)),
                                 ('front_three_quarter', (39,-75,29)),
                                 ('inner_side', (-80,9,18))]:
        cam.location = parent.matrix_world @ Vector(local_position)
        cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath = str(out/f'{name}.png')
        bpy.ops.render.render(write_still=True)
    print('REVIEW_ONLY: three gray views written; input blend not saved')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--render-review-only', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source = Path(bpy.data.filepath)
    if not source.is_file():
        raise ValueError('load the reviewed input .blend first')
    if args.render_review_only:
        render_review(args.out)
        return
    args.out.mkdir(parents=True, exist_ok=True)
    candidate = args.out/'candidate.blend'
    if candidate.exists() or candidate.resolve() == source.resolve():
        raise FileExistsError('use a new independent candidate directory')
    for name in PROTECTED:
        if name not in bpy.data.objects:
            raise ValueError(f'missing protected mechanism object {name}')
    bpy.context.view_layer.update()
    before = snapshot()
    materials_before = materials_snapshot()
    source_hash = sha(source)
    protected_matrices = {name: [list(row) for row in bpy.data.objects[name].matrix_world]
                          for name in PROTECTED}
    old_names = sorted(o.name for o in bpy.data.objects if allowed_existing(o.name))
    for name in old_names:
        obj = bpy.data.objects[name]
        if obj.type != 'MESH' or obj.parent is None or not obj.parent.name.startswith('DOOR_panel_frame_'):
            raise ValueError(f'appearance whitelist object outside door frame: {name}')
        bpy.data.objects.remove(obj, do_unlink=True)
    checks = {}
    for sign in (-1,1):
        target, floor, fastener = rebuild(sign)
        checks[str(sign)] = actual_checks(sign, target)
    bpy.context.view_layer.update()
    after = snapshot()
    changed = sorted(name for name in set(before)|set(after) if before.get(name) != after.get(name))
    protected_after = {name: [list(row) for row in bpy.data.objects[name].matrix_world]
                       for name in PROTECTED}
    report = {'source': str(source), 'source_sha256': source_hash,
              'references': REFERENCES, 'replaced_appearance_objects': old_names,
              'allowed_objects': sorted(set(old_names) | {o.name for o in bpy.data.objects
                                                          if allowed_existing(o.name)}),
              'result_appearance_objects': sorted(o.name for o in bpy.data.objects
                                                  if allowed_existing(o.name)),
              'checks': checks, 'non_target_hashes_before': before,
              'non_target_hashes_after': after, 'unexpected_changed_objects': changed,
              'protected_matrices': protected_matrices,
              'protected_transforms_unchanged': protected_matrices == protected_after,
              'materials_unchanged': materials_before == materials_snapshot(),
              'operations': ['native mesh profile', 'exact boolean difference and union',
                             'native bevel', 'evaluated mesh ray measurements'],
              'rendering': 'not run; parent-coordinated visual check pending',
              'acceptance': 'UNREVIEWED: original/before/after, side and front clay required',
              'assumptions': {'pocket_depth_mm': .65, 'fine_grain_amplitude_mm': .03,
                              'absolute_scale': 'inherited approximate toy scale'}}
    valid = (not changed and report['protected_transforms_unchanged'] and
             report['materials_unchanged'] and all(c['pass'] for c in checks.values()))
    report['status'] = 'built_geometry_checks_passed' if valid else 'failed'
    (args.out/'door-surface-checks.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    if not valid:
        raise RuntimeError('door surface audit failed; candidate not saved')
    bpy.ops.wm.save_as_mainfile(filepath=str(candidate))
    if sha(source) != source_hash:
        raise RuntimeError('input file changed')
    report['candidate_path'] = str(candidate)
    report['candidate_sha256'] = sha(candidate)
    (args.out/'door-surface-checks.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('status','checks','unexpected_changed_objects',
                    'protected_transforms_unchanged','materials_unchanged','candidate_path')}, indent=2))


if __name__ == '__main__':
    main()
