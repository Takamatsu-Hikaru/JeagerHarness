"""Layered section and projected relief. Cuts are made through every affected carrier."""
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import math

from build123d import Compound, Ellipse, Face, Plane, Pos
import trimesh
from cad import pebble as grain
from cad.relief import bounds_touch, outline, profile, slab, wall
from cad.util import box, cyl_y, prism_xz, prism_yz, rbox, sphere
from cad_bg.params import CARS, LEVELS as L, HALF_WIDTH as W, applied, features, PREVIEW_MATERIALS, PREVIEW_MIRROR
from cad_bg.params import SIDE_SCALE


def pack(prefix, groups):
    out={}
    for mat,shapes in groups.items():
        solids=[s for shape in shapes for s in shape.solids()]
        if solids:out[prefix+'__'+mat]=Compound(children=solids)
    return out


def project(f,plane,lo,hi):
    if 'path' in f:
        # A continuous horseshoe with a constant-width rim and round open ends.
        path=f['path']
        left=[]; right=[]
        for i,(u,v) in enumerate(path):
            a,b=path[max(0,i-1)],path[min(i+1,len(path)-1)]
            dx,dy=b[0]-a[0],b[1]-a[1]
            k=f['w']/(2*math.hypot(dx,dy))
            left.append((u-dy*k,v+dx*k)); right.append((u+dy*k,v-dx*k))
        face=outline({'poly':left+right[::-1]})
    elif plane in ('top','bottom') and 'circle' in f:
        x,y,r=f['circle']
        face=(Pos(x,y)*Ellipse(r/SIDE_SCALE,r)).face()
        if f['kind']=='rib':
            inner=r-f['w']
            hole=(Pos(x,y)*Ellipse(inner/SIDE_SCALE,inner)).face()
            face=Face(face.outer_wire(),[hole.outer_wire()])
    else:
        face=profile(f,f['kind']=='rib')
    if plane in ('left','right'):
        sign=1 if plane=='right' else -1
        return wall(face,sign*lo,sign*hi)
    return slab(face,Plane.XY,lo,hi) if plane=='top' else slab(face,Plane.XY,-hi,-lo)


def roller(f):
    a,b,c,d=f['rect']
    x=(a+b)/2
    r=(b-a)/2
    z=-f['base']
    tyre=cyl_y(r,c,d,x,z)-cyl_y(.86,c-.1,d+.1,x,z)
    axle=cyl_y(.76,c-2.5,d+2.5,x,z)
    well=box(a-.24,b+.24,c-.24,d+.24,z-r-.24,z+r+.24)
    return tyre,axle,well


def cut_carriers(groups,tool,feature=None):
    bb=tool.bounding_box()
    for shapes in groups.values():
        for i,s in enumerate(shapes):
            if s is not None and bounds_touch(s.bounding_box(),bb):
                cut=s.cut(tool)
                cut.label=s.label
                if feature is not None and s.volume-cut.volume>1e-8:
                    applied(feature,'material removed by cutter',s)
                shapes[i]=cut if cut.solids() else None


def remove_empty(groups):
    for m in groups:groups[m]=[s for s in groups[m] if s is not None]


@lru_cache(None)
def front_lines():
    path=Path(__file__).resolve().parents[1]/'notes/blue_green/lines/foot_v3.json'
    return json.loads(path.read_text(encoding='utf-8'))


def finish_front(groups):
    data=front_lines()
    seam=[tuple(p) for p in data['flank']['seam']]
    roof_x=data['plan']['car_roof_front'][0][0]
    # Crop the old projected features to the new front face. The two wing
    # returns receive their own casting, continuous up to the seam below.
    xmin=seam[0][0]-1
    cut_carriers(groups,box(xmin,roof_x,-25,25,-5,55))
    remove_empty(groups)
    wing_top=seam[0][1]
    for sign in (-1,1):
        low,high=sorted((sign*18.2,sign*19.5))
        for mat,z0,z1 in [('black',3.4,L['stripe_bottom']),('white',L['stripe_bottom'],L['stripe_top']),
                          ('grey',L['stripe_top'],L['body_edge']),('body',L['body_edge'],wing_top)]:
            groups[mat].append(box(seam[0][0],roof_x,low,high,z0,z1))
        # The seam runs past the roof front at sill height.
        trim=prism_xz([(xmin,-5),(seam[-1][0],-5),*reversed(seam),(xmin,wing_top)],
                      *sorted((sign*data['shell_cuts']['slot']['half_width'],sign*25)))
        cut_carriers(groups,trim)
        remove_empty(groups)
    x,z,r=data['flank']['car_hole']
    cut_carriers(groups,cyl_y(r,18.2,25,x,z),'a_right_core_mount')
    remove_empty(groups)
    # The underframe starts aft of the roller. Seat the neck and base in A.
    block = data['fixed_block']
    slot=data['shell_cuts']['slot']['half_width']
    cut_carriers(groups,box(xmin,data['under']['car_a_underframe_from_x'],-slot,slot,-5,L['stripe_bottom']))
    remove_empty(groups)
    for name in ('neck','neck_base'):
        tier=block[name]
        cut_carriers(groups,box(*tier['x'],-tier['half_width'],tier['half_width'],*tier['z']))
        remove_empty(groups)


def foundation(car):
    a,b=CARS[car]
    a=front_lines()['plan']['car_roof_front'][0][0] if car=='a' else a+.12
    b-=.12
    g=defaultdict(list)
    if car in ('link','band'):
        width=18.45 if car=='link' else 18.8
        g['body'].append(rbox(a,b,-width,width,3.4,33.8,.65))
        return g
    if car=='b':
        g['body'].append(rbox(a,117,-18.8,18.8,3.4,33.95,.55))
        a=117
    # The wide black casting is confined to the side sills on the green floors.
    g['black' if car=='a' else 'body'].append(box(a,b,-17,17,3.4,14.8))
    for y in [-20.5,17]:
        g['black'].append(rbox(a,b,y,y+3.5,3.4,14.8,.45))
    for mat,lo,hi,w in [('white',L['stripe_bottom'],L['stripe_top'],W['white_stripe']),
                        ('grey',L['stripe_top'],L['body_edge'],W['grey_band'])]:
        g[mat].append(box(a,b,-w,w,lo,hi))
    section=[(-19.5,27.1),(19.5,27.1),(19.5,31.5),(17.6,32.8),
             (10,33.7),(0,34),(-10,33.7),(-17.6,32.8),(-19.5,31.5)]
    g['body'].append(prism_yz(section,a,b))
    for layer in features(car):
        if layer.get('role')=='layer':
            applied(layer,'cast section',g[layer['mat']][-1])
    return g


def build_car(car,pebble=True):
    g=foundation(car)
    layers=[]; details=[]; screws=[]; subtract=[]; grain_faces={}
    for f in features(car):
        role=f.get('role')
        if f['id']=='a_right_core_mount':
            continue  # Drilled from the calibrated car_hole after the wings are fitted.
        if role in ('layer','pivot','latch','clip_leaf','guide_ridge') or f['id'].startswith('d_right_guide_screw'):continue
        p=f['plane']
        if role=='roller':
            tyre,axle,well=roller(f)
            cut_carriers(g,well)
            remove_empty(g)
            details.extend([('black',tyre),('pin',axle)])
            applied(f,'pierced roller',tyre)
            continue
        if role=='hinge':
            a,b,c,d=f['rect']
            x=(a+b)/2
            layers.append(('pin',cyl_y(.9,c-.25,d+.25,x,3.5)))
            for lo,hi in [(c,c+5),(c+5.2,d-5.2),(d-5,d)]:
                layers.append(('black',cyl_y(1.8,lo,hi,x,3.5)-cyl_y(.94,lo-.1,hi+.1,x,3.5)))
            applied(f,'barrel and pin',layers[-1][1])
            continue
        base,h=f['base'],f['h']
        for plane in ('left','right') if p=='sides' else [p]:
            if h<0:
                tool=project(f,plane,base+h,base+3)
                subtract.append((f,plane,tool))
                continue
            if role=='dome':
                x,z,r=f['circle']
                R=(r*r+h*h)/(2*h)
                s=sphere(R,x,-base+R-h,z)&project(f,plane,base-.04,base+h+.1)
            else:
                lo=base-.025
                if plane=='top' and base<34:lo=min(lo,32.75)
                if f['id'].endswith(('_top_housing','_top_housing_cheek','_top_collector_base')):
                    lo=33.25
                if f.get('xz'):
                    # Outline seen from the side, extruded between the record's Y limits.
                    s=prism_xz([tuple(q) for q in f['xz']],f['rect'][2],f['rect'][3])
                elif f.get('side'):
                    # Roof block read in two views: plan outline cut by the top edge seen from the side.
                    pts=[tuple(q) for q in f['side']]
                    s=project(f,plane,lo,base+h+.05) & prism_xz([(pts[0][0],lo-.5),*pts,(pts[-1][0],lo-.5)],-30,30)
                    for a,b,c,d in f.get('through',[]):
                        s=s.cut(box(a,b,-30,30,c,d))
                else:
                    s=project(f,plane,lo,base+h)
            if f.get('ramp'):
                if 'rect' in f:
                    a,b=f['rect'][:2]
                else:
                    xs=[u for u,_ in f['poly']]
                    a,b=min(xs),max(xs)
                length=f['ramp']
                pts=([(a,base+.15),(a+length,base+h),(a,base+h+.05)] if length>0 else
                     [(b+length,base+h),(b,base+.15),(b,base+h+.05)])
                s=s.cut(prism_xz(pts,-24,24))
            if f['kind']=='pad' and pebble:
                s.label=f['id']+'/'+plane
                grain_faces[s.label]=(f,1 if plane=='right' else -1,base+h)
            # Cut plate and roof apertures through the added landing and the original wall.
            group=layers if (plane=='top' or f['id'].endswith(('guide','plinth','plate','bridge'))) else details
            if f['id'].endswith('screw'):group=screws
            group.append((f['mat'],s))
            applied(f,'projected '+plane,s)
            if '_clip' in f['id'] and plane=='left':
                # The exposed ends project into the mouth. Anchor the opposite
                # end against the pocket floor, behind the visible strip.
                if 'rect' in f:
                    a,b,c,d=f['rect']
                    heel={'kind':'raised','rect':[a,a+.7,c,d]}
                    details.append(('black',project(heel,plane,13.68,base)))
    for mat,s in layers:g[mat].append(s)
    slots=[]
    for f,plane,tool in subtract:
        if f['id'].endswith('screw_slot'):
            slots.append((f,tool))
            continue
        cut_carriers(g,tool,f)
        remove_empty(g)
        # Visible mould floor. Wells with a contrasting floor receive a thin inset.
        if f['mat'] in ('black','grey','body') and f['kind'] in ('opening','hole','recess'):
            floor=f['base']+f['h']
            g[f['mat']].append(project(f,plane,floor-.02,floor+.025))
            applied(f,'inset floor '+plane,g[f['mat']][-1])
    for mat,s in screws:
        for feature,tool in slots:
            if bounds_touch(s.bounding_box(),tool.bounding_box()):
                cut=s.cut(tool)
                if s.volume-cut.volume>1e-8:applied(feature,'screw slot',cut)
                s=cut
        g[mat].append(s)
    for m,s in details:g[m].append(s)
    if car=='d':
        from cad_bg.rail import receiver_cuts
        for cutter in receiver_cuts():
            cut_carriers(g,cutter)
            remove_empty(g)
    if car=='a':
        finish_front(g)
    if car=='d':
        from cad_bg.joints import shell_clearance
        cut_carriers(g,shell_clearance())
        remove_empty(g)
    if car=='d':
        # The cap's arm swings inside the car: axle at the plate screw, tongue in the roof slot.
        from cad_bg.joints import cap_cavity
        cut_carriers(g,cap_cavity())
        remove_empty(g)
    if car=='d':
        from cad_bg.seat import machine_seat
        machine_seat(g)
    if car in ('b','link'):
        from cad_bg.joints import knee_trim
        for cutter in knee_trim(car):
            cut_carriers(g,cutter);remove_empty(g)
    # Make the grain on each surviving pad face after all receiver and joint cuts.
    skins=[grain.skin(*grain_faces[s.label],s) for shapes in g.values() for s in shapes
           if s.label in grain_faces]
    out=pack(car,g)
    if skins:out[car+'_texture__grey_pebble']=trimesh.util.concatenate(skins)
    return out

