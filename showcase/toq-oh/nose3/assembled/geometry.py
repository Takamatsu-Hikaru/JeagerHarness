"""The F mould in final train coordinates. u runs from the door seam towards the toe."""
import numpy as np
from scipy.interpolate import CubicHermiteSpline
import manifold3d as md

M = md.Manifold
CS = md.CrossSection
PIN = np.array([26.0188, 0., 22.4924])
LENGTH = 68.5

def ease(a,b,x):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)

def profile(knots):
    xs,ys,slopes=zip(*knots)
    spline=CubicHermiteSpline(xs,ys,slopes)
    return lambda x:float(spline(np.clip(x,xs[0],xs[-1])))

# Side construction curves follow the roof, the lower deck and the return on the sole.
roof=profile([(-.24,40.,0),(.19,40.9,0),(.40,37.4,-30),(.64,25.2,-56),(.705,21.1,-62),(.753,18.47,-39),(.81,15.9,-34)])
deck=profile([(-.24,30.35,0),(.24,30.45,-2),(.40,27.7,-25),(.56,22.9,-28),(.72,18.,-17),(.90,14.8,-20),(.97,13.1,-34),(1.,10.65,-100)])
sill=profile([(-.24,16.15,0),(.24,16.4,0),(.69,15.,-6),(.90,12.1,-19),(1.,8.55,-28)])
shoulder_foot=profile([(-.24,20.25,0),(.28,20.3,-1),(.54,19.3,-6),(.71,16.95,-12),(.89,13.85,-19),(1.,9.25,-44)])
cheek_fold=profile([(-.24,34.9,0),(.24,34.95,-1),(.33,34.05,-17),(.49,29.15,-32),(.62,24.55,-39),(.71,20.4,-44),(.79,16.4,-37),(.82,15.4,-30)])
sole=profile([(-.24,5.2,0),(.22,5.1,0),(.52,5.35,2),(.75,5.9,4),(.92,6.75,4),(1.,7.65,15)])

def width(u):
    nose=np.clip((u-.79)/.21,0,1)
    return 19.47-.53*ease(.30,.69,u)-1.35*ease(.62,.93,u)-4.8*nose**2.6

def shoulder_run(u):
    return .06+3.72*ease(.255,.725,u)+1.45*ease(.70,.90,u)

def abscissa(u,y):
    v=min(abs(y)/width(u),1.)
    # The rounded plan bow returns towards the two flanks; the rear stays square.
    return 40.25-LENGTH*u+3.8*ease(.79,1.,u)*(1-np.sqrt(max(0.,1-.94*v*v)))

def beam_x(u,y):
    # The windshield and lamp bands sweep gently back around each cheek.
    return abscissa(u,y)+5.6*ease(.26,.47,u)*min(abs(y)/15.,1.3)**2.15

def face_width(u):
    return width(u)-shoulder_run(u)-.12

def crown_half(u):
    return face_width(u)-(3.15-1.90*ease(.34,.69,u))

def upper_point(u,v):
    y=crown_half(u)*v
    x=beam_x(u,y)
    station=(40.25-x)/LENGTH
    z=roof(station)-(.44+.42*ease(.28,.65,station))*(y/crown_half(station))**2
    return [x,y,z]

def upper_surface(u,y):
    return upper_point(u,y/crown_half(u))

def grid(n,a,b): return np.linspace(a,b,n+1)

def cross_xz(coords,lo,hi):
    """A side-drawn closed profile swept across the body."""
    points=np.asarray(coords,float)
    if np.sum(points[:,0]*np.roll(points[:,1],-1)-points[:,1]*np.roll(points[:,0],-1))<0:
        points=points[::-1].copy()
    return CS([points]).extrude(hi-lo).rotate((90,0,0)).translate((0,hi,0))

def box(lo,hi):
    return M.cube(np.subtract(hi,lo)).translate(lo)

def cylinder_y(x,z,r,lo,hi):
    return M.cylinder(hi-lo,r,r,64).rotate((90,0,0)).translate((x,hi,z))

def closed_mesh(verts,faces,ids=None):
    v=np.asarray(verts,dtype=np.float32)
    f=np.asarray(faces,dtype=np.uint32)
    value=np.einsum('ij,ij->i',v[f[:,0]],np.cross(v[f[:,1]],v[f[:,2]])).sum()
    if value<0:f=f[:,[0,2,1]].copy()
    attrs={} if ids is None else {"face_id":np.asarray(ids,dtype=np.uint32)}
    obj=M(md.Mesh(v,np.ascontiguousarray(f),**attrs))
    if obj.status()!=md.Error.NoError:raise ValueError(str(obj.status()))
    return obj

def skin(rows,side_material=None,tip_surface=None,paired=False):
    """Retain the panel edges and close a swept end along its actual transverse bow."""
    n=len(rows[0]); verts=list(np.asarray(rows).reshape(-1,3)); faces=[];ids=[]
    for i in range(len(rows)-1):
        for j in range(n):
            a=i*n+j;b=i*n+(j+1)%n;c=b+n;e=a+n
            faces.extend([(a,b,c),(a,c,e)])
            if side_material:ids.extend([side_material(j)]*2)
    for i,flip in [(0,True),(len(rows)-1,False)]:
        if paired:
            for j in range(n//2-1):
                a=i*n+j;b=a+1;c=i*n+n-2-j;d=c+1
                cap=[(a,b,c),(a,c,d)]
                faces.extend([tri[::-1] if flip else tri for tri in cap])
            continue
        if i and tip_surface:
            # Same lateral stations as the top and bottom skins throughout the return.
            # An end fan here makes a deep V because side stations lie further aft.
            rim=np.asarray(rows[i]);center=rim.mean(axis=0);last=i*n
            for t in [.77,.52,.27,.06]:
                ring=center+(rim-center)*t
                for v in ring:v[0]=tip_surface(v[1])-.31*(1-t*t)
                start=len(verts);verts.extend(ring)
                for j in range(n):
                    k=(j+1)%n;faces.extend([(last+j,last+k,start+k),(last+j,start+k,start+j)])
                    if side_material:ids.extend([side_material(j)]*2)
                last=start
            center[0]=tip_surface(center[1])-.31;mid=len(verts);verts.append(center)
            for j in range(n):
                faces.append((last+j,last+(j+1)%n,mid))
                if side_material:ids.append(side_material(j))
            continue
        mid=len(verts);verts.append(np.mean(rows[i],axis=0))
        for j in range(n):
            a=i*n+j;b=i*n+(j+1)%n
            faces.append((mid,b,a) if flip else (mid,a,b))
            if side_material:ids.append(side_material(j))
    return closed_mesh(verts,faces,ids if side_material else None)

def bez(a,b,c,d,t):
    a,b,c,d=map(np.asarray,(a,b,c,d))
    return (1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d

def lower_row(u,black=False):
    w=width(u);run=shoulder_run(u); dz=deck(u);edge=shoulder_foot(u);h=sill(u)
    if black:
        # Separate sole casting, with a round toe lip and vertical skirt.
        yz=[(y,h-.06) for y in grid(28,-w+.36,w-.36)]
        yz.extend([(w-.06,h-.25),(w,sole(u)+.60)])
        yz.extend((y,sole(u)) for y in grid(28,w-.62,-w+.62))
        yz.extend([(-w,sole(u)+.60),(-w+.06,h-.25)])
    else:
        # The deck rounds into a shoulder which starts at zero projected width beside the doors.
        # Its two boundaries stay distinct: the wall fold below and the upper cowl landing above.
        # Silver follows a diagonal tooling boundary, climbing from the sill into the shoulder.
        wall_fill=.045+.95*ease(.37,.64,u)
        half=[(w-.14,h+.03),(w-.14*(1-wall_fill),h+.03+(edge-h-.03)*wall_fill),(w,edge)]
        cut=.015+.97*ease(.55,.72,u)
        for t in [*grid(6,0,cut)[1:],*grid(6,cut,1)[1:]]:
            half.append(bez((w,edge),(w-.09*run,edge+.32*(dz-edge)),
                            (w-.65*run,edge+.92*(dz-edge)),(w-run,dz),t))
        for t in grid(12,0,1)[1:]:
            half.append(((w-run)*(1-t),dz+.48*(1-(1-t)**2)))
        yz=list(half)+[(-y,z) for y,z in reversed(half[:-1])]
        yz.extend((y,h+.03) for y in grid(28,-w+.14,w-.14)[1:-1])
    return [[abscissa(u,y),y,z] for y,z in yz]

def cowl_row(u):
    w=face_width(u);cw=crown_half(u);z=roof(u);h=min(deck(u)-1.12,z-2.1)
    fall=.44+.42*ease(.28,.65,u);top=z-fall
    # The lower cheek goes from the proud grey lip to the door-header line.
    # The upper flank rolls towards the window. The small convex bevel preserves
    # a change of tangent visible in grazing light across that green-on-green fold.
    knee=min(top-.42,max(h+.50,cheek_fold(u)))
    ky=w-.16-.17*ease(.29,.63,u)
    half=[(w+.05,h),(w+.02,h+.18*(knee-h)),(ky+.035,knee-.14),(ky,knee),(ky-.12,knee+.14)]
    for t in grid(16,0,1)[1:]:
        half.append(bez((ky-.12,knee+.14),(ky-.43*(ky-cw),knee+.50*(top-knee)),
                        (cw+.52*(ky-cw),top-.09*(top-knee)),(cw,top),t))
    for t in grid(16,0,1)[1:]:
        half.append((cw*(1-t),z-fall*(1-t)**2))
    yz=half+[(-y,z) for y,z in reversed(half[:-1])]
    return [[abscissa(u,y),y,z] for y,z in yz]

def aft_limit():
    # End profile follows the return at the white stripe, then the seam tangent into the roof.
    pts=[(-45,-4),(52.0,-4),(52.0,18.5),(44.0,21.4)]
    pts+=list(bez((44.,21.4),(43.,30.7),(35.6,40.75),(26.,40.96),t) for t in grid(48,0,1)[1:])
    pts.extend([(25.,55.),(-45.,55.)])
    return cross_xz(pts,-25,25)

def window_surface(u,v):
    # The rear rail lies across the tips of the U opening. This is a line in space,
    # so it stays nearly straight under both top and frontal projection.
    t=(u-.452)/(.580-.452)
    rear=np.array((9.60+.06*v*v,15.05*v,34.82+.04*v*v))
    front=np.array(upper_point(.580+.040*(1-abs(v)**2),v))
    p=rear+(front-rear)*t
    p[2]+=.27*np.sin(np.pi*t)*(1-.35*v*v)
    return p

def face_plate(u0,u1,v0,v1,height,depth=.35,corner=0.,windshield=False,end_wall=False):
    rows=[]
    for u in grid(14,u0,u1):
        face=[]; underside=[]
        for v in grid(30,v0,v1):
            a=(u-u0)/(u1-u0);b=(v-v0)/(v1-v0)
            inset=corner*(1-np.sqrt(max(0.,1-(max(0.,abs(2*a-1)-.63)/.37)**2)))
            vv=v+inset*(1-2*b)
            station=u+.040*(1-abs(vv)**2)*ease(.443,.57,u)*(1-ease(.69,.73,u))
            # The lamps follow a shallower bow than the window above (700, n13).
            # The outer ends sit further forwards on the cheeks, at a lower height.
            station+=.034*abs(vv)**2*ease(.581,.625,u)*(1-ease(.698,.735,u))
            if end_wall:
                # The two shallow windows retain a short upright at their outer stop.
                u_draw=u+(.0045*a-.0040*(1-a))*ease(.70,.93,abs(vv))
            else:u_draw=u
            x,y,z=window_surface(u_draw,vv) if windshield else upper_point(station,vv)
            face.append([x,y,z+height(a,b,v)])
            underside.append([x,y,z-depth])
        rows.append(face+list(reversed(underside)))
    return skin(rows,paired=True)

def rounded_rect(x0,z0,x1,z1,r):
    pts=[]
    for x,z,a in [(x1-r,z1-r,0),(x0+r,z1-r,90),(x0+r,z0+r,180),(x1-r,z0+r,270)]:
        for t in np.radians(grid(7,a,a+90)):
            pts.append((x+r*np.cos(t),z+r*np.sin(t)))
    return pts
