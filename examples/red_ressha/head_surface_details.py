"""Conforming cast details and faceted crown, in the native head coordinate frame."""
import math
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from geometry import mesh,profile,box,boolean_cut

def surface_sampler(obj):
    bpy.context.view_layer.update()
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());data=ev.to_mesh()
    tree=BVHTree.FromPolygons([v.co.copy() for v in data.vertices],[list(p.vertices) for p in data.polygons]);ev.to_mesh_clear()
    def sample(x,z):
        hit=tree.ray_cast(Vector((x,-50,z)),Vector((0,1,0)),100)[0]
        if hit is None:raise ValueError(f'No helmet support at {x}, {z}')
        return hit.y
    return sample

def conform_profile(name,points,front,back,material,parent,surface,bevel=.12):
    obj=profile(name,points,0,1,material,parent,bevel=0)
    for v in obj.data.vertices:
        v.co.y=surface(v.co.x,v.co.z)+(back if v.co.y>.5 else -front)
    if bevel:
        mod=obj.modifiers.new('cast edge chamfers','BEVEL');mod.width=bevel;mod.segments=3
    return obj

def crown_details(root,helmet):
    sy=surface_sampler(helmet)
    # Faceted band: wide swept terminal wings and an inner return, not a tube.
    sections=[(0,34.1,35.5),(4.8,33.9,35.7),(9.3,33.8,36.3),(11,32.0,35.9),(12.5,30.9,33.9),(13.8,32.0,32.2)]
    sections=[(-x,lo,hi) for x,lo,hi in reversed(sections[1:])]+sections
    verts=[];faces=[]
    for x,lo,hi in sections:
        front=-9.0+3.4*(abs(x)/13.8)**1.7
        verts.extend([(x*.90,front,lo),(x*.90,front,hi),(x*.90,front+2.8,lo),(x*.90,front+2.8,hi)])
    for j in range(len(sections)-1):
        k=j*4
        faces.extend([(k,k+4,k+5,k+1),(k+2,k+3,k+7,k+6),
                      (k,k+2,k+6,k+4),(k+1,k+5,k+7,k+3)])
    faces.extend([(0,1,3,2),tuple(4*(len(sections)-1)+i for i in (0,2,3,1))])
    crown=mesh('silver crown edge',verts,faces,'silver_paint',root)
    mod=crown.modifiers.new('broad crown bevel planes','BEVEL');mod.width=.26;mod.segments=2
    # Shallow actual grooves across the cast bar. The end wings have diagonal inlays.
    for sign in (-1,1):
        for j in range(5):
            x=sign*(3.1+j*1.2);cy=-9.0+3.4*(abs(x)/12.42)**1.7
            cutter=box('crown channel cutter',(x,cy-.05,35.0),(.23,.42,3.6),None,root,.07)
            boolean_cut(crown,cutter)
        end=[(sign*9.32,34.8),(sign*9.95,34.7),(sign*11.3,32.45),(sign*11.02,32.1)]
        cutter=profile('crown terminal inset cutter',end,0,1,None,root,bevel=0)
        for v in cutter.data.vertices:
            v.co.y=-9.0+3.4*(abs(v.co.x)/12.42)**1.7+(-.3 if v.co.y<.5 else .24)
        boolean_cut(crown,cutter)
    crown['construction']='polygonal wing band with real cut grooves and diagonal terminal insets'

    # Stepped centre crest, with the foot inserted into the badge opening boundary.
    pts=[(-1.55,29.55),(1.55,29.55),(1.8,30.15),(1.75,35.85),(1.25,36.45),
         (-1.25,36.45),(-1.75,35.85),(-1.8,30.15)]
    crest=profile('forehead silver crest',pts,-10.75,-7.45,'silver_paint',root,bevel=.23)
    cut=profile('crest recessed panel cutter',[(-1.13,30.55),(1.13,30.55),(1.1,35.5),(-1.1,35.5)],
                -11.1,-10.52,None,root,bevel=.10)
    boolean_cut(crest,cut)
    crest['construction']='bevelled crest, inset central panel, buried lower and rear mounting faces'

    for sign in (-1,1):
        points=[(sign*8.3,30),(sign*9.8,31.9),(sign*11,30.3),(sign*9.5,28.9)]
        corner=conform_profile(f'helmet raised corner {sign}',points,.55,.22,'scarlet',root,sy,.16)
        cx,cz=sign*9.65,30.4
        inner=[(cx+(x-cx)*.43,cz+(z-cz)*.43) for x,z in points]
        cutter=conform_profile('corner inset cutter',inner,.9,-.12,None,root,sy,0)
        boolean_cut(corner,cutter)
        corner['mount']='underside follows measured helmet surface and overlaps it by 0.22 mm'
        # Domed moulded bumps. Their buried bases follow the helmet curvature.
        cx=sign*10.5;cz=24;radius=.55;verts=[];faces=[];n=32
        for j in range(9):
            t=j/8*math.pi/2
            rr=radius*math.sin(t)
            for i in range(n):
                a=2*math.pi*i/n;x=cx+rr*math.cos(a);z=cz+rr*math.sin(a)
                verts.append((x,sy(x,z)-radius*math.cos(t)+.10,z))
        for j in range(8):
            for i in range(n):faces.append((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i))
        faces.append(tuple(reversed(range(8*n,9*n))))
        rivet=mesh(f'helmet front rivet {sign}',verts,faces,'scarlet',root,smooth=True)
        rivet['mount']='dome with base buried 0.10 mm in actual evaluated crown surface'

def conform_eyes_to_visor(visor,eyes):
    bpy.context.view_layer.update()
    ev=visor.evaluated_get(bpy.context.evaluated_depsgraph_get());data=ev.to_mesh()
    tree=BVHTree.FromPolygons([v.co.copy() for v in data.vertices],[list(p.vertices) for p in data.polygons]);ev.to_mesh_clear()
    for obj in eyes:
        bpy.context.view_layer.objects.active=obj
        for mod in list(obj.modifiers):bpy.ops.object.modifier_apply(modifier=mod.name)
        for vertex in obj.data.vertices:
            p=vertex.co;hit=tree.ray_cast(Vector((p.x,0,p.z)),Vector((0,-1,0)),50)[0]
            if hit is None:raise ValueError(f'Eye extends beyond visor: {tuple(p)}')
            p.y=hit.y+.60+(p.y+12.03)
        obj['optical_clearance']='conformed behind evaluated curved goggle inner surface; 0.60 mm front gap'
