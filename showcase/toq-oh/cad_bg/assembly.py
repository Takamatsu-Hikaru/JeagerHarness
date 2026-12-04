"""Green train and standing robot. pose() returns part transforms in the train frame."""
from functools import lru_cache
import math

from build123d import Circle, Compound, Edge, Face, GeomType, Location, Matrix, Pos, Shell, Solid, Wire
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from build123d.topology.shape_core import List_TopoDS_Shape
from OCP.gp import gp_Trsf
import numpy as np
import trimesh

from cad.assembly import _rotate
from cad.relief import bounds_touch, wall
from cad.util import cyl_y
from cad_bg.params import INTERFACES, JOINTS as TABLE_JOINTS, PREVIEW_MATERIALS, PREVIEW_MIRROR
from cad_bg.params import final_point, survey_matrix
from cad_bg.body import build_car, front_lines
from cad_bg import rail, seat
from cad_bg.joints import knee, shoulder_carrier, cap_fixed
from cad_bg.nose_lines import foot_nose, shoulder_nose

_fx,_fz=front_lines()['fold_pin']
JOINTS={**TABLE_JOINTS,'foot_fold':{**TABLE_JOINTS['foot_fold'],'origin':[_fx,0.,_fz]}}


def joint_origin(name):
    return JOINTS[name]['origin']


def _face_xz(points):
    """Work in XY on the X,Z drawing. wall() subsequently maps it into the car."""
    return Face(Wire.make_polygon([(x,z,0) for x,z in points],close=True))


def _rectangle(tier):
    a,b=tier['x']
    c,d=tier['z']
    return _face_xz([(a,c),(b,c),(b,d),(a,d)])


@lru_cache(maxsize=1)
def _fixed_profiles():
    data=front_lines()
    block=data['fixed_block']
    profiles={name:_rectangle(block[name]) for name in ('belly','neck','neck_base','tab')}
    lo=block['lower_tier']
    a,b=lo['x']
    bottom,top=lo['z']
    edge=[(a,bottom)]
    for x in lo['rib_grooves_x']:
        edge.extend([(x-.3,bottom),(x-.3,bottom+.5),(x+.3,bottom+.5),(x+.3,bottom)])
    profiles['lower_tier']=_face_xz([*edge,(b,bottom),(b,top),(a,top)])
    # The four clipping limits and disc radius are given in upper_tier.profile.
    left,right,zmin=11.05,29.93,8.
    stations=data['stations']
    xs=[s['x'] for s in stations]
    zs=[s['ridge_z'] for s in stations]
    knots=[left,*[x for x in xs if left<x<right],right]
    roof=[(x,float(np.interp(x,xs,zs))-.4) for x in reversed(knots)]
    disc=(Pos(_fx,_fz)*Circle(16.3)).face()
    profile=_face_xz([(left,zmin),(right,zmin),*roof]).intersect(disc)
    profiles['upper_tier']=profile.faces()[0]
    return profiles


def _roller_blank():
    roller=front_lines()['fixed_block']['roller']
    return cyl_y(roller['r'],-roller['half_width'],roller['half_width'],
                 roller['axis_x'],roller['axis_z'])


@lru_cache(maxsize=1)
def foot_block():
    spec=front_lines()['fixed_block']
    profiles=_fixed_profiles()
    def tier(name):
        hw=spec[name]['half_width']
        return wall(profiles[name],-hw,hw)
    roller=spec['roller']
    hw=roller['half_width']
    blank=_roller_blank()
    axle=cyl_y(roller['axle_r'],-hw,hw,roller['axis_x'],roller['axis_z'])
    pin=spec['pin']
    shaft=cyl_y(pin['r'],-pin['half_length'],pin['half_length'],_fx,_fz)
    face=profiles['upper_tier']
    upper=tier('upper_tier')
    # Subtract the top .3, measured along Z, only in the centre .3 band.
    seam=wall(face,-.15,.15).cut(wall(face.translate((0,-.3,0)),-.15,.15))
    base=tier('neck_base')
    return {'fixed_block_lower__body':tier('lower_tier'),
            'fixed_block_belly__body':tier('belly'),
            'fixed_block_upper__body':upper.cut(seam,shaft),
            'fixed_block_neck__body':tier('neck').cut(blank,base),
            'fixed_block_neck_base__body':base,
            'fixed_block_tab__body':tier('tab'),
            'fixed_block_roller__black':blank.cut(axle),
            'fixed_block_axle__pin':axle,'foot_pin__pin':shaft}


def _turned(point,centre,angle):
    dx,dz=point-centre
    c,s=math.cos(angle),math.sin(angle)
    return centre+np.array([c*dx-s*dz,s*dx+c*dz])


def _arc(point,centre,angle):
    return Edge.make_three_point_arc((*point,0),(*_turned(point,centre,angle/2),0),
                                     (*_turned(point,centre,angle),0))


def _profile_sweep(face,centre,angle):
    """Sweep the profile boundary continuously in the moving shell frame."""
    bands=[]
    for edge in face.outer_wire().edges():
        # The circular part of the upper-tier boundary is concentric with
        # the fold. Its zero-area sweep is bounded by the adjacent patches.
        if edge.geom_type==GeomType.CIRCLE:
            if not np.allclose(tuple(edge.arc_center)[:2],centre):
                raise ValueError('Unexpected off-axis profile arc')
            continue
        if edge.geom_type!=GeomType.LINE:
            raise ValueError('Unsupported profile edge')
        a,b=(np.asarray(tuple(v)[:2]) for v in edge.vertices())
        delta=b-a
        t=np.dot(centre-a,delta)/np.dot(delta,delta)
        pts=[a,a+t*delta,b] if 1e-9<t<1-1e-9 else [a,b]
        for p,q in zip(pts,pts[1:]):
            rp,rq=_turned(p,centre,angle),_turned(q,centre,angle)
            edges=[Edge.make_line((*p,0),(*q,0)),_arc(q,centre,angle),
                   Edge.make_line((*rq,0),(*rp,0)),_arc(rp,centre,-angle)]
            patch=Face(Wire(edges))
            bands.append(-patch if patch.normal_at().Z<0 else patch)
    start=-face if face.normal_at().Z<0 else face
    (result,)=start.fuse(*bands).clean().faces()
    return result


def _circle_sweep(x,z,radius,centre,angle):
    start=np.array([x,z])
    unit=(start-centre)/np.linalg.norm(start-centre)
    end=_turned(start,centre,angle)
    outer,inner=start+radius*unit,start-radius*unit
    far,near=_turned(outer,centre,angle),_turned(inner,centre,angle)
    return Face(Wire([_arc(outer,centre,angle),_arc(far,end,math.pi),
                      _arc(near,centre,-angle),_arc(inner,start,math.pi)]))


@lru_cache(maxsize=1)
def foot_sweep():
    spec=front_lines()['fixed_block']
    centre=np.array([_fx,_fz])
    angle=math.radians(JOINTS['foot_fold']['limits_deg'][1])
    result={}
    for name,profile in _fixed_profiles().items():
        hw=spec[name]['half_width']
        result[name]=wall(_profile_sweep(profile,centre,angle),-hw,hw)
    roller=spec['roller']
    face=_circle_sweep(roller['axis_x'],roller['axis_z'],roller['r'],centre,angle)
    result['roller_and_axle']=wall(face,-roller['half_width'],roller['half_width'])
    result['pin']=foot_block()['foot_pin__pin']
    return result


FOLD_GLASS_STOPS={}


@lru_cache(maxsize=1)
def _clearance_tools():
    # Existing fold allowance, mesh chord tolerance and offset-kernel tolerance.
    tools={}
    for name,occupied in foot_sweep().items():
        tool=occupied.offset_3d(None,.25+.02+.0001)
        # A transformed primitive (the transverse pin) can return its closed
        # offset shell. A shell with no solid interior cannot machine a bore.
        if isinstance(tool,Shell) and tool.wrapped.Closed():
            tool=Solid(tool)
        if not tool.solids() or not tool.is_valid or tool.volume<=occupied.volume:
            raise ValueError(f'Invalid fold clearance envelope for {name}')
        tools[name]=tool
    return tools


def _cut_solid(solid,cutter,label):
    args,tools=List_TopoDS_Shape(),List_TopoDS_Shape()
    args.Append(solid.wrapped)
    tools.Append(cutter.wrapped)
    failures=[]
    for tolerance in (0.,1e-7):
        op=BRepAlgoAPI_Cut()
        op.SetArguments(args)
        op.SetTools(tools)
        op.SetNonDestructive(True)
        op.SetRunParallel(False)
        op.SetFuzzyValue(tolerance)
        op.Build()
        if op.IsDone() and not op.Shape().IsNull():
            solids=Compound.cast(op.Shape()).solids()
            if all(s.is_valid and s.volume>0 for s in solids):
                return solids
            failures.append([(s.is_valid,s.volume) for s in solids])
    # OCCT sometimes introduces an invalid sliver even when the result is the
    # original part. Establish empty common volume before keeping that part.
    common=BRepAlgoAPI_Common()
    common.SetArguments(args)
    common.SetTools(tools)
    common.SetRunParallel(False)
    common.Build()
    if common.IsDone() and not common.Shape().IsNull():
        intersections=Compound.cast(common.Shape()).solids()
        if not intersections:
            return [solid]
        volume=sum(s.volume for s in intersections)
    else:
        volume=None
    raise RuntimeError(f'Fold clearance cut failed at {label}; '
                       f'common {volume} mm3, cut results {failures}')


def clear_foot(pieces):
    tools=_clearance_tools()
    FOLD_GLASS_STOPS.clear()
    result={}
    for name,shape in pieces.items():
        candidates={k:v for k,v in tools.items() if bounds_touch(v.bounding_box(),shape.bounding_box())}
        glass='glass' in name
        if glass:
            for key,cutter in candidates.items():
                common=shape.intersect(cutter)
                solids=common.solids() if common else []
                volume=sum(s.volume for s in solids)
                if volume>1e-8:
                    witness=solids[0].vertices()[0].center()
                    FOLD_GLASS_STOPS[name+'/'+key]={'survey_xyz_mm':list(witness),'mm3':volume}
        if candidates and not glass:
            solids=list(shape.solids())
            for key,cutter in candidates.items():
                bb=cutter.bounding_box()
                remaining=[]
                for i,solid in enumerate(solids):
                    if bounds_touch(solid.bounding_box(),bb):
                        remaining.extend(_cut_solid(solid,cutter,f'{name}/{key}[{i}]'))
                    else:
                        remaining.append(solid)
                solids=remaining
            if not solids:
                continue
            shape=solids[0] if len(solids)==1 else Compound(children=solids)
        if shape is not None and shape.solids():
            result[name]=shape
    return result

TRAIN_PARTS=('upper','lower','f_nose','s_core','s_nose','latch','latch_spring','arm_clip')
PARTS=(*TRAIN_PARTS,'red_rail','arm_peg')
TRAIN=dict(leg_spread=0,foot_fold=0,cap_fold=0,cap_roll=0,latch=0,red_dock=0,arm_dock=0,clip_flex=0)
ROBOT={**TRAIN,'leg_spread':12,'foot_fold':90,'cap_fold':90,'cap_roll':180,'red_dock':1,'arm_dock':1}


def build_upper(pebble=True):
    return {**build_car('link',pebble),**build_car('c',pebble),**build_car('band',pebble),
            **build_car('d',pebble),**cap_fixed(),
            **knee(False),**rail.build_receiver(),**seat.build_receiver()}


def build_lower(pebble=True):
    return {**build_car('a',pebble),**build_car('b',pebble),**foot_block(),**knee(True)}


def build_part(part,pebble=True):
    if part=='upper':return build_upper(pebble)
    if part=='lower':return build_lower(pebble)
    if part=='s_core':return shoulder_carrier()
    if part=='f_nose':return foot_nose()
    if part=='s_nose':return shoulder_nose()
    if part=='latch':return rail.build_latch()
    if part=='latch_spring':return rail.build_spring()
    if part=='arm_clip':return seat.build_clip()
    if part=='arm_peg':return seat.build_peg()
    if part=='red_rail':return rail.build_rail()
    raise KeyError(part)


def build_parts(pebble=True,only=None):
    return {p:build_part(p,pebble) for p in PARTS if only is None or p in only}


def translation(offset):
    matrix=np.eye(4)
    matrix[:3,3]=offset
    return matrix


def dock_offset(joint,progress):
    """Interpolate each straight stroke separately, including its end positions."""
    points=np.asarray(JOINTS[joint]['waypoints'],dtype=float)
    station=progress*(len(points)-1)
    segment=min(int(station),len(points)-2)
    return points[segment]+(station-segment)*(points[segment+1]-points[segment])


def pose_final(q=None):
    q={**TRAIN,**(q or {})}
    for k,v in q.items():
        if k not in TRAIN: raise KeyError(k)
        j=JOINTS[k]
        lo,hi=j.get('limits_deg',j.get('limits'))
        if not lo<=v<=hi:raise ValueError(f'{k} outside {lo}..{hi}')
    def turn(k):
        j=JOINTS[k]
        origin = j['origin'] if k == 'clip_flex' else final_point(j['origin'])
        return _rotate(j['axis'],q[k],origin)
    leg=turn('leg_spread')
    # Mesh track for the flexible coil. CAD placement rebuilds its pitch at
    # constant wire gauge; the scene viewer accepts a single mesh per track.
    spring=np.eye(4)
    spec=INTERFACES['red_rail']['spring']
    spring[1,1]=1-q['latch']/spec['installed_length']
    radius_scale=rail.spring_radius(spec,q['latch'])/rail.spring_radius(spec,0)
    spring[0,0]=spring[2,2]=radius_scale
    spring[:3,3]=final_point(rail.spring_seat())*(1-spring.diagonal()[:3])
    return dict(upper=np.eye(4),lower=leg,f_nose=leg@turn('foot_fold'),
                s_core=turn('cap_fold'),s_nose=turn('cap_fold')@turn('cap_roll'),
                arm_clip=turn('clip_flex'),arm_peg=translation(dock_offset('arm_dock',q['arm_dock'])),
                latch_spring=spring,
                red_rail=translation(final_point(dock_offset('red_dock',q['red_dock']))),
                latch=translation(np.asarray(JOINTS['latch']['axis'])*q['latch']))


def pose(q=None):
    return {part: survey_matrix(m) for part, m in pose_final(q).items()}


def move(pieces,m):
    result={}
    linear=m[:3,:3]
    rigid=np.allclose(linear.T@linear,np.eye(3),rtol=0,atol=1e-9)
    if rigid:
        t=gp_Trsf()
        t.SetValues(*m[:3].flatten().tolist())
        loc=Location(t)
    else:
        affine=Matrix(m.tolist())
    for k,s in pieces.items():
        if isinstance(s,trimesh.Trimesh):
            s=s.copy()
            s.apply_transform(m)
        elif rigid:
            s=s.moved(loc)
        else:
            s=s.transform_geometry(affine)
        result[k]=s
    return result


def placed(q=None,pebble=True,only=None,world=None,parts=None):
    matrices=pose(q)
    world=np.eye(4) if world is None else world
    out={}
    for name,pieces in (parts if parts is not None else build_parts(pebble,only)).items():
        if name=='latch_spring' and q and q.get('latch'):
            out.update(move(rail.build_spring(q['latch']),world))
        else:
            out.update(move(pieces,world@matrices[name]))
    return out


def train(pebble=True,parts=None):
    return placed(TRAIN,pebble,only=TRAIN_PARTS,
                  parts=None if parts is None else {p:s for p,s in parts.items() if p in TRAIN_PARTS})


def robot(pebble=True,parts=None):
    world=survey_matrix(_rotate([0,-1,0],90,[0,0,0]))
    out=placed(ROBOT,pebble,world=world,parts=parts)
    floor=min(s.bounds[0,2] if isinstance(s,trimesh.Trimesh) else s.bounding_box().min.Z for s in out.values())
    floor_final=final_point([0,0,floor])
    return move(out,survey_matrix(translation(-floor_final)))


def foot_detail(parts=None):
    m=survey_matrix(_rotate([0,-1,0],90,[0,0,0]))
    if parts is None:
        parts=build_parts(only=('lower','f_nose'))
    shin={k:v for k,v in parts['lower'].items() if k.startswith(('a_','foot_pin_','fixed_block_'))}
    return {**move(shin,m),**move(parts['f_nose'],m@pose({'foot_fold':90})['f_nose'])}

