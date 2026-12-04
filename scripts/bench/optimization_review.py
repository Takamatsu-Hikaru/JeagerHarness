"""Read-only serial review benchmark; writes generated data only to the output argument."""

import argparse
from contextlib import ExitStack
import ctypes
from ctypes import wintypes
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[2]
DEMO = Path('D:/Craft/projects/kabutack-demo3')
APPEARANCE = Path('D:/Craft/runtime/verification/appearance-gate/2026-11-18/final')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
sys.path[:0] = [str(REPO / 'src'), str(DEMO)]


class Counters(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('faults', wintypes.DWORD)] + [
        (key, ctypes.c_size_t) for key in ('peak_ws', 'ws', 'peak_paged', 'paged',
                                          'peak_nonpaged', 'nonpaged', 'commit', 'peak_commit', 'private')]


def record(case, start, **values):
    counters = Counters()
    counters.size = ctypes.sizeof(counters)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1), ctypes.byref(counters), counters.size):
        raise ctypes.WinError()
    mem = {key: round(getattr(counters, key) / 2**20, 2) for key in ('ws', 'peak_ws', 'private', 'peak_commit')}
    print(json.dumps(dict(case=case, seconds=round(perf_counter()-start, 5), **mem, **values), allow_nan=False), flush=True)


def timed(label, action):
    stamp = perf_counter()
    result = action()
    record(label, stamp)
    return result


def demo(options):
    import numpy as np
    import build123d as cad
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepTools import BRepTools
    from OCP.Bnd import Bnd_Box
    from cad import anim, assembly, choreo
    from checks import collide

    groups = ('super_head', 'helmet', 'face')
    folder = options.out / 'brep'
    if options.read:
        index = json.loads((folder / 'index.json').read_text())
        layers = timed('sculpt.read', lambda: {group: {key: cad.import_brep(folder / file) for key, file in index[group].items()} for group in groups})
    else:
        layers = timed('sculpt.build', assembly.load_sculpts)
        if not all(layers.get(group) for group in groups):
            raise RuntimeError(layers)
        record('sculpt.retries', perf_counter(), retries=layers['retries'])
        folder.mkdir(exist_ok=True)
        index = {}
        stamp = perf_counter()
        for group in groups:
            index[group] = {}
            for key, shape in layers[group].items():
                file = f'{group}-{len(index[group])}.brep'
                if not cad.export_brep(shape, folder / file):
                    raise RuntimeError(file)
                index[group][key] = file
        (folder / 'index.json').write_text(json.dumps(index))
        record('sculpt.write', stamp, bytes=sum(file.stat().st_size for file in folder.glob('*.brep')))
    stamp = perf_counter()
    signature = {group: {key: [len(shape.solids()), shape.is_valid, shape.volume, list(shape.bounding_box().min), list(shape.bounding_box().max)]
                         for key, shape in layers[group].items()} for group in groups}
    record('sculpt.geometry', stamp, signature=signature)
    parts = timed('parts.build', lambda: assembly.build_parts(*(layers[key] for key in groups)))
    shapes = timed('part_bounds', lambda: collide.part_shapes(parts))
    timeline, duration = timed('timeline.clouds', lambda: choreo.build_timeline(parts))
    stamp = perf_counter()
    poses = {}
    for frame in range(options.frame, min(options.frame + options.count, timeline.frame_count(duration))):
        film_t = frame / timeline.fps
        master = timeline.film_map(film_t) if timeline.film_map else film_t
        matrix = timeline.matrices_at(master)
        skip = {'helmet'} if timeline.t_free is not None and master >= timeline.t_free else set()
        poses[frame] = (matrix, skip, master, timeline.lowest(matrix, tuple(skip)), assembly.check_limits(timeline.q_at(master)))
    record('poses', stamp, frames=list(poses), masters=[pose[2] for pose in poses.values()])
    native_op, common, world_bounds, argwhere = collide.BRepAlgoAPI_Common, collide.common_volume, collide.PartShapes.world_bounds, np.argwhere

    for lane in filter(None, options.lanes.split(',')):
        stamp = perf_counter()
        stats = dict.fromkeys(('boolean_s', 'bounds_s', 'boolean_build_s', 'calls', 'builds', 'nonfinite', 'overlap_candidates'), 0)
        volumes, hits = [], []
        cache = {} if lane not in ('no-cache', 'parallel') else None

        class Operator:
            def __init__(self):
                self.op = native_op()

            def __getattr__(self, key):
                return getattr(self.op, key)

            def SetRunParallel(self, enabled):
                self.op.SetRunParallel(lane == 'parallel' or enabled)

            def Build(self):
                start = perf_counter()
                stats['builds'] += 1
                try:
                    return self.op.Build()
                finally:
                    stats['boolean_build_s'] += perf_counter() - start

        def count_common(*operands):
            start = perf_counter()
            value = common(*operands)
            count_common.last = getattr(common, 'last', None)
            volumes.append(value if math.isfinite(value) else None)
            stats['nonfinite'] += not math.isfinite(value)
            stats['boolean_s'] += perf_counter() - start
            stats['calls'] += 1
            return value

        def count_bounds(*args):
            start = perf_counter()
            result = world_bounds(*args)
            stats['bounds_s'] += perf_counter() - start
            return result

        def count_candidates(array):
            result = argwhere(array)
            stats['overlap_candidates'] += len(result)
            return result

        frames = [frame for frame in poses if lane != 'every2' or frame % 2 == 0]
        with patch.object(collide, 'common_volume', count_common), patch.object(collide, 'BRepAlgoAPI_Common', Operator), \
             patch.object(collide.PartShapes, 'world_bounds', count_bounds), patch.object(np, 'argwhere', count_candidates):
            for frame in frames:
                matrix, skip, *_ = poses[frame]
                common.last = None
                result, _ = collide.interference(shapes, matrix, skip, tol=.3, cache=cache)
                hits.extend((frame, part, other, value if math.isfinite(value) else None, bounds) for part, other, value, bounds in result)
        record('interference.' + lane, stamp, **stats, hits=hits, frames=frames,
               above={str(tol): sum(v > tol for v in volumes if v is not None) for tol in (0, .05, .15, .3, .6)}, volumes=volumes,
               ground=min(poses[frame][3] for frame in frames), limits=sum(bool(poses[frame][4]) for frame in frames))

    if not options.ground:
        return
    samples = [0, 4, 12, 20, 29, 35, 38, 39, 40, 41, 45, 60, 72, 80]
    matrices = [timeline.matrices_at(stamp) for stamp in samples]
    stamp = perf_counter()
    exact = []
    for matrix in matrices:
        lows = []
        for key, pieces in parts.items():
            if key == 'helmet' or key not in matrix:
                continue
            for shape in pieces.values():
                box = Bnd_Box()
                BRepBndLib.AddOptimal_s(assembly.xform(shape, matrix[key]).wrapped, box, False, False)
                lows.append(box.CornerMin().Z())
        exact.append(min(lows))
    record('ground.brep', stamp, values=exact, times=samples)
    for tol in (.15, .03, .01):
        for pieces in parts.values():
            for shape in pieces.values():
                BRepTools.Clean_s(shape.wrapped)
        stamp = perf_counter()
        timeline.clouds = anim.vertex_clouds(parts, tol)
        values = [timeline.lowest(matrix) for matrix in matrices]
        record('ground.mesh', stamp, tolerance=tol, vertices=sum(map(len, timeline.clouds.values())),
               delta=(np.array(values)-exact).tolist(), values=values)


def backend_swept(options):
    from mechharness import backend, swept_clearance as swept
    import build123d

    scene = options.out / 'backend'
    source = REPO / 'examples/transformation_motion/swing_arm.py'
    totals, counts = {}, {}

    def wrap(label, action):
        def measure(*args, **kwargs):
            stamp = perf_counter()
            out = action(*args, **kwargs)
            totals[label] = totals.get(label, 0) + perf_counter()-stamp
            counts[label] = counts.get(label, 0) + 1
            return out
        return measure

    with ExitStack() as stack:
        for owner, label in ((backend, '_load_source'), (build123d, 'export_step'), (build123d, 'export_stl')):
            stack.enter_context(patch.object(owner, label, wrap(label, getattr(owner, label))))
        stamp = perf_counter()
        cold = backend.build_scene(source, scene)
        record('backend.cold', stamp, phases=totals, calls=counts, versions=backend.versions())
        stamp = perf_counter()
        warm = backend.build_scene(source, scene)
        record('backend.warm', stamp, equal=cold == warm, calls=counts)
    loaded = timed('backend.load_shapes', lambda: backend.load_shapes(cold))
    record('backend.roundtrip', perf_counter(), geometry=[(item['id'], item['properties']['volume'], loaded[item['id']].volume) for item in cold['definitions']])
    for label, target, part, margin, budget in [('clear', -1.5*math.pi, 'blocker', .1, 4096),
                                                ('collision', .5*math.pi, 'blocker', .1, 4096),
                                                ('budget', -1.5*math.pi, 'dock', 0, 12)]:
        spec = {'inputs': [{'t': 0, 'drivers': {'swing': -math.pi/2}}, {'t': 1, 'drivers': {'swing': target}}],
                'checks': [{'a': 'arm', 'b': part, 'min_distance': margin}], 'max_intervals': budget}
        for variant in ('normal', 'reuse'):
            totals, counts = {}, {}
            with ExitStack() as stack:
                if variant == 'reuse':
                    stack.enter_context(patch.object(backend, 'load_shapes', lambda _: loaded))
                for owner, name in ((backend, 'load_shapes'), (backend, 'transform_shape'), (swept, '_measure'), (swept, '_volume'), (swept.kinematics, 'solve')):
                    stack.enter_context(patch.object(owner, name, wrap(name, getattr(owner, name))))
                stamp = perf_counter()
                data = swept.review_swept_clearance(cold, spec, options.out / f'sweep-{label}-{variant}')
                digest = hashlib.sha256(Path(data.pop('report_path')).read_bytes()).hexdigest()
                record('sweep.' + label + '.' + variant, stamp, phases=totals, calls=counts, data=data, sha=digest)


def appearance(_):
    from PIL import Image
    import numpy as np

    for name in ('v1', 'positive'):
        stamp = perf_counter()
        directory = APPEARANCE / ('image-' + name)
        masks = []
        for filename in ('candidate-mask.png', 'reference-mask.png', 'excluded-occlusion.png'):
            with Image.open(directory / filename) as image:
                masks.append(np.asarray(image.convert('L')) > 127)
        candidate, reference, excluded = masks
        values = []
        for dx in (-8, -4, 0, 4, 8):
            for dy in (-8, -4, 0, 4, 8):
                moved = np.zeros_like(candidate)
                moved[max(dy,0):len(moved)+min(dy,0), max(dx,0):moved.shape[1]+min(dx,0)] = candidate[max(-dy,0):len(moved)-max(dy,0), max(-dx,0):moved.shape[1]-max(dx,0)]
                valid = ~excluded
                values.append([dx, dy, int((moved & reference & valid).sum()) / int(((moved | reference) & valid).sum())])
        record('appearance.' + name, stamp, ious=values, shape=reference.shape, excluded=int(excluded.sum()))


def numpy_case(_):
    stamp = perf_counter()
    import numpy as np

    output = np.arange(4096, dtype=float).reshape(64, 64)
    record('numpy', stamp, result=float((output @ output.T).sum()), configured=os.getenv('OPENBLAS_NUM_THREADS'))


def workbench(_):
    from urllib.request import urlopen
    from threading import Thread
    from mechharness.workbench.server import make_server

    with make_server(REPO, (REPO, DEMO), 0) as server:
        worker = Thread(target=server.serve_forever, kwargs={'poll_interval': .01})
        worker.start()
        try:
            for name in ('runs', 'deliverables', 'library', 'proposals') * 2:
                stamp = perf_counter()
                with urlopen(f'http://127.0.0.1:{server.server_port}/api/{name}', timeout=10) as reply:
                    raw = reply.read()
                record('workbench.' + name, stamp, size=len(raw), sha=hashlib.sha256(raw).hexdigest())
        finally:
            server.shutdown()
            worker.join()


def controls(options):
    import numpy as np
    from build123d import Box, Pos
    from OCP.TopoDS import TopoDS_Shape
    from checks import collide

    a = Box(1, 1, 1)
    b = Box(1, 1, 1)
    stamp = perf_counter()
    threshold = []
    for expected in (0, .05, .2999999, .3, .3000001, .6, 1):
        measured = collide.common_volume(a, Pos(1-expected, 0, 0) * b)
        threshold.append([expected, measured, measured > .3, round(measured, 3)])
    record('threshold', stamp, values=threshold)
    shapes = collide.part_shapes({'fixed': {'body': a}, 'moving': {'body': b}})
    stamp = perf_counter()
    sample = []
    for frame, x in enumerate((-1.4, .4, 2.2)):
        matrix = np.eye(4)
        matrix[0, 3] = x
        hits, checked = collide.interference(shapes, {'fixed': np.eye(4), 'moving': matrix})
        sample.append([frame, x, hits, checked])
    record('sampling.counterexample', stamp, dense=sample, every2=sample[::2])

    native = collide.BRepAlgoAPI_Common

    class Injected:
        def __init__(self):
            self.op = native()

        def __getattr__(self, key):
            return getattr(self.op, key)

        def Build(self):
            if mode == 'build-error':
                raise RuntimeError('injected')

        def IsDone(self):
            return True

        def Shape(self):
            return TopoDS_Shape()

    for mode in ('build-error', 'done-null'):
        stamp = perf_counter()
        cache = {}
        with patch.object(collide, 'BRepAlgoAPI_Common', Injected):
            try:
                hits, checked = collide.interference(shapes, {'fixed': np.eye(4), 'moving': np.eye(4)}, cache=cache)
                result = {'hits': [(part, other, volume if math.isfinite(volume) else 'NaN') for part, other, volume, _ in hits],
                          'checked': checked, 'cached': len(cache)}
            except Exception as exc:
                result = {'exception': type(exc).__name__, 'message': str(exc), 'cached': len(cache)}
        record('injected.' + mode, stamp, result=result)

    import struct
    from build123d import export_stl, import_brep
    source = options.out / 'brep' / 'super_head-0.brep'
    if not source.exists():
        return
    for tolerance in (.15, .02, .01):
        stamp = perf_counter()
        shape = import_brep(source)
        target = options.out / f'sculpt-{tolerance}.stl'
        export_stl(shape, target, tolerance=tolerance, angular_tolerance=.12)
        data = np.frombuffer(target.read_bytes(), dtype=np.dtype([('normal', '<f4', 3), ('vertices', '<f4', (3, 3)),
                                                                   ('attribute', '<u2')]), offset=84)
        vertices = data['vertices'].reshape(-1, 3)
        count = struct.unpack_from('<I', target.read_bytes(), 80)[0]
        assert count == len(data)
        record('mesh.export', stamp, tolerance=tolerance, triangles=count, bytes=target.stat().st_size,
               low=vertices.min(axis=0).tolist(), high=vertices.max(axis=0).tolist())

    options.read, options.ground, options.lanes, options.count = True, True, '', 0
    demo(options)


def mcp_case(options):
    import asyncio
    import subprocess
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def query():
        start = perf_counter()
        root = options.out / 'opt-review-mcp'
        root.mkdir(exist_ok=True)
        env = {**os.environ, 'PYTHONPATH': str(REPO / 'src')}
        params = StdioServerParameters(command=sys.executable, args=['-m', 'mechharness.mcp_server', '--root', str(root)], env=env)
        async with stdio_client(params) as (incoming, outgoing):
            async with ClientSession(incoming, outgoing) as session:
                await session.initialize()
                tools = await session.list_tools()
                projects = await session.call_tool('project', {'action': 'list'})
                record('mcp.initialized', start, tools=len(tools.tools), error=projects.isError)
                data = subprocess.check_output(['powershell.exe', '-NoProfile', '-Command',
                    "Get-CimInstance Win32_Process -Filter \"name='python.exe'\" | Where-Object CommandLine -Like '*opt-review-mcp*' | ForEach-Object { $p=Get-Process -Id $_.ProcessId; [pscustomobject]@{id=$p.Id;ws=$p.WorkingSet64;peak_ws=$p.PeakWorkingSet64;private=$p.PrivateMemorySize64} } | ConvertTo-Json -Compress"], text=True)
                record('mcp.children', start, processes=json.loads(data) if data.strip() else [])

    asyncio.run(query())


def suite(options):
    import pytest

    stamp = perf_counter()
    code = pytest.main(['-q', '--durations=25', '-p', 'no:cacheprovider', '--basetemp', str(options.out / 'suite-tmp')])
    record('pytest.runner', stamp, exit_code=int(code))
    raise SystemExit(code)


def blender():
    import bpy

    separator = sys.argv.index('--')
    sys.path.insert(0, str(DEMO / 'film'))
    import render_film

    table = {'sky_cache': 0, 'sky_for': 0, 'render_once': 0}
    work = Path(sys.argv[separator+2])
    new = sys.argv[separator+3:]
    work.mkdir(parents=True, exist_ok=True)
    render_film.HERE = str(work)
    sys.argv[separator+1:] = new
    with ExitStack() as stack:
        for method in table:
            original = getattr(render_film.Film, method)

            def capture(*args, method=method, original=original, **kwargs):
                start = perf_counter()
                try:
                    return original(*args, **kwargs)
                finally:
                    table[method] += 1
                    record('blender.' + method, start, calls=table[method])

            stack.enter_context(patch.object(render_film.Film, method, capture))
        start = perf_counter()
        render_film.main()
        record('blender.total', start, calls=table, version=bpy.app.version_string)


def main():
    cases = {'demo': demo, 'backend': backend_swept, 'appearance': appearance, 'numpy': numpy_case,
             'workbench': workbench, 'controls': controls, 'mcp': mcp_case, 'suite': suite}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=cases)
    parser.add_argument('out', type=Path)
    parser.add_argument('--read', action='store_true')
    parser.add_argument('--ground', action='store_true')
    parser.add_argument('--frame', type=int, default=1100)
    parser.add_argument('--count', type=int, default=8)
    parser.add_argument('--lanes', default='cache,every2,no-cache')
    options = parser.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    cases[options.case](options)


if __name__ == '__main__':
    if '--' in sys.argv and 'blender' in sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+2]:
        blender()
    else:
        main()
