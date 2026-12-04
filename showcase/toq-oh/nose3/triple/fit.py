"""Three-train, millimetre docking transforms. Column vectors and +Z upright.

The side trains take their own published upright transforms first. The red world
is in physical millimetres, after its original Studio unit has been multiplied
by 100. The published local red STL replacements are already multiplied by 100.
"""
from pathlib import Path
import json
from math import radians, tan
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'notes/triple'
RED = ROOT.parent/'red-ressha/export/scene'
EXPORT = ROOT.parent/'toq-oh/export'
WIDTH_OFFSET = 43.4
RETURN_CLEARANCE = .45
TAIL = (252.3-248.1)*1.16-RETURN_CLEARANCE
SLIDE = 20.8*1.16
OUTSIDE = 8.0
UPPER_PIVOT = 1.5474718
RED_DX = UPPER_PIVOT - 21.65*1.16 + 27.75
RED_DZ = (252.3+7.5)*1.16 - UPPER_PIVOT - 99.
PLACEMENT = {'r':[RED_DX,0.,RED_DZ],'g':[0.,-WIDTH_OFFSET,0.],'b':[0.,WIDTH_OFFSET,0.]}


def world_from_native(vehicle, side_gap_mm=0., axial_offset_mm=0.):
    """Post-transform a posed train. Positive gaps move that leg out and up."""
    matrix=np.eye(4); matrix[:3,3]=PLACEMENT[vehicle]
    if vehicle in ('g','b'):
        matrix[1,3]+=(-1 if vehicle=='g' else 1)*side_gap_mm
        matrix[2,3]+=axial_offset_mm
    return matrix


def catch_mm(side, side_gap_mm, axial_offset_mm):
    """Compression into the car relative to the relaxed catch, positive mm."""
    if side not in ('g','b','green','blue'):raise ValueError(side)
    trailing = 252.3*1.16-axial_offset_mm-TAIL
    end = 248.1*1.16
    leading = trailing+TAIL+15.*1.16
    if leading < 239.9*1.16: return 0.
    pressure=max(0., 1.-max(0.,end-leading)/1.16*tan(radians(30.))-side_gap_mm)
    # The sprung block finishes returning just after the bar's trailing edge clears it.
    return pressure*min(1.,max(0.,1.-(trailing-end)/.27))


def initial():
    return dict(placement_mm=PLACEMENT,outside_mm=OUTSIDE,slide_mm=SLIDE,replacements={},additions=[],
                status='placement ready; revised couplings pending',
                frame='column vectors, upright +Z, cab fronts -X, green on -Y. Red base is its published world converted to mm.',
                replacement_units='Red replacement and addition meshes use red native STL vertices times 100, under the existing red group. Green and blue additions use their native mm unit.')


def box(lo,hi):
    import manifold3d as md
    return md.Manifold.cube(np.subtract(hi,lo)).translate(lo)


def face_prism(points, near_y, far_y):
    import manifold3d as md
    # Map the polygon's second coordinate to local z and its extrusion to -y.
    section=md.CrossSection([np.array(points,dtype=float)])
    return section.extrude(far_y-near_y).rotate((90,0,0)).translate((0,far_y,0))


def flange(x0,x1,z0,z1,near_y,far_y):
    import manifold3d as md
    r=(z1-z0)/2-.06
    section=md.CrossSection.square((x1-x0-2*r,z1-z0-2*r)).translate((x0+r,z0+r))
    section=section.offset(r,circular_segments=32)
    return section.extrude(far_y-near_y).rotate((90,0,0)).translate((0,far_y,0))


def red_rails():
    """Real D bay coordinates. Retain the two original mouldings' shared centre."""
    total=15.*1.16; x0=19.-total/2; x1=19.+total/2
    half_gap=1.4*1.16; width=4.6*1.16; neck=2.6*1.16
    tip=WIDTH_OFFSET-16.9; shoulder=tip-1.5
    result=[]
    for sign in (-1,1):
        inner=27.75+sign*half_gap
        low,high=sorted((inner,inner+sign*width)); a,b=sorted((inner,inner+sign*neck))
        cap=flange(x0,x1,low,high,shoulder,tip)
        # Root the slim neck on the original side panel. A broad foot remains below
        # the neighbouring train, while the narrow outer stem clears the two lips.
        root=flange(x0+.25,x1-.25,low+.26,high-.26,17.87,21.4)
        stem=box((x0+1.16,21.38,a),(x1-1.16,shoulder+.02,b))
        # The tail sits deep inside the socket. Its blunt end arrests reverse travel
        # before a shoulder can visibly shake on the two bearing surfaces.
        mid=(a+b)/2
        rear=x0-TAIL
        tail=face_prism([(rear,mid-.98),(rear+.28,mid-1.24),(x0+3.,mid-1.24),
                         (x0+3.,mid+1.24),(rear+.28,mid+1.24),(rear,mid+.98)],
                        shoulder-.17,tip)
        support=box((rear+1.05,21.38,mid-.72),(x0+2.,shoulder+.02,mid+.72))
        result.append(cap+stem+root+tail+support)
    return result


def red_lower_socket():
    """Red C: a shallow, blind U-guide for the side train's existing bridge."""
    # Transform the exported bridge bounds into the upright MID_car frame.
    x0=233.16-UPPER_PIVOT-RED_DZ-8.; x1=250.212-UPPER_PIVOT-RED_DZ-8.
    z0=21.576-UPPER_PIVOT+RED_DX; z1=29.232-UPPER_PIVOT+RED_DX
    left=x0-.20; mouth=x1+2.85
    bottom=z0-.24; top=z1+.24; wall=1.20
    # Back sits on the original three horizontal cast ridges (outer plane y=19.35).
    base=flange(left-1.25,mouth,bottom-wall,top+wall,19.35,20.12)
    # The rim stops below its mating bridge's root, leaves a measurable overlap,
    # and opens up at the end where the bridge enters from +x.
    lead=.55; lip=23.38
    path=[(left-wall,bottom-wall),(mouth-.45,bottom-wall),(mouth,bottom-wall+.35),
          (mouth,bottom-lead),(mouth-2.,bottom),(left,bottom),(left,top),
          (mouth-2.,top),(mouth,top+lead),(mouth,top+wall-.35),(mouth-.45,top+wall),
          (left-wall,top+wall)]
    return base+face_prism(path,20.08,lip)


def red_d_without_old_housings(src):
    """Keep the original oriented binary facets except the two closed housing islands."""
    import trimesh
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    dtype=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('attr','<u2')]);tri=np.asarray(np.memmap(src,mode='r',offset=84,dtype=dtype)['v'])
    v,inv=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True);f=inv.reshape(-1,3)
    e=f[:,[0,1,1,2,2,0]].reshape(-1,2);adj=coo_matrix((np.ones(len(e)),(e[:,0],e[:,1])),shape=(len(v),len(v)))
    _,group=connected_components(adj,directed=False);deleted=[]
    for g in np.unique(group):
        pts=v[group==g];lo=pts.min(0);hi=pts.max(0)
        if np.allclose((lo[0],hi[0]),(10.5,27.5),atol=.001) and min(abs(lo[2]-21.8),abs(lo[2]-28.3))<.001:
            deleted.append(g)
    assert len(deleted)==2,(src,deleted)
    keep=~np.isin(group[f[:,0]],deleted); assert np.sum(~keep)==376
    return trimesh.Trimesh(v*100., f[keep],process=False)


def mesh_for_red(shape):
    import trimesh
    m=shape.to_mesh()
    return trimesh.Trimesh(m.vert_properties[:,:3]*100.,m.tri_verts,process=False)


def atomic_export(mesh, path):
    # The Studio may hard-link the previously published file. Replace the inode.
    blob=mesh.export(file_type='stl')
    if path.is_file() and path.read_bytes()==blob:return
    temp=path.with_suffix('.tmp');temp.write_bytes(blob);temp.replace(path)


def build_fit():
    data=initial(); meshes=OUT/'interface_meshes';meshes.mkdir(parents=True,exist_ok=True)
    red_scene=json.loads((RED/'scene.json').read_text(encoding='utf8'))
    by_name={p['id']:p for p in red_scene['parts']}
    for hand,sign in [('green',-1),('blue',1)]:
        gid=f'D relief bay {sign}';old=next(x for x in by_name[gid]['pieces'] if x['material']=='gunmetal')
        repl=meshes/f'red_D_{hand}_casting.stl';atomic_export(red_d_without_old_housings(RED/old['mesh']),repl)
        data['replacements']['r_'+old['name']]=str(repl)
        for label,group,shape in [('rail_low',gid,red_rails()[0]),('rail_high',gid,red_rails()[1]),('lower_guide','MID_car',red_lower_socket())]:
            obj=shape.mirror((0,1,0)) if sign<0 else shape
            assert obj.volume()>0 and len(obj.decompose())==1
            suffix='_r2' if label.startswith('rail_') else ''
            path=meshes/f'red_{hand}_{label}{suffix}.stl'
            atomic_export(mesh_for_red(obj),path)
            data['additions'].append(dict(name=f'r_{hand}_{label}',group='r_'+group,material='r_gunmetal',mesh=str(path)))
    data['status']='candidate: upper D flanged rails and lower C bridge guides, both hands; awaiting independent sweep'
    data['geometry']={'red_original_bar':{'native_center_x':19.,'native_center_z':[24.5,31.],'bar_bounds_x':[10.5,27.5],'width_z':5.4,'depth_y':4.1},
                      'upper':{'axial_length_mm':17.4,'head_width_mm':4.6*1.16,'stem_width_mm':2.6*1.16,'head_thickness_mm':1.5,'native_outer_abs_y_mm':26.5,'stop_tail_extension_mm':TAIL,'designed_free_return_mm':RETURN_CLEARANCE,'stock_face_abs_y_mm':17.87},
                      'lower':{'original_green_blue_bridge_xyz_mm':[[233.16,19.275,21.576],[250.212,20.7,29.232]],'red_mating_rim_abs_y_mm':23.38,
                               'engaged_y_mm':23.38-(WIDTH_OFFSET-20.7),'width_clearance_per_jaw_mm':.24,'end_clearance_mm':.20,'direction_in_red_C':'open +X, insert towards -X'}}
    add_hip(data,meshes,by_name)
    fp=OUT/'fit.json'; temp=fp.with_suffix('.tmp');temp.write_text(json.dumps(data,indent=2),encoding='utf8');temp.replace(fp)
    return data


def hip_meshes():
    """Fork on the original B/C offset hinge. Its tip nests inside C in train mode."""
    import manifold3d as md
    # front_fold +x points down in robot mode. The unpainted carrier is asymmetric
    # in profile so that its two cheeks taper into the moving underframe void.
    def cheek(lo,hi):
        xz=[(-3.5,-14.6),(3.,-15.8),(11.,-15.8),(21.,-14.6),(28.,-12.65),
            (30.9,-11.7),(31.1,-10.3),(30.65,-9.6),(22.,-9.5),(-3.5,-9.5)]
        return face_prism(xz,lo,hi)
    left=cheek(-13.75,-7.05);right=cheek(7.05,13.75)
    # Stitch the two cheeks into one transverse casting. At negative x its two
    # feet meet the underside of the live short C section, carried by this shaft.
    bridge=face_prism([(-3.50,-14.6),(3.,-15.8),(5.1,-15.8),(5.1,-9.5),(-3.5,-9.5)],-13.75,13.75)
    base=bridge+left+right
    for yc in (-9.1,9.1):
        base+=box((-3.45,yc-2.65,-11.0),(-.35,yc+2.65,-7.05))
    # A short triangular moulded tongue overlaps the top of the centre gap.
    tri=md.CrossSection([np.array([(3.8,-7.9),(4.5,-8.0),(12.6,-1.45),(13.4,0),(12.6,1.45),(4.5,8.),(3.8,7.9)])]).extrude(1.3).translate((0,0,-15.6))
    base+=tri
    rear=face_prism([(24.9,-11.5),(32.,-11.5),(35.8,-11.15),(36.25,-10.7),
                     (36.25,-9.65),(35.8,-9.3),(24.9,-9.3)],-3.75,3.75)
    rung=box((25.,-9.,-10.1),(27.7,9.,-9.52));base=base+rung+rear
    core=face_prism([(5.12,-15.01),(13.4,-14.88),(21.,-14.15),(26.5,-12.8),
                     (28.1,-12.25),(28.3,-11.0),(28.,-10.35),(8.5,-10.35),(5.12,-10.43)],-4.85,4.85)
    bore=md.Manifold.cylinder(14.,2.0,2.0,40).translate((22.9,0.,-19.))
    core=core-bore
    core=core+box((6.,-8.,-11.72),(8.,8.,-10.65))
    core=core-base
    return [('hip_fork','scarlet',base),('hip_bored_insert','black_plastic',core)]

def red_components(group,material,by_name):
    import trimesh
    entry=next(p for p in by_name[group]['pieces'] if p['material']==material)
    return entry,trimesh.load_mesh(RED/entry['mesh']).split(only_watertight=False,repair=False)


def closed_component(component):
    import manifold3d as md
    mesh=md.Mesh64(np.ascontiguousarray(component.vertices),np.ascontiguousarray(component.faces,dtype=np.uint64));mesh.merge()
    body=md.Manifold(mesh)
    assert body.volume()>0 and body.status()==md.Error.NoError
    return body


def hip_solids(by_name):
    import manifold3d as md
    hips=hip_meshes();fork=hips[0][2];insert=hips[1][2]
    _,stock=red_components('JOINT_front_fold','scarlet',by_name)
    # Mate to the two real overlapping roof ribs without duplicating their material.
    mounts=[]
    for part in stock:
        a,b=part.bounds
        if b[0] < -3.6 or a[0]>-.05 or a[2]>-7.04 or b[2]<-15.9:continue
        if min(part.extents)<.03 or not part.is_watertight:continue
        old=closed_component(part)
        if (old^fork).volume()>.0001:mounts.append(old)
    assert len(mounts)==2
    fork=fork-md.Manifold.batch_boolean(mounts,md.OpType.Add)
    pieces=[]
    for sign,label in [(-1,'left'),(1,'right')]:
        rail=box((3.,12.05,-17.),(30.8,14.2,-8.5));rail=rail if sign>0 else rail.mirror((0,1,0))
        cast=fork^rail
        # Molded breaks allow the thin black strips to follow the tapered red cheek.
        for x in (9.2,19.3,27.5):
            d=box((x,12.0,-19.),(x+.36,14.3,-12.95));d=d if sign>0 else d.mirror((0,1,0));cast-=d
        fork-=cast;pieces.append(('hip_side_'+label,'black_plastic',cast))
    pieces.extend([('hip_fork','scarlet',fork),('hip_bored_insert','black_plastic',insert)])
    return pieces


def hip_floor_cut(hip):
    """Conservative envelope of the real hinge through the 1.8-mm internal floor.

    At a fixed y each point rotates on the xz circle about MID (20.5,44).
    Where that circle passes through the floor z=13.2..15.0 its greater x
    root bounds the cut. The original floor starts at x=20.56 (the hinge seam).
    """
    from math import sqrt
    import manifold3d as md
    a,b=20.5,44.; slots=[]
    for y0,y1 in [(0,3.98),(3.98,5.08),(5.08,6.81),(6.81,9.25),(9.25,13.99)]:
        band=hip ^ box((-10,max(0,y0-.24),-25),(42,y1+.24,1))
        pts=band.to_mesh().vert_properties[:,:3];rad=np.hypot(pts[:,0],pts[:,2]).max()+.24
        if rad<b-15.15:continue
        end=a+sqrt(rad*rad-(b-15.15)**2)
        cutter=box((20.,y0,12.9),(end,y1,15.3));slots.extend([cutter,cutter.mirror((0,1,0))])
    return md.Manifold.batch_boolean(slots,md.OpType.Add)


def replace_stock_component(path,component,shaped):
    import trimesh
    dt=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('attr','<u2')]);original=np.asarray(np.memmap(path,mode='r',offset=84,dtype=dt)['v'])
    def ids(tris):
        a=np.array(tris,dtype='<f4');a[a==0]=0
        order=np.lexsort((a[:,:,2],a[:,:,1],a[:,:,0]),axis=1)
        return np.ascontiguousarray(a[np.arange(len(a))[:,None],order]).reshape(-1,9).view('V36').reshape(-1)
    keep=~np.isin(ids(original),ids(component.triangles));assert np.count_nonzero(~keep)==len(component.faces)
    new=shaped.to_mesh();tri=np.concatenate([original[keep],new.vert_properties[:,:3][new.tri_verts]]).reshape(-1,3)
    return trimesh.Trimesh(tri*100.,np.arange(len(tri)).reshape(-1,3),process=False)


def add_hip(data,meshes,by_name):
    import manifold3d as md
    pieces=hip_solids(by_name)
    for name,material,part in pieces:
        assert part.status()==md.Error.NoError and len(part.decompose())==1,(name,[c.volume() for c in part.decompose()])
        p=meshes/(name+'.stl');atomic_export(mesh_for_red(part),p)
        data['additions'].append(dict(name='r_'+name,group='r_JOINT_front_fold',material='r_'+material,mesh=str(p)))
    combined=md.Manifold.batch_boolean([p for _,_,p in pieces],md.OpType.Add)
    entry,components=red_components('MID_car','scarlet',by_name)
    floor=next(c for c in components if np.allclose(c.bounds,[[20.56,-15.5,13.2],[135.,15.5,15.]],atol=.025))
    base=closed_component(floor);trimmed=base-hip_floor_cut(combined)
    assert len(trimmed.decompose())==1 and trimmed.volume()>base.volume()*.8
    p=meshes/'red_C_undertray.stl';atomic_export(replace_stock_component(RED/entry['mesh'],floor,trimmed),p)
    data['replacements']['r_'+entry['name']]=str(p)
    data['hip']={'moving_group':'r_JOINT_front_fold','bearing_in_red_MID_local_mm':[20.5,0,44.],
                 'original_internal_floor_mm':floor.bounds.tolist(),'floor_original_mm3':base.volume(),
                 'retained_floor_mm3':trimmed.volume(),'floor_webs_connected':len(trimmed.decompose()),
                 'fork_root':'shared cut faces on two native C moving roof ribs',
                 'world_z_fork_cheeks_mm':RED_DZ+28.5-31.1,'world_z_centre_tab_mm':RED_DZ+28.5-36.25,
                 'world_z_knee_axis_mm':172.5*1.16-UPPER_PIVOT,
                 'design_evidence':'bg_x1 shows fork, central recessed bored insert and central end tab. Red B/C sequence locates the assembly on the shared fold. Internal accommodation reconstructed from native stock and its motion.'}

if __name__=='__main__':build_fit()

