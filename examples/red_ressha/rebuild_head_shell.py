"""C5: local reference-led helmet/side casting reconstruction.

Run against a reviewed blend: blender -b input.blend -P this.py -- --out DIR.
Replays only ALLOWED_OBJECTS, preserving the current face, optics and joints.
"""
from pathlib import Path
import argparse, hashlib, json, math, sys
import bpy
import bmesh
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from geometry import mesh, profile, box, sweep_rings, boolean_cut
from head_surface_details import surface_sampler, conform_profile
import door_mechanism as dm

ALLOWED_OBJECTS = [
    'helmet shaped red crown','silver crown edge','forehead silver crest',
    'forehead ivory trapezoid open rim',
    *[f'{prefix} {s}' for prefix in ('temple red cheek','temple silver casting',
       'helmet raised corner','helmet front rivet') for s in (-1,1)]]


def signature(obj):
    payload={'type':obj.type,'parent':obj.parent.name if obj.parent else None,
             'matrix':list(v for row in obj.matrix_world for v in row)}
    if obj.type=='MESH':
        payload.update(vertices=[list(v.co) for v in obj.data.vertices],
                       faces=[list(p.vertices) for p in obj.data.polygons],
                       materials=[m.name for m in obj.data.materials])
    return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()


def linear(t, knots):
    if t<=knots[0][0]:return knots[0][1]
    for (a,x),(b,y) in zip(knots,knots[1:]):
        if t<=b:return x+(y-x)*(t-a)/(b-a)
    return knots[-1][1]


def bevel(obj,width,segments=3):
    mod=obj.modifiers.new('mould edge transition','BEVEL');mod.width=width
    mod.segments=segments
    return obj


def make_crown(root,mats):
    # Explicit section shoulders and a flatter centre forehead; the back is
    # rounded independently instead of sweeping one generic ellipse.
    rows=[(19.6,14.15,-10.2,10.7),(20.1,14.2,-10.3,10.7),
          (22.1,14.0,-10.45,10.5),(25.8,13.0,-10.25,10.2),
          (29.8,11.75,-9.75,10.0),(32.6,10.4,-9.05,9.7),
          (34.5,9.3,-8.45,9.4),(35.0,8.9,-8.1,9.1)]
    rings=[]
    for z,rx,front,back in rows:
        right=[(0,front),(.38*rx,front+.12),(.68*rx,front+.72),
               (.88*rx,front+2.0),(rx,front+4.65),(rx,2.0),
               (.91*rx,6.0),(.65*rx,back-.7),(0,back)]
        xy=right+[(-x,y) for x,y in reversed(right[1:-1])]
        rings.append([(x,y,z) for x,y in xy])
    crown=sweep_rings('helmet shaped red crown',rings,mats['scarlet'],root)
    sub=crown.modifiers.new('forehead section control cage','SUBSURF')
    sub.levels=2;sub.render_levels=2
    cutter=box('temporary carrier slot',(0,(-16+dm.SLOT_BACK)/2,(dm.SLOT_BOTTOM+dm.SLOT_TOP)/2),
               (34,dm.SLOT_BACK+16,dm.SLOT_TOP-dm.SLOT_BOTTOM),None,root,0)
    boolean_cut(crown,cutter)
    crown['construction']='explicit forehead/shoulder/back sections; original carrier slot retained'
    return crown


def panel_front(x,z):
    # Casing rises a little in front at the temple; lateral surface wraps back.
    center=linear(z,[(1.4,-9.6),(4,-10.05),(8,-10.1),(10.7,-10.25),(15,-10.1),(18,-9.7)])
    return center+linear(abs(x),[(8.3,.60),(9.0,.20),(10.4,0),(12.1,.05),(13.5,.55),(14.7,1.65)])


def make_side(root,sign,mats):
    rows=[(1.4,8.4,14.35),(1.75,8.35,14.65),(2.4,8.35,14.7),
          (7.8,8.35,14.7),(10.4,8.4,14.6),(10.7,8.4,14.6),
          (15.7,8.7,14.45),(17.4,8.85,14.05),(17.9,9.1,13.65)]
    rings=[]
    for z,lo,hi in rows:
        xs=[lo,lo+.20,lo+.75,(lo+hi)/2,hi-.8,hi-.2,hi]
        front=[(sign*x,panel_front(x,z),z) for x in xs]
        rings.append(front+[(sign*hi,-1.5,z),(sign*lo,-1.9,z)])
    casing=sweep_rings(f'temple red cheek {sign}',rings,mats['scarlet'],root)
    bevel(casing,.18,3)
    # Silver is a shallow incised skin on this casing, ending inside the red
    # surround. The upper neck is tucked beneath the upper red shell.
    silver_rows=[(1.95,8.75,14.2,.10),(2.15,8.7,14.3,.22),
       (2.75,8.72,14.32,.25),(3.12,8.8,14.25,.20),(3.32,8.94,14.10,.07),
       (6.75,8.94,14.10,.07),(6.98,8.73,14.32,.22),(7.60,8.70,14.32,.24),
       (7.92,8.85,14.20,.15),(8.15,9.25,13.90,.08),
       (10.35,9.25,13.90,.08),(10.55,9.35,13.80,.02)]
    strips=[]
    for z,lo,hi,relief in silver_rows:
        # Three broad cast columns are one continuous surface. Explicit
        # transverse handles define arch crowns and valley floors; the
        # collars instead use a single broad convex wrapping section.
        cross=[(0,0),(.04,.10),(.085,.28),(.165,.44),(.25,.28),(.295,.10),
               (1/3,0),(.375,.10),(.415,.28),(.50,.44),(.585,.28),(.625,.10),
               (2/3,0),(.705,.10),(.75,.28),(.835,.44),(.915,.28),(.96,.10),(1,0)]
        body=3.32<=z<=6.75
        neck=8.15<=z<=10.55
        samples=[]
        for u,arc in cross:
            x=lo+(hi-lo)*u
            if body:extra=arc
            elif neck:extra=arc*.70
            else:extra=linear(u,[(0,0),(.15,.18),(.5,.28),(.85,.18),(1,0)])
            samples.append((x,extra))
        # A 0.20 mm substrate allowance keeps the cut floor silver, ahead of
        # the backing red shell, rather than exposing red through the pocket.
        strips.append([(sign*x,panel_front(x,z)-relief-.20-extra,z) for x,extra in samples])
    n=len(strips[0]);verts=[p for strip in strips for p in strip]
    fc=len(verts);verts += [(x,y+.60,z) for x,y,z in verts]
    faces=[]
    for j in range(len(strips)-1):
        for i in range(n-1):
            q=(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i)
            faces.extend([q,tuple(k+fc for k in reversed(q))])
    edge=list(range(n))+[j*n+n-1 for j in range(1,len(strips))]+list(range(fc-2,fc-n-1,-1))+[j*n for j in range(len(strips)-2,0,-1)]
    for i,a in enumerate(edge):
        b=edge[(i+1)%len(edge)];faces.append((a,b,b+fc,a+fc))
    silver=mesh(f'temple silver casting {sign}',verts,faces,mats['silver'],root,smooth=True)
    bevel(silver,.07,3)
    for x in (10.66,12.38):
        actual=surface_sampler(silver)(sign*x,5.05)
        cutter=box('temporary casting channel',(sign*x,actual-.02,5.05),(.25,.32,3.05),None,root,.07)
        boolean_cut(silver,cutter)
    for x in (10.80,12.35):
        actual=surface_sampler(silver)(sign*x,9.20)
        cutter=box('temporary casting neck channel',(sign*x,actual-.02,9.20),(.22,.28,1.55),None,root,.065)
        boolean_cut(silver,cutter)
    # Boolean n-gons must not average their normals through a recessed edge.
    # Native split sharp edges and weighted normals retain the cast front plane.
    bm=bmesh.new();bm.from_mesh(silver.data)
    for e in bm.edges:
        if len(e.link_faces)==2:e.smooth=e.calc_face_angle()<math.radians(35)
    bm.to_mesh(silver.data);bm.free()
    norm=silver.modifiers.new('cast surface weighted normals','WEIGHTED_NORMAL')
    norm.keep_sharp=True;norm.weight=50
    casing['construction']='continuous wrapping casing; silver skin is backed by red casting'
    silver['construction']='three broad connected arch columns with explicit valley handles, compact convex collars and shallow longitudinal incisions; supported by red backing'
    return casing,silver


def rounded_contour(points, radius):
    """Matched sparse corner/edge samples, retaining explicit edit handles."""
    result=[]
    for i,p in enumerate(points):
        previous=Vector(points[i-1]);p=Vector(p);following=Vector(points[(i+1)%len(points)])
        a=p+(previous-p).normalized()*radius
        b=p+(following-p).normalized()*radius
        c=following+(p-following).normalized()*radius
        for j in range(6):
            t=j/6;v=(1-t)**2*a+2*t*(1-t)*p+t*t*b
            result.append(tuple(v))
        for j in range(10):
            t=j/10;result.append(tuple(b.lerp(c,t)))
    return result


def conform_badge(root,sy,mats):
    # The new low-angle photographs expose the underside of the lower badge
    # bar: it follows the convex helmet, rather than bridging a plane between
    # four corner samples. Both inner and outer boundaries have rounded turns.
    outer=rounded_contour([(-6.35,24.4),(6.35,24.4),(3.45,30.7),(-3.45,30.7)],.90)
    inner=rounded_contour([(-3.65,25.85),(3.65,25.85),(1.80,29.1),(-1.80,29.1)],.55)
    n=len(outer);verts=[]
    # Five native longitudinal control rings make the moulded face convex
    # across its width. A flat white strip with a small edge bevel did not
    # reproduce the soft raised section visible in photo13 and the low view.
    for t,offset in ((0,-.25),(.18,-.62),(.5,-.80),(.82,-.62),(1,-.25)):
        for a,b in zip(outer,inner):
            x=a[0]*(1-t)+b[0]*t;z=a[1]*(1-t)+b[1]*t
            verts.append((x,sy(x,z)+offset,z))
    for curve in (outer,inner):
        verts.extend((x,sy(x,z)+.18,z) for x,z in curve)
    faces=[]
    for i in range(n):
        j=(i+1)%n
        for ring in range(4):
            a=ring*n;b=(ring+1)*n;faces.append((a+i,a+j,b+j,b+i))
        faces.extend([(5*n+i,6*n+i,6*n+j,5*n+j),
                      (i,5*n+i,5*n+j,j),(4*n+i,4*n+j,6*n+j,6*n+i)])
    badge=mesh('forehead ivory trapezoid open rim',verts,faces,mats['white'],root,smooth=True)
    bevel(badge,.10,3)
    badge['construction']='64-point rounded open rim with 5 transverse convex-section control rings; every vertex samples the actual crown; back embedded 0.18 mm'
    return badge


def make_ornaments(root,crown,mats):
    sy=surface_sampler(crown)
    # Rounded octagonal cross-section gives a moulded beam with a broad front,
    # not a flat rail or a circular tube. Terminal wings bend down and back.
    sections=[(0,34.65,-9.1,1.10),(2.2,34.65,-9.0,1.12),
       (5.0,34.70,-8.8,1.15),(8.45,34.85,-8.20,1.20),
       (9.55,34.72,-7.6,1.34),(10.75,33.35,-7.15,1.53),
       (11.9,31.65,-6.3,1.42),(12.35,31.45,-5.6,1.15)]
    sections=[(-x,z,y,h) for x,z,y,h in reversed(sections[1:])]+sections
    rings=[]
    for x,z,y,h in sections:
        # A broad, faceted convex front and a rounded back give actual beam
        # depth in the low view. The old long flat front read as a thin strip.
        cross=[(.05,-1),(-.24,-.72),(-.48,-.32),(-.48,.32),(-.24,.72),(.05,1),
               (1.15,1),(1.60,.72),(1.72,.32),(1.72,-.32),(1.60,-.72),(1.15,-1)]
        rings.append([(x,y+dy,z+dz*h) for dy,dz in cross])
    rail=sweep_rings('silver crown edge',rings,mats['silver'],root,smooth=True)
    bevel(rail,.32,3)
    for sign in (-1,1):
        for x in (2.6,3.9,5.2,6.5,7.8):
            yy=linear(x,[(0,-9.1),(5,-8.8),(8.45,-8.2)])
            cutter=box('temporary crown rib channel',(sign*x,yy-.39,34.55),(.25,.40,2.45),None,root,.085)
            boolean_cut(rail,cutter)
        # Shallow wing recess follows the diagonal face; it is a real pocket.
        pts=[(sign*9.75,34.8),(sign*10.3,34.7),(sign*11.95,32.0),(sign*11.55,31.7)]
        cutter=profile('temporary wing incision',pts,0,1,None,root,bevel=.06)
        for v in cutter.data.vertices:
            v.co.y=linear(abs(v.co.x),[(9.5,-7.6),(10.75,-7.15),(12.65,-5.6)])+(-.20 if v.co.y<.5 else .20)
        boolean_cut(rail,cutter)
    rail['construction']='variable rounded-faceted section; bent terminal wings; actual shallow rib channels'

    # Badge and crest follow the measured crown instead of standing off it.
    badge=conform_badge(root,sy,mats)
    # Centre crest sits just above the badge and nests at the bar centre.
    crest_pts=[(-1.35,29.95),(1.35,29.95),(1.55,30.3),(1.55,36.35),
               (1.25,36.65),(-1.25,36.65),(-1.55,36.35),(-1.55,30.3)]
    # Surface extends to z35; extrapolate the top small cap into the top beam.
    def crest_sy(x,z):return sy(x,min(z,34.45))-.12
    crest=conform_profile('forehead silver crest',crest_pts,1.0,.22,mats['silver'],root,crest_sy,.19)
    inset=[(-1.02,30.5),(1.02,30.5),(1.02,36.1),(-1.02,36.1)]
    cut=conform_profile('temporary crest inset',inset,1.2,-.80,None,root,crest_sy,.07)
    boolean_cut(crest,cut)
    crest['construction']='rounded rectangular crest with recessed face and embedded backing'
    for sign in (-1,1):
        pts=[(sign*8.1,30.1),(sign*9.35,31.6),(sign*10.6,30.35),(sign*9.25,28.9)]
        corner=conform_profile(f'helmet raised corner {sign}',pts,.40,.18,mats['scarlet'],root,sy,.16)
        cx,cz=sign*9.3,30.2
        small=[(cx+(x-cx)*.45,cz+(z-cz)*.45) for x,z in pts]
        cut=conform_profile('temporary corner recess',small,.8,-.13,None,root,sy,.05)
        boolean_cut(corner,cut)
        # Domed button's entire base is below the sampled crown.
        cx=sign*10.45;cz=24.2;radius=.52;n=24
        verts=[(cx,sy(cx,cz)-radius+.10,cz)];faces=[]
        for j in range(1,9):
            t=j/8*math.pi/2;r=radius*math.sin(t)
            for i in range(n):
                a=2*math.pi*i/n;x=cx+r*math.cos(a);z=cz+r*math.sin(a)
                verts.append((x,sy(x,z)-radius*math.cos(t)+.10,z))
        for i in range(n):faces.append((0,1+i,1+(i+1)%n))
        for j in range(7):
            for i in range(n):faces.append((1+j*n+i,1+j*n+(i+1)%n,1+(j+1)*n+(i+1)%n,1+(j+1)*n+i))
        faces.append(tuple(reversed(range(1+7*n,1+8*n))))
        rivet=mesh(f'helmet front rivet {sign}',verts,faces,mats['scarlet'],root,smooth=True)
        rivet['support']='all base vertices embedded 0.10 mm below sampled crown'


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
    source=Path(bpy.data.filepath);root=bpy.data.objects['HEAD_sculpture']
    before={o.name:signature(o) for o in bpy.data.objects if o.name not in ALLOWED_OBJECTS}
    mats={'scarlet':bpy.data.objects['helmet shaped red crown'].data.materials[0],
          'silver':bpy.data.objects['silver crown edge'].data.materials[0],
          'white':bpy.data.objects['forehead ivory trapezoid open rim'].data.materials[0]}
    for name in ALLOWED_OBJECTS:
        old=bpy.data.objects.get(name)
        if old is None:raise ValueError(f'missing expected shell object: {name}')
        bpy.data.objects.remove(old,do_unlink=True)
    crown=make_crown(root,mats)
    for sign in (-1,1):make_side(root,sign,mats)
    make_ornaments(root,crown,mats)
    bpy.context.view_layer.update()
    after={o.name:signature(o) for o in bpy.data.objects if o.name not in ALLOWED_OBJECTS}
    if before!=after:raise RuntimeError('C5 changed protected object(s)')
    evidence={'stage':'C5','source':str(source),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
      'allowed_objects':ALLOWED_OBJECTS,'protected_objects':len(before),'protection_pass':True,
      'reference_observation':'Photo11/13: silver side relief is supported by the wrapping red casting, with compact collars; crown is a rounded faceted cast beam with bent wings, shallow channels and an inset badge.',
      'actual_tools':['explicit native control sections','native SUBSURF on crown','native BOOLEAN exact incisions','native BEVEL mould edges','BVH crown support sampling'],
      'acceptance':'pending original/before/after and clay/oblique review; geometry creation alone is not acceptance'}
    (a.out/'construction.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'candidate.blend'))
if __name__=='__main__':main()
