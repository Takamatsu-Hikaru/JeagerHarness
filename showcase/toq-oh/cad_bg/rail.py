"""Green/Red slide coupling as the toy shows it: the stepped pocket is the mechanism.

Car D frame, Red fully seated.  Red carries two flanged bars.  They pass sideways through the WIDE part of the
pocket (13 mm opening), slide along +X into the NARROW part (8.7 mm opening) where the two bars of the
body-colour frame overhang their heads, and stop on the end wall. The heads depress a sprung catch in -Y
as they pass its ramp. Its square back face then holds the rail against withdrawal.
"""
from math import hypot, pi, radians, sqrt, tan

from build123d import Axis, Compound, Edge, Plane, Solid, Wire

from cad.util import box, cyl_y, prism_xy, rbox
from cad_bg.params import BY_ID, INTERFACES, JOINTS, applied

R=INTERFACES['red_rail']
WIDE,NARROW=R['wide'],R['narrow']
LIP_Y=R['lip_inner_y']            # inner face of the frame bars; the wall and its bezel lie outside it
SPRING=R['spring']
CATCH=BY_ID['d_right_latch']


def spring_seat():
    """Centre of the stationary end. The moving end bears on the underside of the black block."""
    a,b,c,d=CATCH['rect']
    bearing=R['head_y']+R['catch_rise']-CATCH['h']
    return ((a+b)/2,bearing-SPRING['installed_length'],(c+d)/2)


def insertion_travel(offset):
    """Compression imposed by the rail head's back face at its current docking offset."""
    x,y,_=offset
    trailing=R['seated_x']+x
    leading=trailing+R['length']
    a,b,_,_=CATCH['rect']
    if leading<=a or trailing>=b:
        return 0.
    rise=R['catch_rise']-max(0.,b-leading)*tan(radians(R['ramp_deg']))
    return max(0.,rise-y)


def heads():
    """(z0, z1) of the two bar heads and of their stems."""
    w,g,c,stem=R['head_width'],R['gap'],R['centre_z'],R['stem_width']
    head=[(c-g/2-w,c-g/2),(c+g/2,c+g/2+w)]
    stems=[(c-g/2-stem,c-g/2),(c+g/2,c+g/2+stem)]
    return head,stems


def lip_boxes():
    """The two frame bars over the narrow part, from the heads' chamber out through wall and bezel."""
    a,b,z0,z1=NARROW
    return [box(a,b,LIP_Y,20.9,WIDE[2],z0),box(a,b,LIP_Y,20.9,z1,WIDE[3])]


def receiver_cuts():
    """Head chamber, catch pocket, transverse spring bore and screw seats."""
    a,b,_,_=NARROW
    # Undercut: the heads keep the full height of the wide part while only the stems pass the opening.
    yield box(WIDE[1]-.1,b,R['floor_y'],LIP_Y,WIDE[2],WIDE[3])
    # The lips are rebuilt as their own pieces so that a check can take them away.
    for lip in lip_boxes():
        yield lip
    sx,sy,sz=spring_seat()
    bottom=sy+SPRING['installed_length']-SPRING['stroke']
    a,b,c,d=CATCH['rect']
    yield rbox(a,b,bottom,LIP_Y,c,d,CATCH['r'],Axis.Y)
    yield cyl_y(1.25,sy,bottom,sx,sz)
    x,z,radius=BY_ID['d_right_guide_screw_recess']['circle']
    yield cyl_y(.85,15.18,18.1,x,z)
    yield cyl_y(2.5,17.74,19,x,z)
    yield cyl_y(radius,18.99,22,x,z)


def build_rail():
    """Red wall coupon: two round-ended heads on stems that hug the gap between them."""
    x=R['seated_x']
    end=x+R['length']
    head,stems=heads()
    y=R['head_y']
    panel=rbox(x-3,end+3,R['panel_y'],R['panel_y']+2.8,head[0][0]-5,head[1][1]+5,1.2,Axis.Y)
    bars=[]
    for (h0,h1),(s0,s1) in zip(head,stems):
        lip=rbox(x,end,y,y+R['head_thickness'],h0,h1,(h1-h0)/2-.05,Axis.Y)
        stem=box(x+1,end-1,y+R['head_thickness'],R['panel_y'],s0,s1)
        bars.append(lip.fuse(stem))
    return {'red_side_panel__red_panel':panel,'red_twin_rail__grey_joint':Compound(children=bars)}


def build_receiver():
    lips=lip_boxes()
    crests=[]
    for name in ('d_right_guide_ridge18.5','d_right_guide_ridge24.6'):
        ridge=BY_ID[name]
        a,b,c,d=ridge['rect']
        crests.append(rbox(a,b,ridge['base']-.035,ridge['base']+ridge['h'],c,d,ridge['r'],Axis.Y))
        applied(ridge,'raised ridge of the cover plate',crests[-1])
    notch=BY_ID['d_right_guide_notch']['rect']
    a,b,c,d=notch
    key=box(a+.16,b-.16,17.75,19.75,c+.16,d-.16)
    x,z,head_r=BY_ID['d_right_guide_screw']['circle']
    head_y=BY_ID['d_right_guide_screw']['base']
    boss=cyl_y(2.47,17.76,19.09,x,z).cut(cyl_y(.85,17.74,19.1,x,z),cyl_y(1.64,head_y,19.1,x,z))
    slot=BY_ID['d_right_guide_screw_slot']
    a,b,c,d=slot['rect']
    screw=cyl_y(.82,15.2,head_y+.01,x,z).fuse(cyl_y(head_r,head_y,head_y+.5,x,z))
    screw=screw.cut(box(a,b,slot['base']+slot['h'],head_y+.52,c,d))
    applied(slot,'driver slot in the axle screw',screw)
    applied('d_right_guide_screw','seated screw and shank',screw)
    applied('d_right_guide_screw_recess','counterbored screw boss',boss)
    sx,sy,sz=spring_seat()
    pilot=cyl_y(.49,sy,sy+14,sx,sz)
    return {'rail_lips__body':Compound(children=lips),'rail_plate_ridges__grey':Compound(children=crests),
            'rail_plate_key__body':key,'rail_plate_boss__grey':boss,'rail_screw__pin':screw,
            'latch_spring_pilot__pin':pilot}


def build_latch(short_by=0):
    """Rounded push block with a ramp facing the arriving heads and a square retaining wall at b."""
    a,b,c,d=CATCH['rect']
    top=R['head_y']+R['catch_rise']
    bottom=top-CATCH['h']
    floor=CATCH['base']
    ramp_start=b-(top-floor)/tan(radians(R['ramp_deg']))
    section=[(a,bottom),(b,bottom),(b,top),(ramp_start,floor),(a,floor)]
    casting=rbox(a,b,bottom,top-short_by,c,d,CATCH['r'],Axis.Y) & prism_xy(section,c,d)
    applied(CATCH,'transverse sprung push catch',casting)
    return {'latch_slider__black':casting}


def spring_radius(spec,travel):
    """Conserve the helical wire centreline length as the turns draw together."""
    if not 0 <= travel <= spec['stroke']:
        raise ValueError('spring compression outside latch stops')
    radius=(spec['od']-spec['wire'])/2
    length=spec['installed_length']
    return sqrt(radius**2+(length**2-(length-travel)**2)/(2*pi*spec['turns'])**2)


def build_spring(travel=0):
    """Constant wire gauge, open-coil compression spring with ground end faces."""
    spec=INTERFACES['red_rail']['spring']
    x,y,z=spring_seat()
    length=spec['installed_length']-travel
    wire_r=spec['wire']/2
    helix=Edge.make_helix(length/spec['turns'],length,spring_radius(spec,travel),
                          center=(x,y,z),normal=(0,1,0))
    section=Wire.make_circle(wire_r,Plane(origin=helix.position_at(0),z_dir=helix.tangent_at(0)))
    coil=Solid.sweep(section,helix,is_frenet=True)
    # Grind both ends flush to the seats. This produces finite contact patches
    # in the planes where the stationary wall and slider actually take thrust.
    coil=coil & box(x-1.25,x+1.25,y,y+length,z-1.25,z+1.25)
    return {'latch_coil__pin':coil}


def spring_fit(parts):
    """Intersect the entire swept wire annulus with the hardware at each stroke."""
    import numpy as np
    import trimesh
    from checks.run_checks import bounds, common

    spec=INTERFACES['red_rail']['spring']
    x,y,z=spring_seat()
    max_outer=spring_radius(spec,spec['stroke'])+spec['wire']/2
    seat_length=spec['installed_length']
    samples=[]
    nearby={}
    for part in ('upper','latch','red_rail'):
        elements=[]
        for name,shape in parts[part].items():
            if isinstance(shape,trimesh.Trimesh):
                continue
            for solid in shape.solids():
                lo,hi=bounds(solid)
                # Include the rail's complete +X stroke and the catch's -Y stroke.
                if hi[0]<x-max_outer or lo[0]+JOINTS['red_dock']['waypoints'][1][0]>x+max_outer:
                    continue
                if hi[1]<y or lo[1]-spec['stroke']>y+seat_length:
                    continue
                if hi[2]<z-max_outer or lo[2]>z+max_outer:
                    continue
                elements.append((name,solid,lo,hi))
        nearby[part]=elements
    for travel in np.linspace(0,spec['stroke'],13):
        length=seat_length-travel
        radius=spring_radius(spec,travel)
        outer,inner=radius+spec['wire']/2,radius-spec['wire']/2
        annulus=cyl_y(outer,y,y+length,x,z)-cyl_y(inner,y-.01,y+length+.01,x,z)
        low,high=bounds(annulus)
        contacts=[]
        for part,offset in [('upper',(0,0,0)),('latch',(0,-travel,0)),
                            ('red_rail',tuple(JOINTS['red_dock']['waypoints'][1])),('red_rail',(0,0,0))]:
            for name,solid,lo,hi in nearby[part]:
                if np.any(np.minimum(high,hi+offset)-np.maximum(low,lo+offset)<1e-7):
                    continue
                volume=sum(s.volume for s in common(solid.translate(offset),annulus))
                if volume>1e-8:
                    contacts.append({'piece':name,'volume_mm3':volume})
        pitch=length/spec['turns']
        normal_pitch=pitch/hypot(1,pitch/(2*pi*radius))
        samples.append(dict(travel_mm=float(travel),bearing_separation_mm=length,pitch_mm=pitch,
                            normal_turn_clearance_mm=normal_pitch-spec['wire'],
                            outside_diameter_mm=2*outer,pilot_radial_clearance_mm=inner-.49,contacts=contacts))
    peak=max((sum(c['volume_mm3'] for c in s['contacts']) for s in samples),default=0)
    solid_height=spec['turns']*spec['wire']
    good=(peak<=.05 and min(s['normal_turn_clearance_mm'] for s in samples)>0
          and samples[-1]['bearing_separation_mm']>solid_height)
    return dict(status='pass' if good else 'fail',samples=samples,max_common_mm3=peak,
                free_length_mm=spec['free_length'],installed_preload_mm=spec['free_length']-seat_length,
                solid_height_mm=solid_height,min_pilot_radial_clearance_mm=min(s['pilot_radial_clearance_mm'] for s in samples),
                method='constant-gauge wire bounded by a full annular cylinder between the actual seats')
