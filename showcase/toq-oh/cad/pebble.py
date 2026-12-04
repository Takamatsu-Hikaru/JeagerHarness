"""Deterministic mould grain, trimmed against the actual machined pad faces."""
from math import cos, floor, pi, sin, sqrt
from zlib import crc32
import numpy as np
from scipy.spatial import Delaunay, cKDTree
import trimesh

GRID = .125
SPACING = .52


def pad_distance(f,x,y):
    """Positive distance inside the original rounded rectangle or convex cab pad."""
    if "rect" in f:
        a,b,c,d=f["rect"]
        r=f["r"]
        u=abs(x-(a+b)/2)-(b-a)/2+r
        v=abs(y-(c+d)/2)-(d-c)/2+r
        return r-np.hypot(np.maximum(u,0),np.maximum(v,0))-np.minimum(np.maximum(u,v),0)
    poly=np.asarray(f["poly"])
    area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,np.roll(poly,-1,axis=0)))
    return np.minimum.reduce([np.sign(area)*((b[0]-a[0])*(y-a[1])-(b[1]-a[1])*(x-a[0]))/np.linalg.norm(b-a)
                              for a,b in zip(poly,np.roll(poly,-1,axis=0))])


def samples(f):
    rng=np.random.default_rng(crc32(f["id"].encode("utf8")))
    if "rect" in f:
        a,b,c,d=f["rect"]
    else:
        coords=np.asarray(f["poly"])
        (a,c),(b,d)=coords.min(axis=0),coords.max(axis=0)
    cell=SPACING/sqrt(2)
    buckets={}
    points=[]
    active=[]
    def key(x,y):
        return floor((x-a)/cell),floor((y-c)/cell)
    def add(x,y):
        buckets[key(x,y)]=(x,y)
        active.append(len(points))
        points.append((x,y))
    while not points:
        x,y=rng.uniform(a,b),rng.uniform(c,d)
        if pad_distance(f,x,y)>=.25:
            add(x,y)
    while active:
        i=int(rng.integers(len(active)))
        px,py=points[active[i]]
        for _ in range(30):
            angle=rng.uniform(0,2*pi)
            radius=SPACING*sqrt(rng.uniform(1,4))
            x,y=px+cos(angle)*radius,py+sin(angle)*radius
            if not (a<x<b and c<y<d and pad_distance(f,x,y)>=.25):
                continue
            ix,iy=key(x,y)
            near=(buckets.get((j,k)) for j in range(ix-2,ix+3) for k in range(iy-2,iy+3))
            if all(q is None or (q[0]-x)**2+(q[1]-y)**2>=SPACING**2 for q in near):
                add(x,y)
                break
        else:
            active.pop(i)
    return np.asarray(points),rng.uniform(.27,.40,len(points)),rng.uniform(.10,.17,len(points))


def boundary_edges(tri):
    edges=np.vstack([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]])
    _,idx,counts=np.unique(np.sort(edges,axis=1),axis=0,return_index=True,return_counts=True)
    return edges[idx[counts==1]]


def inside(points,segments):
    x,y=points.T
    mask=np.zeros(len(x),dtype=bool)
    for (a,b),(c,d) in segments:
        if abs(b-d)>1e-10:
            mask ^= ((b>y)!=(d>y)) & (x < (c-a)*(y-b)/(d-b)+a)
    return mask


def triangulation(boundary,interior,segments):
    points=np.vstack((boundary,interior))
    faces=Delaunay(points).simplices
    triangles=points[faces]
    u,v=triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]
    area=u[:,0]*v[:,1]-u[:,1]*v[:,0]
    faces=faces[(area>1e-7*np.maximum(np.linalg.norm(u,axis=1),np.linalg.norm(v,axis=1))) & inside(triangles.mean(axis=1),segments)]
    return points,faces


def face_skin(face,side,height,f,grain):
    vertices,triangles=face.tessellate(.006,.10)
    points,indices=np.unique(np.round([(v.X,v.Z) for v in vertices],8),axis=0,return_inverse=True)
    segments=points[boundary_edges(indices[np.array(triangles)])]
    boundary=np.vstack([p+(q-p)*np.arange(n)[:,None]/n
                        for p,q in segments for n in [max(1,int(np.ceil(np.linalg.norm(q-p)/GRID)))]])
    # Use identical sampled edges for the dense upper face and sparse planar underside.
    boundary=np.unique(np.round(np.vstack((boundary,segments.reshape(-1,2))),8),axis=0)
    lo,hi=points.min(axis=0),points.max(axis=0)
    axes=[np.arange(np.ceil(a/GRID),np.floor(b/GRID)+1)*GRID for a,b in zip(lo,hi)]
    xx,yy=np.meshgrid(*axes)
    grid=np.column_stack((xx.ravel(),yy.ravel()))
    grid=grid[inside(grid,segments)]
    grid=grid[cKDTree(boundary).query(grid)[0]>.72*GRID]
    top,tri=triangulation(boundary,grid,segments)
    rim=boundary_edges(tri)
    bottom,base_tri=triangulation(boundary,grid[::23],segments)
    # Delaunay can choose a different chord near a narrow trimmed corner. A copy
    # of the top connectivity is an exact planar cap for that individual face.
    if not np.array_equal(np.unique(np.sort(rim,axis=1),axis=0),
                          np.unique(np.sort(boundary_edges(base_tri),axis=1),axis=0)):
        bottom,base_tri=top,tri
    centers,radii,amplitudes=grain
    dist,idx=cKDTree(centers).query(top,k=min(5,len(centers)))
    bumps=np.max(amplitudes[idx]*np.maximum(0,1-(dist/radii[idx])**2)**2,axis=1)
    bumps[pad_distance(f,*top.T)<.25]=0
    # Three microns of backing close the smooth border against the pad cap.
    vertices=np.vstack([np.column_stack((top[:,0],side*(height+.003+bumps),top[:,1])),
                        np.column_stack((bottom[:,0],np.full(len(bottom),side*height),bottom[:,1]))])
    n=len(top)
    i,j=rim.T
    facets=np.vstack((tri,base_tri[:,::-1]+n,np.column_stack((j,i,i+n)),np.column_stack((j,i+n,j+n))))
    if side>0:
        facets=facets[:,::-1]
    mesh=trimesh.Trimesh(vertices,facets,process=False)
    mesh.remove_unreferenced_vertices()
    if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0:
        raise ValueError(f"bad skin {f['id']}, closed={mesh.is_watertight}, winding={mesh.is_winding_consistent}, V={mesh.volume}, side={side}")
    return mesh


def skin(f,side,height,pad):
    grain=samples(f)
    faces=[face for face in pad.faces() if abs(face.center().Y-side*height)<1e-5
           and face.bounding_box().size.Y<1e-6 and face.area>1e-5]
    if not faces:
        raise ValueError(f"pad has no exposed cap: {f['id']}")
    return trimesh.util.concatenate([face_skin(face,side,height,f,grain) for face in faces])
