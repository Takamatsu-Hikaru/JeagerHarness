"""Split sleeve around the transverse docking journal, with concentric telescoping leaves."""
import math
import bpy
import bmesh
from mathutils import Vector

def sector(ctx, group, name, stations, start, end, mat, centre=(620,344,62), slope=-.13):
    # x is an absolute film abscissa. theta 0 is the top land, pi/2 the near face.
    p0=ctx.point(group,*centre)
    longitudinal=ctx.point(group,centre[0]+1,centre[1]+slope,centre[2])-p0
    pitch=ctx.point(group,centre[0],centre[1]-1,centre[2])-p0
    up=(pitch - longitudinal.normalized()*pitch.dot(longitudinal.normalized())).normalized()
    k=longitudinal.length/(1+slope*slope)**.5
    radians=[math.radians(start+(end-start)*i/36) for i in range(37)]
    # Each axial station specifies outside/inside radii. The section remains hollow.
    verts=[]
    for x,ro,ri in stations:
        pos=p0+(x-centre[0])*longitudinal
        for radius in (ro,ri):
            for z in radians:
                verts.append(pos+radius*k*(up*math.cos(z)-Vector((0,1,0))*math.sin(z)))
    faces=[]
    n=len(radians)
    for j in range(len(stations)-1):
        base=j*2*n
        for i in range(n-1):
            for s in (0,n):
                a=base+s+i
                faces.append((a,a+1,a+2*n+1,a+2*n))
        for i in (0,n-1):
            a=base+i
            faces.append((a,a+n,a+3*n,a+2*n))
    for base in (0,(len(stations)-1)*2*n):
        for i in range(n-1):
            a=base+i
            faces.append((a,a+1,a+1+n,a+n))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    bm=bmesh.new(); bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh); bm.free()
    for f in mesh.polygons:
        f.use_smooth=True
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent=ctx.groups[group]
    mesh.materials.append(mat)
    bevel=ob.modifiers.new("Eased tooling edges","BEVEL")
    bevel.width=.003; bevel.segments=3; bevel.harden_normals=True
    ob.modifiers.new("Turned normals","WEIGHTED_NORMAL")
    return ob

def add_journal(ctx):
    # Open underneath for the working crosspin. Two bearing lands remain visible
    # on either side of the seam when it is between the socket ribs.
    profile=ctx.lines["key.journal"]["pts"]
    left,right=min(x for x,y in profile),max(x for x,y in profile)
    centre=(left,331,61); m=ctx.mat
    sector(ctx,"key","Inset jaw journal",[(left,30,23),(left+5,35,23),(699,36,25),
           (705,39,26),(right,37,25)],-70,100,m["brass"],centre,-.24)
    sector(ctx,"key","Journal nose split collar",[(699,38,34),(702,40,34),(right+4,39,35)],-68,132,m["pin"],centre,-.24)
    sector(ctx,"key","Journal thrust ring",[(left,32,27),(left+3,35,29)],-70,127,m["steel"],centre,-.24)

def socket_castings(ctx):
    m=ctx.mat
    import json
    from pathlib import Path
    trace=json.loads((Path(__file__).resolve().parents[2]/"shots/x04_clamp/LINES.json").read_text())["frames"]["296"]["lines"]
    body=trace["socket.body"]["pts"]
    left=min(p[0] for p in body)
    # Tapering receiver basket, open across its top and at its outboard end.
    sector(ctx,"socket","Receiver mounting boss",[(left-4,27,18),(left+4,32,18),(620,34,21),
            (628,33,23)],-177,177,m["pin"])
    sector(ctx,"socket","Fixed outer socket rim",[(616,47,40),(619,50,40),(624,49,40)],
            -170,142,m["steel"])
    for i in range(7):
        pts=trace["socket.rib"+str(i)]["pts"] if "socket.rib"+str(i) in trace else [(629,289),(631,288)]
        x,top=pts[1]; r=344-.13*(x-620)-top
        # Upright comb fingers show over the sky while the dropping fork is clear.
        w=5.4-.31*i
        sector(ctx,"socket","Receiver comb finger "+str(i),[(x-w,r-2,r-10),(x-w+1,r,r-10),
               (x+w-1,r,r-10),(x+w,r-2,r-10)],-173,9,m["pin"])
    throat=trace["socket.throat"]["pts"]
    ctx.plate("socket","Raised far guide",throat,83,92,m["steel"],1.8)
    ctx.plate("socket","Socket toe runner",[(621,372),(650,376),(679,382),(710,382),(722,377),
              (728,379),(730,387),(712,391),(674,394),(630,396),(620,391)],51,91,m["iron"],3)
    for x,y in [(713,340),(715,382)]:
        ctx.cyl("socket","Guide ear", (x-7,y,66),(x+12,y-2,66),6,m["pin"],1.3)
    cross=trace["socket.crosspin"]["pts"]
    ctx.plate("socket","Crosspin retaining cheek",cross,24,39,m["iron"],4)
    ctx.cyl("socket","Working crosspin",(673,353,22),(673,353,102),10,m["steel"],1.1)
    ctx.cyl("socket","Rounded pin end",(673,353,19),(673,353,25),12,m["pin"],2.4)
    # Four nested leaves uncover the mouth before landing. Their stepped travel
    # closes over the journal, with a short final turn tracking the film's highlight.
    end=max(x for x,y in ctx.lines["socket.lock_hood"]["pts"])
    for i in range(4):
        x=620+(end-620)*i/4
        w=(end-620)/4+3
        r=48-i*.8
        sector(ctx,"lock"+str(i),"Rotary locking sleeve "+str(i),
               [(x,r-.8,r-3.5),(x+1.4,r,r-3.5),(x+w-1.1,r,r-3.5),(x+w,r-.6,r-3.5)],
               -25,161,m["collar"])
        if i in (0,3):
            sector(ctx,"lock"+str(i),"Sleeve drive dog "+str(i),[(x+2,r+2,r-1),(x+w-2,r+3,r-1)],
                   -25,1,m["pin"])

