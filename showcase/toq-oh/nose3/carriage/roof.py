"""Green carriage roof relief. Geometry is laid out in the original photo survey frame."""
from functools import lru_cache

import manifold3d as md
import numpy as np
from scipy.spatial import Delaunay

M = md.Manifold
SCALE = (1.16, 1.0, 1.16)


def union(parts):
    return M.batch_boolean(parts, md.OpType.Add)


def physical(raw):
    shells=raw.decompose()
    if len(shells)==1:
        return raw
    solids=[s for s in shells if s.volume()>0]
    for inner in (s for s in shells if s.volume()<0):
        mesh=inner.to_mesh64()
        cavity=M(md.Mesh64(np.array(mesh.vert_properties[:,:3],dtype=np.float64,order='C'),
                           np.array(mesh.tri_verts[:,::-1],dtype=np.uint64,order='C')))
        bb=np.array(cavity.bounding_box()).reshape(2,3)
        for i in sorted(range(len(solids)),key=lambda i:solids[i].volume()):
            outer=np.array(solids[i].bounding_box()).reshape(2,3)
            if (outer[0]<=bb[0]).all() and (outer[1]>=bb[1]).all() and (cavity-solids[i]).volume()<1e-6:
                solids[i]=solids[i]-cavity
                break
        else:
            raise ValueError('Roof component has an unassigned enclosed cavity')
    return union(solids)


def rectangle(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def crown(x, y):
    return np.interp(np.abs(y), [0, 10, 17.6, 19.5], [34, 33.7, 32.8, 31.5])


def constant(value):
    return lambda x, y: np.full_like(x, value)


def profile(stations):
    xs, zs = np.array(stations).T
    return lambda x, y: np.interp(x, xs, zs)


def plus(first, second):
    return lambda x, y: first(x, y) + second(x, y)


def slab(points, lower, upper, *, radius=0, bevel=0, stations=(), spacing=2.0):
    """Drafted, crowned solid over a convex footprint with sampled edge rolls."""
    section = md.CrossSection([np.asarray(points, dtype=float)])
    if section.is_empty():
        section = md.CrossSection([np.asarray(points[::-1], dtype=float)])
    section=section.hull()
    if radius:
        section = section.offset(-radius).offset(radius, circular_segments=24)
    boundary = np.array(section.to_polygons()[0])
    edge = np.roll(boundary, -1, axis=0) - boundary
    edge_len = np.linalg.norm(edge, axis=1)
    inward = np.array([-edge[:, 1], edge[:, 0]]).T / edge_len[:, None]

    def distances(points):
        return np.min(np.einsum('nkd,kd->nk', points[:, None, :] - boundary, inward), axis=1)

    rings = [boundary]
    if bevel:
        for inset in (bevel * .20, bevel * .68, bevel):
            ring = section.offset(-inset)
            if not ring.is_empty():
                rings.append(np.array(ring.to_polygons()[0]))
    outlines=rings[:]
    low, high = boundary.min(axis=0), boundary.max(axis=0)
    xs = np.unique([*np.arange(low[0] + .3, high[0], spacing), *stations])
    ys = np.unique([*np.arange(low[1] + .3, high[1], spacing), -17.6, -10, 0, 10, 17.6])
    if xs.size and ys.size:
        grid = np.array(np.meshgrid(xs, ys)).reshape(2, -1).T
        rings.append(grid[distances(grid) > .02])
    # Add station witnesses on the long side edges. Without them a long tapered
    # cover would cut directly from its first to its final height at its rim.
    for ring in outlines:
        for a, d in zip(ring,np.roll(ring,-1,axis=0)-ring):
            length=np.linalg.norm(d)
            step=min(spacing,max(.24,.8*bevel)) if bevel else spacing
            ts=list(np.arange(step,length,step)/length)
            if abs(d[0]) > .01:
                ts.extend((s - a[0]) / d[0] for s in stations)
            if abs(d[1]) > .01:
                ts.extend((s - a[1]) / d[1] for s in (-17.6, -10, 0, 10, 17.6))
            ts = np.array([t for t in ts if .0002 < t < .9998])
            if ts.size:
                rings.append(a + ts[:, None] * d)
    xy = np.unique(np.round(np.vstack(rings), 6), axis=0)
    tri = Delaunay(xy)
    x, y = xy.T
    bottom, top = lower(x, y), upper(x, y)
    if bevel:
        t = np.clip(distances(xy) / bevel, 0, 1)
        roll = 1 - (1 - t) ** 1.6
        top = bottom + (top - bottom) * (.23 + .77 * roll)
    n = len(xy)
    vertices = np.vstack((np.column_stack((xy, top)), np.column_stack((xy, bottom))))
    faces = [tri.simplices, tri.simplices[:, ::-1] + n]
    walls = []
    for face, neighbours in zip(tri.simplices, tri.neighbors):
        for k in np.flatnonzero(neighbours == -1):
            a, b = face[(k+1) % 3], face[(k+2) % 3]
            walls.extend(((b, a, a+n), (b, a+n, b+n)))
    faces.append(walls)
    mesh = md.Mesh64(np.ascontiguousarray(vertices), np.ascontiguousarray(np.vstack(faces),dtype=np.uint64))
    solid = M(mesh)
    if solid.status() != md.Error.NoError:
        raise ValueError(f"Roof footprint {points}: {solid.status()}")
    return solid


def relief(outline, height, *, base=crown, radius=.35, bevel=.5, stations=()):
    if not callable(height):
        height = constant(height)
    return slab(outline, plus(base, constant(-.20)), plus(base, height),
                radius=radius, bevel=bevel, stations=stations)


def pocket(outline, surface, depth, radius):
    return slab(outline, plus(surface, constant(-depth)), plus(surface, constant(8)),
                radius=radius, spacing=1.3)


def clear_zone(x0, x1, half_width):
    return slab(rectangle(x0, x1, -half_width, half_width),
                plus(crown, constant(.002)), constant(60), spacing=5)


def side_prism(points, y0, y1, radius=0):
    area = md.CrossSection([np.array(points,dtype=float)])
    if area.is_empty():
        area = md.CrossSection([np.array(points[::-1],dtype=float)])
    if radius:
        area = area.offset(-radius).offset(radius, circular_segments=24)
    return area.extrude(y1-y0).rotate((90,0,0)).translate((0,y1,0))


def line_on_flank(solid, path, side, radius=.26):
    """Find the actual skin along each side elevation, then incise across the draft."""
    centers=[]
    for start,end in zip(path,path[1:]):
        for x,z in np.linspace(start,end,max(2,int(np.linalg.norm(np.subtract(start,end))/.55)+1)):
            hits=solid.ray_cast((x,side*24,z),(x,0,z))
            if hits:
                y=hits[0].position[1]
                centers.append((x,y-side*.045,z))
    tool=M.sphere(radius,12)
    beads=[tool.translate(p) for p in centers]
    return union([M.batch_hull([a,b]) for a,b in zip(beads,beads[1:])])


def d_shoulder(sign, start, end):
    """Sections extend from the inset top panel all the way to the window header."""
    # x, lower parting, upper corner, inboard edge, fraction of full cheek.
    # The sharp C-end is long; at the S-end the high surface returns in one bevel.
    stations=[
        (start,31.50,31.74,16.45,0.07),
        (start+2.0,30.27,33.20,15.70,.49),
        (start+4.9,29.37,35.03,14.61,1.0),
        (start+7.1,29.34,35.39,13.72,1.0),
        (240.0,29.34,35.45,9.38,1.0),
        (247.75,29.34,35.45,9.38,1.0),
        (end-3.95,29.37,35.39,13.62,1.0),
        (end-2.74,29.37,34.81,14.35,.96),
        (end-.55,29.42,31.95,15.98,.78),
        (end,29.47,31.36,16.35,.54),
    ]
    rings=[]
    for x,low,high,inner,fraction in stations:
        z_land=crown(x,inner)-.17
        # A radiused turn at either edge leaves one broad, slightly outward-
        # facing wall between them. Its top blends into the angular roof land.
        y_high=18.05+.60*(1-fraction)
        section=[(inner-.18,min(low-.25,z_land-.22)),(19.37,low-.25),
                 (19.50+.065*fraction,low-.02),(19.52+.18*fraction,low+.21),
                 (19.52+.275*fraction,low+.53*(.4+.6*fraction)),
                 (19.48+.28*fraction,low+.82*(.4+.6*fraction)),
                 (y_high+.18,high-.26),(y_high+.02,high-.06),(y_high-.35,high),
                 (y_high-.69,high-.04),(inner+.28,z_land+.27),(inner-.18,z_land)]
        rings.append([(x,y*sign,z) for y,z in section])
    n=len(rings[0]);faces=[]
    for i in range(len(rings)-1):
        for j in range(n):
            a=i*n+j;b=i*n+(j+1)%n;c=a+n;d=b+n
            faces.extend(((a,b,d),(a,d,c)))
    # Use a constrained triangulation for the little concave cross-sections.
    for i in (0,len(rings)-1):
        section=np.array(rings[i])[:,1:]*[sign,1]
        for tri in md.triangulate([section]):
            t=[i*n+int(v) for v in tri];faces.append(t[::-1] if i==0 else t)
    f=np.asarray(faces,dtype=np.int64)
    v=np.asarray(rings).reshape(-1,3)
    area=np.einsum('ij,ij->i',v[f[:,0]],np.cross(v[f[:,1]],v[f[:,2]])).sum()
    if area<0:f=f[:,::-1].copy()
    return M(md.Mesh64(np.ascontiguousarray(v),np.ascontiguousarray(f,dtype=np.uint64)))


def screw_well(car):
    # Mouth and rear stop are in the +Y mould only. B has a circular mouth.
    # None of these screw pockets communicates with the far side.
    params={'a':(105.5,35.08,6.2,2.58,3.70),
            'b':(127.95,34.75,5.72,2.13,4.26),
            'c':(200.55,34.95,10.90,2.70,3.48),
            'd':(224.75,34.93,10.50,2.74,3.48)}
    x,z,back,half,height=params[car]
    if car=='b':
        bore=M.cylinder(24-back,half,half,40).rotate((-90,0,0)).translate((x,back,z))
    else:
        h=height*.5
        mouth=[(x-half,z+h),(x+half,z+h),(x+half,z-h+.78),(x+half-.47,z-h+.15),
               (x+half-.98,z-h),(x-half+.90,z-h),(x-half+.35,z-h+.2),(x-half,z-h+.82)]
        bore=side_prism(mouth,back,24,.26)
    if car=='b':
        # The low green side wall is at Y=19.5 up to Z=31.5. The opening in
        # 706 breaks below that shoulder and opens right onto the B/end joint.
        bore+=side_prism([(165.86,34.68),(165.96,32.08),(166.13,31.42),(166.56,30.83),
                          (167.13,30.42),(167.94,30.20),(168.86,30.21),(169.77,30.36),
                          (172.58,30.75),(172.58,43),(165.86,43)],7.85,24,.31)
    head=M.cylinder(.38,.98,1.03,32).rotate((-90,0,0)).translate((x,back,z))
    slot=side_prism(rectangle(x-.56,x+.56,z-.12,z+.12),back+.17,back+.60)
    head-=slot
    if car=='b':
        # 706 resolves the dark patch into a round head with green plastic returning underneath.
        pin=M.cylinder(.40,1.44,1.39,48).rotate((-90,0,0)).translate((168.05,7.85,32.02))
        slot=side_prism(rectangle(167.51,168.59,31.91,32.13),8.09,8.50,.04)
        head+=pin-slot
    return bore,head


def car_a():
    cap = profile([(72, .42), (76, .7), (83.8, 2.12), (92, 2.82), (108, 3.15), (111.3, 3.15)])
    cap_top = plus(crown, cap)
    ledge = plus(cap_top, constant(.50))
    form = [
        relief(rectangle(49.3, 75.2, -6.05, 6.05), .41, radius=.52, bevel=.64),
        relief(rectangle(60.8, 72.35, -4.08, 4.08), .80, base=plus(crown, constant(.40)),
               radius=1.22, bevel=1.0),
        relief([(72,-5.9),(81.5,-7.0),(97.5,-10.15),(111.35,-10.45),
                (111.35,10.45),(97.5,10.15),(81.5,7.0),(72,5.9)], cap,
               radius=.45, bevel=1.62, stations=(75, 84, 92, 98, 108)),
        relief(rectangle(96.7, 110.8, -6.55, 6.55), .50, base=cap_top, radius=1.50, bevel=.72),
        side_prism([(100.45,37.20),(102.05,37.20),(104.25,39.23),(109.40,39.23),
                    (108.37,37.20),(109.90,37.20),(111.00,39.99),(103.92,39.99)],
                   -3.65,3.65,.19)
    ]
    cuts = [
        clear_zone(49.25,111.42,10.59),
    ]
    recesses = [
        pocket(rectangle(72.5,79.7,-3.5,3.5),cap_top,.76,.64),
    ]
    return union(cuts), union(form), union(recesses)


def car_b():
    base = plus(crown, constant(.73))
    slope = profile([(119.5,3.63),(127.2,3.63),(131.5,3.17),(135.4,1.52),(138.35,.10)])
    form = [
        relief(rectangle(116.7,169.2,-8.20,8.20), .73, radius=.88, bevel=1.05),
        relief(rectangle(119.5,138.35,-10.58,10.58), slope, base=crown, radius=1.16,
               bevel=1.17, stations=(127.2,131.5,135.4,138.1)),
        relief(rectangle(138.45,145.9,-3.72,3.72), .35, base=base, radius=.85, bevel=.44)
    ]
    recesses = [pocket(rectangle(155.43,158.45,-3.03,-.26),base,.78,.26)]
    # Each short return follows the shoulder, ending at the central plinth.
    for sign in (-1,1):
        path = [(138.2,8.67),(139.2,12.5),(140.0,17.85)]
        for (x0,y0),(x1,y1) in zip(path,path[1:]):
            outline = [(x0-.15,sign*y0),(x1-.15,sign*y1),(x1+.16,sign*y1),(x0+.16,sign*y0)]
            recesses.append(pocket(outline,crown,.22,.02))
    return clear_zone(116.64,169.26,10.61), union(form), union(recesses)


def rib(x, width, y0, y1, base, h=.45):
    return relief(rectangle(x, x+width, y0, y1), h, base=base, radius=.27, bevel=.35)


def car_c():
    foot = plus(crown, constant(.69))
    shape = profile([(185,.15),(191.8,.33),(193.1,1.06),(195.0,1.06),(198.0,3.40),(206.7,3.4)])
    cheek = profile([(184.2,.08),(190.7,.39),(193.6,.49),(197.8,2.85),(204.0,2.85)])
    cap = plus(foot, shape)
    form = [
        relief(rectangle(183,206.7,-17.8,17.8),.69,radius=1.08,bevel=1.13),
        relief(rectangle(185,206.7,-8.4,8.4),shape,base=foot,radius=.95,bevel=1.08,
               stations=(191.8,193.1,195,198)),
        relief([(184.2,9),(187.6,16.8),(202.7,16.8),(204,14.8),(204,9)],cheek,
               base=foot,radius=.53,bevel=.93,stations=(190.7,193.6,197.8))
    ]
    form.extend(rib(x,1.22,-4.0,4.8,cap,.49) for x in (198.15,200.17,202.19))
    return clear_zone(182.93,206.78,17.91), union(form), M()


def car_d():
    foot = plus(crown, constant(.64))
    shape = profile([(214.4,3.40),(225.0,3.4),(229,2.9),(234,1.75),(240.5,.16)])
    cap = plus(foot, shape)
    cheek = profile([(214.7,2.92),(224,2.92),(233,1.34),(240.2,.16)])
    unit = profile([(239.7,.58),(241.2,1.83),(242.5,2.26),(255.3,2.26)])
    unit_top = plus(crown,unit)
    form = [
        relief(rectangle(214.4,240.5,-17.8,17.8),.64,radius=1.1,bevel=1.15),
        relief(rectangle(214.4,240.5,-8.4,8.4),shape,base=foot,radius=1.0,bevel=1.20,
               stations=(225,229,234,239.7)),
        relief([(214.7,8.2),(215.1,16.8),(224,16.8),(240.2,9.3),(240.2,8.2)],cheek,
               base=foot,radius=.42,bevel=1.14,stations=(224,233)),
        relief(rectangle(239.7,255.4,-5.8,5.8), unit,radius=1.6,bevel=1.07,stations=(241.2,242.5)),
    ]
    form.extend(rib(x,1.22,-4.0,4.8,cap,.49) for x in (218,220.03,222.06))
    form.extend(rib(x,1.00,-5.32,5.32,unit_top,.47) for x in (244.2,246.4,248.6))
    # The visible angular facet is the inner lip of a broad, thin shoulder panel.
    for sign in (-1,1):
        pts = [(223.8,16.8),(239.9,9.0),(248.0,9.0),(256.6,16.55),(258,17.85),(223.8,17.85)]
        base = plus(crown,profile([(223.8,.60),(238.7,.60),(240.8,0),(258,0)]))
        form.append(relief([(x,sign*y) for x,y in pts],.42,base=base,radius=.28,
                           bevel=.55,stations=(238.7,240.8,248.0)))
    # Fade back to the unmodified horizontal foundation at the start of the
    # original S surround. Never cut the moving opening or its two guide lands.
    def aft_surface(x,y):
        t = np.clip((x-266.1)/3.88,0,1)
        return (1-t)*(crown(x,y)+.72)+t*35.1
    form.append(slab(rectangle(260.3,270.01,-18,18),plus(crown,constant(-.20)),
                     aft_surface,radius=.35,bevel=.47,stations=(266.1,269.98)))
    clips = union([clear_zone(214.33,258.14,17.94),clear_zone(260.24,269.999,18.06)])
    return clips,union(form),M()


@lru_cache(maxsize=8)
def tooling(car, mirrored_carriage=False):
    cut,form,pockets={'a':car_a,'b':car_b,'c':car_c,'d':car_d}[car]()
    paths={
        'a':[[(84.2,34.53),(86.6,34.53),(87.1,34.9),(87.1,35.64)],
             [(87.1,34.54),(99.5,34.54)],
             [(102.1,34.3),(104.0,35.65),(109.1,35.65),(109.85,34.30),(102.1,34.3)],
             [(104.2,34.41),(104.2,35.56)]],
        'b':[[(121.8,36.34),(128.1,36.34),(135.4,34.76)],[(122.1,35.92),(124.75,35.92)]],
        'c':[[(191.7,34.62),(197.5,36.54),(204.4,36.54),(204.4,34.89)],
             [(199.0,36.50),(199.5,36.01),(202.6,36.01)]],
        'd':[[(215.85,34.80),(216.42,36.53),(224.05,36.53),(234.65,34.82)],
             [(217.35,36.49),(217.85,36.02),(220.8,36.02)]]
    }[car]
    cut_flank=[line_on_flank(form,route,-1) for route in paths]
    if car=='a':
        cut_flank.append(line_on_flank(form,[(83.9,34.45),(86.72,34.45),(87.25,35.72)],1,.21))
    if car=='d':
        for sign,x0,x1 in ((-1,221.80,257.1),(1,224.04,258.6)):
            if mirrored_carriage:sign=-sign
            facet=d_shoulder(sign,x0,x1)
            if facet.status()!=md.Error.NoError:raise ValueError(f'Invalid D eave: {facet.status()}')
            end=line_on_flank(facet,[(x1-4.34,35.03),(x1-3.62,34.55),(x1-.80,31.41)],sign,.24)
            form+=facet-end
        # A recessed long shoulder land runs outside the S tongue sweep. The
        # arch side tapers off earlier; the channel side has a second rear return.
        for sign,outline in (
            (-1,[(272,35.93),(275.25,35.24),(290.5,35.24),(298.3,35.6),(300.4,35.93)]),
            (1,[(271.7,35.93),(274.4,35.31),(294.1,35.31),(300.80,35.53),(303.5,35.93)])):
            x0,x1=outline[0][0],outline[-1][0]
            if mirrored_carriage:sign=-sign
            cut_flank.append(side_prism(outline+[(x1,36.05),(x0,36.05)],
                                        *sorted((sign*17.24,sign*18.78)),radius=.03))
    well,head=screw_well(car)
    return tuple(s.scale(SCALE) for s in (cut,form,union([pockets,well,*cut_flank]),head))


def build(group,pieces,mirrored_carriage=False):
    result = {}
    for car in {'lower':'ab','upper':'cd'}.get(group,''):
        name = f'{car}__body'
        if name not in pieces:
            continue
        cut,add,pockets,head = tooling(car,mirrored_carriage)
        original = physical(pieces[name])
        changed = ((original-cut)+add)-pockets
        if car=='b':
            # On folding, the upper knee passes under the rear corner of this cover.
            # Keep the S4 clearance along the whole width of the passing trunnion.
            knee_return=M.cube((10.5,13.0,2.0)).translate((189.0,-11.0,38.32))
            if mirrored_carriage:knee_return=knee_return.mirror((0,1,0))
            changed-=knee_return-original
        if changed.status()!=md.Error.NoError or changed.is_empty():
            raise ValueError(f'Invalid roof on {name}: {changed.status()}')
        screw_material=f'{car}__black'
        if screw_material in pieces:
            dark=pieces[screw_material]+head
            result[screw_material]=dark
        result[name] = changed
    if group=='lower' and 'b__grey_light' in pieces and 'b__body' in result:
        import collector
        result['b__grey_light']=collector.build(pieces['b__grey_light'],result['b__body'])
    return result
