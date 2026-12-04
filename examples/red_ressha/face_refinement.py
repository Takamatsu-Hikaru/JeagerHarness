"""Reference-led lower-face control surface and a shared-edge blue surround.

Dimensions are head-local authoring millimetres. The original upper socket
above z=11.8 is a protected interface; nose, cheeks, lips and chin are editable.
"""
import math
import bpy
from geometry import mesh, MATS
from face_features import features, lip_planes


def linear_profile(t, rows):
    if t <= rows[0][0]:
        return rows[0][1]
    for (a, x), (b, y) in zip(rows, rows[1:]):
        if t <= b:
            return x + (y-x)*(t-a)/(b-a)
    return rows[-1][1]


def fair_profile(t, rows):
    """Monotone cubic between design sections, with no value overshoot."""
    if t<=rows[0][0]:return rows[0][1]
    slopes=[(b[1]-a[1])/(b[0]-a[0]) for a,b in zip(rows,rows[1:])]
    tangents=[slopes[0]]+[0 if a*b<=0 else 2*a*b/(a+b) for a,b in zip(slopes,slopes[1:])]+[slopes[-1]]
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        if t<=b[0]:
            h=b[0]-a[0];s=(t-a[0])/h
            return (2*s**3-3*s*s+1)*a[1]+(s**3-2*s*s+s)*h*tangents[i]+(-2*s**3+3*s*s)*b[1]+(s**3-s*s)*h*tangents[i+1]
    return rows[-1][1]


def eased_plane(t, rows, radius=.045):
    # Round only the junction of adjoining planes; retain their flat interiors.
    for i in range(1,len(rows)-1):
        c,v=rows[i];r=min(radius,(c-rows[i-1][0])*.45,(rows[i+1][0]-c)*.45)
        if c-r<t<c+r:
            a=linear_profile(c-r,rows);b=linear_profile(c+r,rows);s=(t-c+r)/(2*r)
            return (1-s)**2*a+2*s*(1-s)*v+s*s*b
    return linear_profile(t,rows)


def smoothstep(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)


def lower_point(u, z):
    width=fair_profile(z,[(1.7,3.35),(3.9,4.70),(5.2,5.50),(6.8,6.10),
                            (8.5,7.00),(10.1,7.8),(11.8,8.6),(16.,10.2)])
    # The chin's lower edge and the blue rim share this exact locus.
    lift=(.70+1.11*(1-abs(u)))*(1-smoothstep((z-1.7)/3.2))
    zz=z+lift
    x=u*width-.16*(1-smoothstep((z-5.2)/6.6))
    # A shallow central plane, diagonal cheek planes and a small edge return.
    # Return amplitude diminishes at the chin, preventing a rounded mask lip.
    center=fair_profile(zz,[(2.75,-11.30),(5.,-11.60),(7.6,-11.80),
                              (9.5,-11.65),(11.8,-11.20),(16.,-10.35)])
    edge_return=fair_profile(zz,[(2.75,.25),(5.,.70),(8.,1.60),(11.8,2.45)])
    planes=eased_plane(abs(u),[(0,0),(.24,.035),(.72,.46),(1,1)])
    nose,seam=features(x,zz)
    yy=center+edge_return*planes-nose+seam+lip_planes(x,zz)
    return x,yy,zz


def refine_face(root, face):
    if face.get('face_plane_revision'):
        raise RuntimeError('Refinement must start from the unmodified control surface')
    n=193;rows=321
    for j in range(rows):
        z=1.7+(16.-1.7)*j/(rows-1)
        weight=1-smoothstep((z-10.8)/1.0)
        for i in range(n):
            v=face.data.vertices[j*n+i]
            target=lower_point(-1+2*i/(n-1),z)
            if weight:
                v.co=tuple(a*(1-weight)+b*weight for a,b in zip(v.co,target))
    from face_reference_controls import pull_face_boundary,pull_blue_outer
    pull_face_boundary(face)
    perimeter=list(range(n))+[j*n+n-1 for j in range(1,rows)]+list(range((rows-1)*n+n-2,(rows-1)*n-1,-1))+[j*n for j in range(rows-2,0,-1)]
    for k,i in enumerate(perimeter):
        v=face.data.vertices[i].co
        face.data.vertices[rows*n+k].co=(v.x,-6.4,v.z)
    face.data.update()
    face['face_plane_revision']='reference-planes-v1'
    face['mouth_method']='coordinated asymmetric lip cross-section, shallow seam, tapered corners'
    # Delete only the previous independent rim and backing. The new closed
    # ribbon covers their visible region with a common silver/blue boundary.
    for name in ('blue chin frame','blue solid jaw backing'):
        old=next((o for o in root.children if o.name.split('.')[0]==name),None)
        if old:bpy.data.objects.remove(old,do_unlink=True)
    top_row=round((11.8-1.7)/(16.-1.7)*(rows-1))
    ids=[j*n for j in range(top_row,-1,-1)]+list(range(1,n))+[j*n+n-1 for j in range(1,top_row+1)]
    inner=[face.data.vertices[i].co.copy() for i in ids]
    outer=[]
    for k,p in enumerate(inner):
        is_bottom=top_row<=k<top_row+n
        if is_bottom:
            u=max(-1.,min(1.,(p.x+.16)/3.35))
            outer.append((p.x*1.14,p.y+.06, .76+.06*(1-abs(u))))
        else:
            t=smoothstep((p.z-2.40)/2.)
            width=fair_profile(p.z,[(2.40,.47),(5.,1.15),(8.5,1.35),(11.8,.85)])
            outer.append((p.x+math.copysign(width,p.x),p.y+.06,p.z-(1.64*(1-t)+.32*t)))
    outer=pull_blue_outer(inner,outer,top_row,n)
    # Wide painted/overmoulded band; minimal edge radius, no tubular perimeter.
    count=len(inner);verts=[]
    for k in range(7):
        t=k/6
        for a,b in zip(inner,outer):
            verts.append(tuple((1-t)*a[q]+t*b[q] for q in range(3)))
    front_count=len(verts)
    verts += [(x,y+.30,z) for x,y,z in verts]
    faces=[]
    for j in range(6):
        for i in range(count-1):
            q=(j*count+i,j*count+i+1,(j+1)*count+i+1,(j+1)*count+i)
            faces.extend([q,tuple(v+front_count for v in reversed(q))])
    border=list(range(count))+[j*count+count-1 for j in range(1,7)]+list(range(7*count-2,6*count-1,-1))+[j*count for j in range(5,0,-1)]
    for i,a in enumerate(border):
        b=border[(i+1)%len(border)];faces.append((a,b,b+front_count,a+front_count))
    band=mesh('blue chin frame',verts,faces,MATS['blue_trim'],root,smooth=True)
    band['shared_face_boundary_indices']=ids
    band['inner_edge_vertex_count']=count
    band['surface_relation']='Common coordinates with silver face border; closed 0.30 mm band'
    return face,band
