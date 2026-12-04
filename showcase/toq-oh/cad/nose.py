"""Curved cab shell, recessed wraparound glazing and end-face tooling."""
from math import hypot, sqrt
from build123d import Axis, Edge, Face, Plane, Solid, Wire
from cad import params
from cad.relief import L, W, finish, groove, outline, slab
from cad.util import box, fbox, prism_xy, prism_yz

# Stations on the longitudinal generator, per section 3.4.
STATIONS=[(.5,17),(1,25),(2,31),(3.5,35),(5.5,37.5),(9,39.5),
          (14,40.6),(20,41.2),(25,41.6)]


def silhouette(inset):
    end=params.CARS["nose"][1]
    stations=[*STATIONS,(end,params.roof_top("nose")),(end+1,params.roof_top("nose"))]
    points=[]
    for i,(x,z) in enumerate(stations):
        before=stations[max(0,i-1)]
        after=stations[min(i+1,len(stations)-1)]
        dx,dz=(0,1) if i==0 else (after[0]-before[0],after[1]-before[1])
        length=hypot(dx,dz)
        points.append((x+inset*dz/length,-22,z-inset*dx/length))
    spline=Edge.make_spline(points,tangents=[(0,0,1),(1,0,0)])
    start=(points[0][0],-22,L["sill_bottom"])
    finish=(points[-1][0],-22,L["sill_bottom"])
    wire=Wire([Edge.make_line(start,points[0]),spline,Edge.make_line(points[-1],finish),
               Edge.make_line(finish,start)])
    return Solid.extrude(Face(wire),(0,44,0))


def cab_plan():
    a=STATIONS[0][0]
    b=params.CARS["nose"][1]+1
    half=W["body_colour"]
    r=4.5
    z=L["sill_bottom"]-1
    corners=[(a,-half+r,z),(a,half-r,z),(a+r,half,z),(b,half,z),(b,-half,z),(a+r,-half,z)]
    p,q,u,v,w,k=corners
    edges=[Edge.make_line(p,q),Edge.make_three_point_arc(q,(a+r-r/sqrt(2),half-r+r/sqrt(2),z),u),
           Edge.make_line(u,v),Edge.make_line(v,w),Edge.make_line(w,k),
           Edge.make_three_point_arc(k,(a+r-r/sqrt(2),-half+r-r/sqrt(2),z),p)]
    return Solid.extrude(Face(Wire(edges)),(0,0,44))


def build_shell(envelope):
    shell=envelope & silhouette(0) & cab_plan()
    # Blend the actual silhouette/crown intersection and longitudinal flank junctions.
    joins=[e for e in shell.edges() if e.bounding_box().min.X<15
           and e.bounding_box().max.Z>26 and e.bounding_box().size.Z>1
           and e.bounding_box().min.Z>16 and e.length>1.5]
    return finish(shell,joins,.7,"nose curved shell junctions")


def glazing(shell, envelope):
    front=params.feature("windscreen_front")
    roof=params.feature("windscreen_roof")
    if front["mode"]=="wraparound":
        # Cross-fade the two measured outlines on the rolling front shoulder.
        # The side cheeks open gradually above the straight-sided front glass.
        pts=front["poly"]
        yz=[(-19,46),(-19,41),(-abs(pts[0][0]),34),*map(tuple,pts[1:-1]),
            (abs(pts[-1][0]),34),(19,41),(19,46)]
        limit=prism_yz(yz,-2,25)
        plan=roof["poly"]
        start=abs(pts[0][0])
        xy=[(-2,-start),(1,-start),*map(tuple,plan[1:-1]),(1,start),(-2,start)]
        mask=limit & prism_xy(xy,16,48)
    elif front["mode"]=="panes":
        front_pane=prism_yz(list(map(tuple,front["poly"])),-2,front["depth"])
        roof_pane=prism_xy(list(map(tuple,roof["poly"])),34,48)
        mask=front_pane.fuse(roof_pane)
    else:
        raise ValueError(f"Unknown windscreen mode {front['mode']!r}")
    def inner(d):
        return silhouette(d) & envelope.translate((0,0,-d))
    inside=inner(1.15)
    relief=(shell & mask)-inside
    visor=(relief & inner(.15))
    params.applied(front["id"])
    params.applied(roof["id"])
    return relief,visor


def fittings(shell,envelope):
    tools=[]
    extras={"body":[],"black":[],"lamp":[],"glass":[]}
    glass_cut,glass=glazing(shell,envelope)
    tools.append(glass_cut)
    extras["glass"].append(glass)
    lamps=(f for f in params.features("nose","front","recess") if f.get("mat")=="lamp")
    for lamp in sorted(lamps,key=lambda f:f["id"]):       # one pocket per lens cell; the bars between cells stay
        mask=slab(outline(lamp),Plane.YZ,-2,8)
        floor=shell.translate((-lamp["h"],0,0))
        pocket=(shell & mask)-floor
        tools.append(pocket)
        lens=pocket & shell.translate((-lamp["h"]-.3,0,0))
        extras["lamp"].append(lens)
        params.applied(lamp["id"])
    strips=(f for f in params.features("nose","front","raised") if f["mat"]=="body")
    for lip in sorted(strips,key=lambda f:f["id"]):
        mask=slab(outline(lip),Plane.YZ,0,6)
        # Raised strip follows the small plan radius at either end.
        mould=shell.translate((-lip["h"],0,0)) & mask
        extras["body"].append(mould-shell.translate((.02,0,0)))
        params.applied(lip["id"])
    for f in params.features("nose","front","groove"):
        if "rect" in f:
            a,b,c,d=f["rect"]
            path=[(a,c),(a,d),(b,d),(b,c),(a,c)]
        else:
            path=f["path"]
        # Lens-level region is near vertical. Interpolate its very small X setback.
        def project(y,z,h):
            return (STATIONS[0][0]+max(0,z-17)**2*.0075-h,y,z)
        tools+=groove(path,f["w"],-f["h"],project)
        params.applied(f["id"])
    bumper=params.feature("bumper")
    y0,y1,z0,z1=bumper["rect"]
    bumper_solid=fbox(0,5.2,y0,y1,z0,z1,bumper["r"])
    # A continuous sunken mould line around the four sides.
    strip=box(-1,6.2,y0-1,y1+1,6.9,7.5)
    strip-=fbox(.28,4.92,y0+.28,y1-.28,5,9,.65)
    bumper_solid-=strip
    tools.append(bumper_solid)
    extras["black"].append(bumper_solid)
    params.applied(bumper["id"])
    panel=params.feature("nose_roof_panel")
    tools.extend(roof_engraving(shell,panel))
    seam=params.feature("roof_seam")
    tools.extend(roof_engraving(shell,seam))
    return tools,extras


def roof_engraving(shell,f):
    """Project both shoulders and the valley of the V onto the cab's double curve."""
    from math import ceil
    from functools import lru_cache
    @lru_cache(maxsize=None)
    def height(x,y):
        x=min(x,params.CARS["nose"][1]-.301)
        hits=shell.find_intersection_points(Axis((x,y,60),(0,0,-1)))
        return max(p.Z for p,_ in hits)

    def wire(x,y,nx,ny):
        dx,dy=f["w"]*nx/2,f["w"]*ny/2
        left=height(x+dx,y+dy)
        right=height(x-dx,y-dy)
        return Wire.make_polygon([(x+dx,y+dy,left+.25),(x+dx,y+dy,left),
                                  (x,y,height(x,y)+f["h"]),(x-dx,y-dy,right),
                                  (x-dx,y-dy,right+.25)],close=True)
    tools=[]
    if "rect" in f:
        for edge in outline(f).outer_wire().order_edges():
            count=max(2,ceil(edge.length/(.6 if edge.geom_type.name=="CIRCLE" else 1.75)))
            wires=[]
            for i in range(count+1):
                p=edge.position_at(i/count)
                tangent=edge.tangent_at(i/count)
                wires.append(wire(p.X,p.Y,-tangent.Y,tangent.X))
            tools.append(Solid.make_loft(wires,ruled=True))
    else:
        (a,y),(b,_)=f["path"]
        b=min(b,params.CARS["nose"][1])
        count=ceil((b-a)/1.5)
        tools.append(Solid.make_loft([wire(a+(b-a)*i/count,y,0,1) for i in range(count+1)],ruled=True))
    params.applied(f["id"])
    return tools
