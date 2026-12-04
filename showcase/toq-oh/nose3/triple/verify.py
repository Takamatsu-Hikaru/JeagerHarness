"""Check the actual RGB release: all cross-vehicle pairs, both slides and catches.

Use numpy, scipy, trimesh, manifold3d and libigl. Coordinates and volumes are
millimetres and mm³ in the receiver frame. Rows of each Studio track encode a
4×4 matrix acting on column vectors. --source demonstrates the original misfit.
"""
import argparse
import itertools
import json
from collections import defaultdict
from functools import cached_property
from pathlib import Path
import sys

import manifold3d as md
import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from igl.copyleft.cgal import intersect_other

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'nose3/chest'))
import verify_motion as motion
OUT=ROOT/'notes/triple/checks'
EXPORT=ROOT.parent/'toq-oh/export'
EPS=1.e-5
VOLUME_EPS=.001
RED=ROOT.parent/'red-ressha/export/scene'
M=md.Manifold


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf8')
    temp.replace(path)


def bounds(points):
    return np.array([points.min(axis=0),points.max(axis=0)])


def as_solid(v,f):
    mesh=md.Mesh64(np.ascontiguousarray(v,dtype=np.float64),np.ascontiguousarray(f,dtype=np.uint64))
    mesh.merge()
    obj=M(mesh)
    if obj.status()==md.Error.NoError and obj.volume()>1.e-12:
        return obj
    return None


def overlap(shapes):
    valid=[s for s in shapes if not s.is_empty()]
    return max(0.,float(M.batch_boolean(valid,md.OpType.Add).volume())) if valid else 0.


class Piece:
    def __init__(self,name,group,v,f):
        self.name,self.group=name,group
        self.v=np.ascontiguousarray(v,dtype=np.float64)
        self.f=np.ascontiguousarray(f,dtype=np.int64)
        self.b=bounds(self.v)
        self.corners=np.array(list(itertools.product(*self.b.T)))

    @cached_property
    def shape(self):
        return as_solid(self.v,self.f)

    @cached_property
    def component_witnesses(self):
        # A triangle sheet can be completely enclosed without crossing a boundary.
        # One vertex per connected component suffices after a no-crossing test.
        a,b,c=self.f.T
        adjacency=coo_matrix((np.ones(2*len(a),dtype=np.uint8),
                              (np.r_[a,b],np.r_[b,c])),shape=(len(self.v),len(self.v))).tocsr()
        _,labels=connected_components(adjacency,directed=False)
        _,indexes=np.unique(labels,return_index=True)
        return self.v[indexes]

    @cached_property
    def triangles_box(self):
        tri=self.v[self.f]
        return tri.min(axis=1),tri.max(axis=1)


def stl_piece(folder,group,entry):
    path=folder/entry['mesh']
    mesh=trimesh.load_mesh(path)
    # Red's exported vertex unit is 0.01 of a stock-mm after its parent scale.
    # Bring it to numerically stable units here and cancel this factor in tracks.
    scale=.01 if group.startswith('r_') else 1.
    return Piece(entry['name'],group,mesh.vertices*scale,mesh.faces)


def scene(folder):
    spec=read(folder/'scene.json')
    tracks=motion.tracks(read(folder/'animation.json'))
    result=defaultdict(list)
    signatures={}
    for group in spec['parts']:
        key=group['id']
        if key.startswith('r_'):
            tracks[key][:,:3,:3]*=100.
        if key[:2] in ('g_','b_') and key[2:] in ('f_nose','s_nose'):
            end=key[2].upper()
            if key[0]=='b':
                base=ROOT/'notes/nose3/Blue/build'/end
                pieces=read(base/'manifest.json')['solids']
            else:
                base=ROOT/'notes/nose3/N3C'/('assembly' if end=='F' else 'chest')/'solids'
                pieces=[{'name':s['name'],'file':s['name']+'.npz'} for s in read(base/'parts.json')]
            actual=[motion.triangles(folder/e['mesh']) for e in group['pieces']]
            facets=[]
            for p in pieces:
                with np.load(base/p['file']) as d:
                    item=Piece(key[0]+'_'+p['name'],key,d['v'],d['f'])
                    facets.append(item.v[item.f])
                    result[key].append(item)
            signatures[key]=motion.triangle_digest(actual)
            if signatures[key]!=motion.triangle_digest(facets):
                raise ValueError('STL and claimed physical solid disagree: '+key)
        else:
            result[key]=[stl_piece(folder,key,p) for p in group['pieces']]
    return result,tracks,signatures


def source():
    result={}
    redspec=read(RED/'scene.json')
    for side,train in [(1,'green'),(-1,'blue')]:
        gl=EXPORT/('scene_green_C5' if side==1 else 'scene_blue_B1')
        parts=read(gl/'scene.json')['parts']
        lips=next(stl_piece(gl,p['id'],e).shape for p in parts for e in p['pieces'] if e['name']=='rail_lips__body')
        bank=next(g for g in redspec['parts'] if g['id']=='D relief bay '+str(-side))
        old=trimesh.load_mesh(RED/next(p['mesh'] for p in bank['pieces'] if '/ gunmetal' in p['name']))
        bars=[s for s in old.split(only_watertight=False,repair=False) if np.allclose(s.extents,[17,4.1,5.4],atol=.02)]
        assert len(bars)==2
        original=M.batch_boolean([as_solid(b.vertices,b.faces) for b in bars],md.OpType.Add)
        def seat(d):
            return original.translate((267.3*1.16-27.5,side*(21.65+d),21.65*1.16-27.75))
        result[train]=dict(components=[b.extents.tolist() for b in bars],
            nominal_lip_overlap_mm3=(seat(16.9)^lips).volume(),
            head_just_outside_lips_mm3=(seat(20.9)^lips).volume(),
            transverse_penetration_sweep={str(d):round((seat(d)^lips).volume(),6) for d in [16.9,17.3,17.8,18.3,18.6,19,19.5,20,20.9]})
    write(OUT/'original.json',result)
    return result


def boxes_in_window(triangle_boxes,b):
    lo,hi=triangle_boxes
    return ((hi>=b[0]-EPS)&(lo<=b[1]+EPS)).all(axis=1)


def inside(shape,points,box):
    # The first outward-facing crossing on a ray identifies an interior point.
    valid=points[((points>box[0]+EPS)&(points<box[1]-EPS)).all(1)]
    direction=np.array([1.,.377834653,.183221711])
    length=2*np.linalg.norm(box[1]-box[0])+2.
    for pt in valid:
        hits=shape.ray_cast(pt,pt+direction*length)
        if hits and np.dot(hits[0].normal,direction)>1.e-7 and np.linalg.norm(np.asarray(hits[0].position)-pt)>EPS:
            return True
    return False


def collision(a,b,mat,world_volume=1.):
    """Intersect triangle interiors even if legacy red paint is an open patch.

    Closed pairs use solid Boolean volume, which also catches complete enclosure.
    Open source meshes are not rewritten or silently dropped. Their candidate
    contact is evaluated against exact triangle intersections by CGAL.
    """
    transformed=a.v @ mat[:3,:3].T+mat[:3,3]
    region=np.stack((np.maximum(transformed.min(0),b.b[0]),np.minimum(transformed.max(0),b.b[1])))
    if np.any(region[0]>region[1]+EPS):
        return None
    fb=b.f[boxes_in_window(b.triangles_box,region)]
    if a.shape is not None and b.shape is not None:
        apart=a.shape.transform(mat[:3])
        vol=max(0.,float((apart^b.shape).volume())*world_volume)
        return ('solid',vol) if vol>VOLUME_EPS else None
    tri=transformed[a.f]
    fa=a.f[boxes_in_window((tri.min(1),tri.max(1)),region)]
    # Limit the tree to triangles in the common box, keeping original vertices.
    if len(fa) and len(fb):
        ids=intersect_other(transformed,fa,b.v,fb,detect_only=True,first_only=True)[0]
        if len(ids):
            return ('surface_crossing_or_touch',None)
    if b.shape is not None:
        seeds=a.component_witnesses @ mat[:3,:3].T+mat[:3,3]
        if inside(b.shape,seeds,b.b):
            return ('surface_enclosed_by_solid',None)
    if a.shape is not None:
        inverse=np.linalg.inv(mat)
        seeds=b.component_witnesses @ inverse[:3,:3].T+inverse[:3,3]
        if inside(a.shape,seeds,a.b):
            return ('surface_enclosed_by_solid',None)
    return None


def full_scan(parts,tracks,first,second):
    allpairs=0
    broad=0
    poses=0
    hits={}
    n=len(next(iter(tracks.values())))
    for ga,aa in parts.items():
        if not ga.startswith(first+'_'):continue
        for gb,bb in parts.items():
            if not gb.startswith(second+'_'):continue
            rec=list(motion.unique_poses(tracks,ga,gb))
            mats=np.stack([m for m,fs in rec])
            for a in aa:
                sweep=motion.poses_of_box(a.corners,mats)
                for b in bb:
                    allpairs+=n
                    idxs=np.flatnonzero(motion.boxes_close(sweep,b.b,EPS))
                    if not len(idxs):continue
                    for idx in idxs:
                        mat,frames=rec[idx]
                        broad+=len(frames)
                        poses+=1
                        detail=collision(a,b,mat,abs(np.linalg.det(tracks[gb][frames[0],:3,:3])))
                        if not detail:continue
                        kind,vol=detail
                        key=(a.name,b.name)
                        row=hits.setdefault(key,dict(parts=key,detection=kind,frames=[],max_mm3=None,peak_frame=None))
                        row['frames'].extend(frames)
                        if vol is not None and (row['max_mm3'] is None or vol>row['max_mm3']):
                            row.update(max_mm3=vol,peak_frame=frames[0])
    for row in hits.values():
        row['frames']=sorted(set(row['frames']))
    return dict(vehicles=[first,second],frames=n,all_piece_frame_pairs=allpairs,
                overlapping_bbox_frame_pairs=broad,distinct_narrow_phase_tests=poses,contacts=list(hits.values()))



def intervals(shape,x,y,zmin=0,zmax=48):
    hits=shape.ray_cast((x,y,zmin),(x,y,zmax))
    return [round(float(h.position[2]),4) for h in hits]


def withdrawal(parts,tracks,vehicle):
    # Reverse from the published final fold, while the other two trains stay
    # exactly in their published poses. The first ten samples depress the
    # published sliding block and its original spring using full-stroke source
    # group matrices. The last ten release it after clearing the entry lips.
    final=423
    sign=1. if vehicle=='g' else -1.
    key=vehicle+'_'
    path=[(0.,0.,v) for v in np.linspace(0.,1.,11)]
    path+=[(x,0.,1.) for x in np.linspace(0.,24.128,99)[1:]]
    path+=[(24.128,y,1.) for y in np.linspace(0.,8.,65)[1:]]
    path+=[(24.128,8.,v) for v in np.linspace(1.,0.,11)[1:]]
    source=EXPORT/('scene_green_C5' if vehicle=='g' else 'scene_blue_B1')
    baseline=motion.tracks(read(source/'animation.json'))
    n=len(path)
    sweep={g:np.repeat(ts[final:final+1],n,axis=0) for g,ts in tracks.items()}
    u=tracks[key+'upper'][final]
    for g in sweep:
        if not g.startswith(key):continue
        native=g[2:]
        if native in ['latch','latch_spring']:
            source_rel=np.linalg.inv(baseline['upper'][183])@baseline[native][183]
            rest=np.linalg.inv(baseline['upper'][168])@baseline[native][168]
        for i,(dx,dy,t) in enumerate(path):
            if native in ['latch','latch_spring']:
                # The spring group is intentionally affine at full stroke.
                sweep[g][i]=u@(rest+t*(source_rel-rest))
            sweep[g][i,:3,3]+=u[:3,:3]@np.array([dx,-sign*dy,0.])
    alpha='b' if vehicle=='g' else 'g'
    return dict(poses=n,intervals=dict(depress=[0,10],slide=[10,108],separate=[108,172],reset=[172,182]),
                complete_train_vs_red=full_scan(parts,sweep,'r',vehicle),
                complete_train_vs_other=full_scan(parts,sweep,vehicle,alpha))


def section_sheet(path,head,lips,guide,bridge,latch,pressed,wall,grey,rest_gap):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import FontProperties
    from matplotlib.patches import PathPatch,Patch
    from matplotlib.path import Path as MplPath
    zh=FontProperties(family='Microsoft YaHei')
    red='#b93830'
    green='#2c7755'
    gold='#c78a21'
    ink='#29323a'
    pale='#a5b8b2'
    transverse=((0.,1,0,0),(0,0,1.,0),(1.,0,0,0))
    def patch(ax,shape,height,colour,orientation=False,wire=False):
        section=(shape.transform(transverse) if orientation else shape).slice(height)
        curves=[]
        for poly in section.to_polygons():
            if len(poly)<3:continue
            xy=np.concatenate([poly,poly[:1]])
            cmd=np.full(len(xy),MplPath.LINETO)
            cmd[0]=MplPath.MOVETO
            cmd[-1]=MplPath.CLOSEPOLY
            curves.append(MplPath(xy,cmd))
        if curves:
            ax.add_patch(PathPatch(MplPath.make_compound_path(*curves),
                       fc='none' if wire else colour,ec=colour if wire else '#29323a',
                       lw=1,ls='--' if wire else '-'))
    fig=plt.figure(figsize=(13,6.3),facecolor='#f6f4ed')
    fig.text(.056,.92,'两处卡合的实际截面',fontproperties=zh,fontsize=23,color=ink)
    fig.text(.057,.87,'绿侧终姿  /  蓝侧左右镜像  /  全部轮廓由发布网格剖切',fontproperties=zh,fontsize=11,color=ink)
    a=fig.add_axes([.056,.265,.215,.47]);b=fig.add_axes([.343,.265,.21,.47]);c=fig.add_axes([.622,.265,.335,.47])
    for ax,title in [(a,'D 段主轨'),(b,'C/D 交界处'),(c,'弹块与轨尾')]:
        ax.set_facecolor('#f6f4ed');ax.set_title(title,loc='left',fontproperties=zh,fontsize=14,pad=12,color=ink)
        ax.set_aspect('equal',adjustable='box');ax.tick_params(labelsize=8,colors='#536057')
        for spine in ax.spines.values():spine.set_color('#b8bbb2')
    for sh,col in [(wall,pale),(grey,pale),(lips,green),(head,red)]:patch(a,sh,300.,col,True)
    a.set(xlim=(14,24.5),ylim=(16.5,34));a.set_xlabel('Y (mm)');a.set_ylabel('Z (mm)')
    for sh,col in [(guide,red),(bridge,green)]:patch(b,sh,241.6,col,True)
    b.set(xlim=(17,25),ylim=(19.5,31.3));b.set_xlabel('Y (mm)');b.set_ylabel('Z (mm)')
    for sh,col in [(wall,pale),(grey,pale),(latch,gold),(head,red)]:patch(c,sh,28.0,col)
    patch(c,pressed,28.0,gold,wire=True)
    c.set(xlim=(275,306),ylim=(12.1,23.6));c.set_xlabel('X (mm)');c.set_ylabel('Y (mm)')
    for x,txt in [(.056,'内宽外窄的轨头扣在两条唇下。'),(.343,'红槽两边与绿凸桥各留 0.24 mm。'),
                  (.622,f'轨尾先自由退 {rest_gap:.2f} mm，随后被弹块挡住。')]:
        fig.text(x,.124,txt,fontproperties=zh,fontsize=10,color=ink)
    fig.legend(handles=[Patch(facecolor=red,label='红车轨 / 槽'),Patch(facecolor=green,label='绿车唇 / 凸桥'),
                        Patch(facecolor=gold,label='弹块（虚线为按下）'),Patch(facecolor=pale,label='D 车体')],
               loc='lower left',bbox_to_anchor=(.051,.015),ncol=4,frameon=False,prop=zh)
    fig.savefig(path,dpi=150,facecolor=fig.get_facecolor())
    plt.close(fig)


def mechanisms(parts,tracks,stamp,label):
    records={}
    registry={p.name:p for group in parts.values() for p in group}
    for key,word,sign in [('g','green',1.),('b','blue',-1.)]:
        side=key+'_'
        frame=423
        upper=tracks[side+'upper'][frame]
        def in_upper(name,i=frame):
            part=registry[name]
            local=np.linalg.inv(tracks[side+'upper'][i])@tracks[part.group][i]
            solid=part.shape
            if solid is None: raise ValueError('Nonclosed interface: '+name)
            return solid.transform(local[:3])
        rails=[in_upper('r_'+word+'_rail_'+name) for name in ['low','high']]
        head=M.batch_boolean(rails,md.OpType.Add)
        guide=in_upper('r_'+word+'_lower_guide')
        lips=in_upper(side+'rail_lips__body')
        body=in_upper(side+'d__body')
        grey=in_upper(side+'d__grey')
        stripe=in_upper(side+'d__white')
        bridge=in_upper(side+'band__body')
        relaxed=in_upper(side+'latch_slider__black')
        opened=relaxed.translate((0,-sign*2.6,0))
        def checks(x=0.,out=0.,pressed=False):
            shifted=head.translate((x,out*sign,0))
            return {n:round(max(0.,(shifted^solid).volume()),6) for n,solid in
                    [('catch',opened if pressed else relaxed),('upper_lips',lips),('D_wall',body),('D_grey_end',grey),('D_white_end',stripe)]} | {
                    'lower_guide_x_bridge':round(max(0.,(guide.translate((x,sign*out,0))^bridge).volume()),6)}
        locked={str(d):checks(x=-d) for d in [0,.2,.3,.35,.4,.45,.5,.55,.6,.65,.7,.8,1.,2,4,4.8,5,5.5,6,7,8,9,12]}
        released_path=[]
        for x in np.linspace(0,-24.128,99):
            released_path.append(dict(rail_dx=float(x),rail_out=0.,mm3=checks(float(x),0.,True)))
        for y in np.linspace(.125,8.,64):
            released_path.append(dict(rail_dx=-24.128,rail_out=float(y),mm3=checks(-24.128,float(y),True)))
        # This is a blind lower guide, open at its approach end. The upper spring
        # stop supplies the reverse restraint. Exercise the lower end independently.
        over={str(d):checks(x=d) for d in [0.,.12,.21,.25,.35,.65,1.]}
        sidepull={str(d):checks(out=d) for d in [0.,.15,.25,.4,.65,1.,1.5]}
        local=np.linalg.inv(tracks[side+'upper'])@tracks[side+'latch']
        travel=-sign*(local[:,1,3]-local[frame,1,3])
        spring=np.linalg.inv(tracks[side+'upper'])@tracks[side+'latch_spring']
        moving=np.flatnonzero(travel>.005)
        peak=int(np.argmax(travel))
        sections={}
        for y in [17.5,19.,20.3]:
            sections[str(sign*y)]={name:intervals(shape,300.,sign*y) for name,shape in [('red_rails',head),('receiver_lips',lips)]}
        lower={str(sign*y):{name:intervals(shape,241.6,sign*y,16,34) for name,shape in [('red_guide',guide),('side_bridge',bridge)]}
               for y in [20.08,20.4,20.68]}
        release=withdrawal(parts,tracks,key)
        # The original red side of this joint had no return shoulder. Resolve the
        # remaining free stroke directly against the closed, relaxed spring catch.
        lo,hi=0.,8.
        for _ in range(18):
            mid=(lo+hi)/2
            if (head.translate((-mid,0,0))^relaxed).volume()>1.e-6:hi=mid
            else:lo=mid
        pressure_witness=[]
        rail_names=['r_'+word+'_rail_'+n for n in ('low','high')]
        for i in moving:
            r=M.batch_boolean([in_upper(n,i) for n in rail_names],md.OpType.Add)
            catch=in_upper(side+'latch_slider__black',i)
            pressure_witness.append(dict(frame=int(i),retract_mm=float(travel[i]),
               actual_overlap_mm3=max(0.,(r^catch).volume()),
               if_catch_stayed_released_mm3=max(0.,(r^relaxed).volume()),
               gap_to_loaded_catch_mm=r.min_gap(catch,2.)))
        spring_piece=next(p for p in parts[side+'latch_spring'] if p.name.startswith(side))
        if spring_piece.shape is None:raise ValueError('Nonclosed compression spring')
        spring_closed=spring_piece.shape.transform(spring[frame,:3])
        spring_loaded=spring_piece.shape.transform(spring[peak,:3])
        def axial_size(obj):
            box=np.asarray(obj.bounding_box()).reshape(2,3)
            return float(box[1,1]-box[0,1])
        if key=='g':
            section_sheet(OUT/(label+'_sections.png'),head,lips,guide,bridge,relaxed,opened,body,grey,hi)
        primary_contact_start={'last_free_probe_mm':lo,'first_obstructed_probe_mm':hi,'sensitivity_mm3':1.e-6}
        records[word]=dict(whole_train_release=release,reverse_free_stroke=primary_contact_start,station_frame=frame,red_twin_rail_bounds=head.bounding_box(),
            red_lower_guide_bounds_in_receiver=guide.bounding_box(),upper_z_crossings_x300=sections,
            lower_z_crossings_x241p6=lower,locked_reverse_mm3=locked,forward_overtravel_mm3=over,
            transverse_pull_mm3=sidepull,
            published_latch_stroke=dict(moving_frames=moving.tolist(),peak_frame=peak,peak_travel_mm=float(travel[peak]),
                peak_intersection_if_catch_stayed_at_rest_mm3=max(row['if_catch_stayed_released_mm3'] for row in pressure_witness),
                maximum_actual_intersection_mm3=max(row['actual_overlap_mm3'] for row in pressure_witness),
                minimum_loaded_clearance_mm=min(row['gap_to_loaded_catch_mm'] for row in pressure_witness),
                forcing_and_clearance=pressure_witness,
                final_travel_mm=float(travel[frame]),spring_length_at_rest_mm=axial_size(spring_closed),spring_length_at_peak_mm=axial_size(spring_loaded),spring_ratio_at_peak=float(spring[peak,1,1]/spring[frame,1,1])),
            acceptance=dict(final_has_clearances=not any(checks().values()),
                forward_stop=over['0.35']['lower_guide_x_bridge']>.1 and over['0.35']['D_grey_end']>.1,
                reverse_free_stroke_between_0p3_and_0p6=bool(.3<hi<.6),
                flange_transversely_captured=sidepull['1.0']['upper_lips']>1,
                loaded_then_reset=bool(max(row['actual_overlap_mm3'] for row in pressure_witness)<.001 and max(row['if_catch_stayed_released_mm3'] for row in pressure_witness)>.1 and travel[peak]>.9 and abs(travel[frame])<.001 and axial_size(spring_closed)-axial_size(spring_loaded)>.9),
                complete_release=not release['complete_train_vs_red']['contacts'] and not release['complete_train_vs_other']['contacts'] and not any(any(t['mm3'].values()) for t in released_path)),
            forced_release=dict(pressed_travel_mm=2.6,tested_poses=len(released_path),
                max_overlaps_mm3={n:max(t['mm3'][n] for t in released_path) for n in released_path[0]['mm3']},
                path= released_path))
    write(OUT/(label+'_mechanism.json'),dict(**stamp,interfaces=records,
          limit='Geometry of the revised interfaces. Prescribed positions at 0.25 mm or finer on axial release and 0.125 mm on lateral withdrawal; material strength and operating force are not measured.'))
    for side,r in records.items():
        print(side,r['published_latch_stroke']['peak_travel_mm'],r['locked_reverse_mm3']['8'],
              r['forward_overtravel_mm3']['0.35'],r['transverse_pull_mm3']['1.0'],r['forced_release']['max_overlaps_mm3'],flush=True)


def stance(parts,tracks,stamp,label):
    from scipy.spatial import ConvexHull
    result={}
    for car,word,source in [('g','green','scene_green_C5'),('b','blue','scene_blue_B1')]:
        key=car+'_'
        trace={}
        for group,items in parts.items():
            if not group.startswith(key):continue
            mesh=np.concatenate([p.v for p in items])
            hull=mesh[ConvexHull(mesh).vertices]
            m=tracks[group]
            trace[group]=(hull @ m[:,2,:3].T).min(axis=0)+m[:,2,3]
        zs=np.min(list(trace.values()),axis=0)
        final=423
        m=tracks[key+'f_nose'][final]
        feet=np.concatenate([p.v for p in parts[key+'f_nose']])
        world=feet@m[:3,:3].T+m[:3,3]
        contact={}
        for tol in [.001,.02,.1,.5]:
            v=world[world[:,2]<zs[final]+tol]
            contact[str(tol)]=dict(xy_bounds=bounds(v[:,:2]).tolist(),vertices=len(v))
        joint=next(q for q in read(EXPORT/source/'scene.json')['joints'] if q['id']=='leg_spread')
        k=np.r_[joint['origin'],1]
        lower=tracks[key+'lower']
        upper=tracks[key+'upper']
        relative=np.linalg.inv(upper)@lower
        a=np.degrees(np.arctan2(relative[:,1,0],relative[:,0,0]))
        result[word]=dict(lowest_height_series_mm=zs.tolist(),lowest_world_z_mm=float(zs.min()),min_frame=int(np.argmin(zs)),
                 final_z_mm=float(zs[final]),final_sole_xy_by_height_above_lowest_mm=contact,
                 final_knee_angle_deg=float(a[final]),peak_pivot_error_mm=float(np.linalg.norm(lower@k-upper@k,axis=1).max()),
                 extreme_knee_angles_deg=[float(a.min()),float(a.max())],
                 ground_plane_mm=0.,peak_above_floor_after_dock_mm=float(zs[247 if key=='g_' else 315:].max()))
    write(OUT/(label+'_stance.json'),dict(**stamp,vehicles=result))
    for k,r in result.items():
        print(k,'sole',r['final_z_mm'],'lowest',r['lowest_world_z_mm'],'at',r['min_frame'],'knee',r['final_knee_angle_deg'],flush=True)


def summary(stamp,label):
    rows={k:read(OUT/(label+'_'+k+'.json')) for k in ('rg','rb','bg','stance','mechanism')}
    if any(r['scene_sha256']!=stamp['scene_sha256'] or r['animation_sha256']!=stamp['animation_sha256'] for r in rows.values()):
        raise ValueError('Mismatched checks for the scene or animation')
    pairs=[rows[k] for k in ('rg','rb','bg')]
    stance_rows=rows['stance']['vehicles']
    mechs=rows['mechanism']['interfaces']
    report=['# 三车配合实体验收','',f"场景 `{stamp['scene']}`，{pairs[0]['frames']} 个发布帧。两侧四只车头的封闭原件已与对应发布 STL 的全部三角形核对。封闭对报告大于 0.001 mm³ 的穿插，未闭合的涂层使用原三角面检测交线及表面被封闭体包裹的情形。",'',
            '| 两车 | 零件 × 帧 | 实际进入近距检测的独立姿态对 | 检出体积穿插或待判曲面交线的零件对 |',
            '| --- | ---: | ---: | ---: |']
    for k,word in [('rg','红 / 绿'),('rb','红 / 蓝'),('bg','蓝 / 绿')]:
        r=rows[k]
        report.append(f"| {word} | {r['all_piece_frame_pairs']:,} | {r['distinct_narrow_phase_tests']:,} | {len(r['contacts'])} |")
    report+=['','## 两处接口的分工','',
             '绿、蓝侧各有两个挂点。D 段的钢灰色双轨属于红车，两片宽头从宽口横入，窄颈沿两条槽唇纵滑。槽唇挡侧拔，弹块挡回滑。另一处由绿、蓝色 C/D 束带的凸桥沿红车 C 部的槽口滑进，红槽两边导向，盲端挡住继续插入。','',
             '| 绿、蓝侧独立测量 | 绿 | 蓝 |','| --- | ---: | ---: |']
    checks=[
        ('锁后回滑至挡肩接触，mm',lambda r:r['reverse_free_stroke']['first_obstructed_probe_mm']),
        ('在原位向外侧拔 1 mm，与槽唇重叠，mm³',lambda r:r['transverse_pull_mm3']['1.0']['upper_lips']),
        ('正向多插 0.35 mm，与主槽灰端壁重叠，mm³',lambda r:r['forward_overtravel_mm3']['0.35']['D_grey_end']),
        ('正向多插 0.35 mm，与下槽盲端重叠，mm³',lambda r:r['forward_overtravel_mm3']['0.35']['lower_guide_x_bridge']),
        ('弹块保持自然高度时，与通过轨头的最大重叠，mm³',lambda r:r['published_latch_stroke']['peak_intersection_if_catch_stayed_at_rest_mm3']),
        ('弹块实际运动时，与通过轨头的最大重叠，mm³',lambda r:r['published_latch_stroke']['maximum_actual_intersection_mm3']),
        ('实际弹簧自由安装长度 / 峰值压缩长度，mm',lambda r:"%.2f / %.2f"%(r['published_latch_stroke']['spring_length_at_rest_mm'],r['published_latch_stroke']['spring_length_at_peak_mm']))]
    def pretty(x):
        return f'{x:.3f}' if isinstance(x,float) else x
    for name,fn in checks:
        report.append('| '+name+' | '+' | '.join(str(pretty(fn(mechs[color]))) for color in ('green','blue'))+' |')
    report+=['','## 解锁与落地','',
             '从合体终姿分别压下本车原弹块 2.6 mm，弹簧按原车全行程压缩。让整车纵向回滑 24.128 mm，再横向离开 8 mm，松开空座。两侧各查 183 个完整车辆姿态，涵盖与红车及另侧列车的接触。','']
    for key,word in [('green','绿'),('blue','蓝')]:
        a=stance_rows[key]
        r=mechs[key]['whole_train_release']
        n=sum(len(r[k]['contacts']) for k in ['complete_train_vs_red','complete_train_vs_other'])
        report.append(f"- {word}侧退出检出 {n} 对体积穿插或待判曲面交线。全片最低点 {a['lowest_world_z_mm']:.4f} mm，终姿最低点 {a['final_z_mm']:.6f} mm。膝轴终角 {a['final_knee_angle_deg']:.2f}°，旋转中心最大漂移 {a['peak_pivot_error_mm']:.6f} mm。")
    report+=['','图中截面直接来自最终实体。横剖位置使用绿车本体坐标 X=300.0 和 241.6 mm，弹块纵剖 Z=28.0 mm。双足接地按真实最低顶点计算。仿真未量测塑胶强度、操作力、质量分布或自立稳定性。原始旧红件与导槽不合的体积对照在 original.json。','',
             f"场景文件 SHA-256 `{stamp['scene_sha256']}`，动画文件 SHA-256 `{stamp['animation_sha256']}`。",'']
    (OUT/(label+'_results.md')).write_text('\n'.join(report).replace('\\n','\n'),encoding='utf8')
    positive=(all(not row['contacts'] for row in pairs) and
              all(all(q['acceptance'].values()) for q in mechs.values()) and
              all(abs(q['final_z_mm'])<.002 and q['lowest_world_z_mm']>-.002 for q in stance_rows.values()))
    if not positive:
        raise SystemExit('See check reports for failed engagement, floor, or collision conditions.')


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--scene',type=Path,default=EXPORT/'scene_triple_RGB')
    cli.add_argument('--source',action='store_true')
    cli.add_argument('--label',default='final')
    cli.add_argument('--task',choices=['all','rg','rb','bg','mechanism','stance'],default='all')
    args=cli.parse_args()
    if args.source:
        print(source(),flush=True)
        return
    parts,tracks,ends=scene(args.scene)
    stamp={'scene':str(args.scene),'scene_sha256':motion.digest(args.scene/'scene.json'),
           'animation_sha256':motion.digest(args.scene/'animation.json'),'closed_end_triangles_sha256':ends}
    for pair in ('rg','rb','bg'):
        if args.task not in ['all',pair]:continue
        data=full_scan(parts,tracks,*pair)
        write(OUT/(args.label+'_'+pair+'.json'),dict(**stamp,**data))
        print(pair,data['distinct_narrow_phase_tests'],len(data['contacts']),flush=True)
    if args.task in ('all','stance'):
        stance(parts,tracks,stamp,args.label)
    if args.task in ('all','mechanism'):
        mechanisms(parts,tracks,stamp,args.label)
    if args.task=='all':
        summary(stamp,args.label)


if __name__=='__main__':
    main()

