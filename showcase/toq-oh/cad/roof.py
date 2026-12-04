"""Crown engraving and the body-colour equipment above it."""
from math import ceil, radians, tan
from build123d import Plane, Solid
from cad import params
from cad.relief import crown, finish, groove, merge, outline, slab
from cad.util import box, prism_xz


SCREW_X = {"mid": 122.0, "rear": 141.5}     # screw windows of the pantograph bases, read off right_b


def engraved_crown(car):
    surface = crown(car)
    cuts=[]
    for f in params.features(car, "top","groove"):
        if "path" not in f or f["id"].startswith("ac_"):
            continue
        a,b=params.CARS[car]
        path=[(min(b,max(a,x)),y) for x,y in f["path"]]
        def subdivisions(x,y,u,v):
            n=max(1,ceil(abs(y-v)/2))
            return [i/n for i in range(1,n)]
        cuts.extend(groove(path,f["w"],-f["h"],lambda x,y,h:(x,y,surface(y)+h),subdivisions))
        params.applied(f["id"])
    return cuts


def block(f, base, draft=0):
    top=f["top"]
    bottom=outline(f)
    if draft:
        inset=(top-base)*tan(radians(draft))
        solid=Solid.make_loft([bottom.outer_wire().translate((0,0,base)),
                               outline(f,inset).outer_wire().translate((0,0,top))], ruled=True)
    else:
        solid=slab(bottom,Plane.XY,base,top)
    if "side" in f:
        side=f["side"]
        clip=prism_xz([(side[0][0],base-1),*map(tuple,side),(side[-1][0],base-1)],-20,20)
        solid=solid & clip
    edges=[e for e in solid.edges() if e.bounding_box().min.Z>base+.01]
    return finish(solid,edges,.3,f["id"]+" upper edges")


def base_unit(car):
    prefix="pb1_" if car=="mid" else "pb2_"
    shapes=[]
    for name in (["tab"] if car=="mid" else [])+["plinth","block","bullet"]:
        f=params.feature(prefix+name)
        base=params.roof_top(car)-1.5
        if name=="bullet":
            # A rounded top ridge gives this short, pointed cap its ceramic profile.
            s=slab(outline(f),Plane.XY,base-1.5,f["top"])
            s=finish(s,[e for e in s.edges() if abs(e.center().Z-f["top"])<1e-5],1.25,f["id"])
        else:
            if name=="block":
                base=params.feature(prefix+"plinth")["top"]-.4
            s=block(f,base,8 if name in ("plinth","block") else 0)
        if name=="block":
            # Round 2: window with a screw head on the right-hand face of each base (see cad/trim.py).
            xc=SCREW_X[car]
            s=s-box(xc-2.3,xc+2.3,5.5*params.SIDE,12*params.SIDE,43.6,46.3)
            slot=params.feature(prefix+"slot")
            s=s-slab(outline(slot),Plane.XY,f["top"]+slot["h"],f["top"]+1)
            params.applied(slot["id"])
        shapes.append(s)
        params.applied(f["id"])
    return merge(shapes)


def ac_unit():
    from cad.relief import groove
    from cad.util import cyl_z, prism_yz
    f=params.feature("ac_body")
    a,b,_,half=f["rect"]
    top=f["top"]
    base=params.roof_top("rear")-2.5
    slope=(half-10)/(top-40)
    def face_y(z):
        return half-(z-40)*slope
    yz=[(-face_y(base),base),(face_y(base),base),(10,top),(-10,top)]
    ac=block(f,base) & prism_yz(yz,a-1,b+1)
    ac=finish(ac,[e for e in ac.edges() if abs(e.center().Z-top)<.001],.3,"ac_body top rim")
    params.applied(f["id"])
    cuts=[]
    grille=params.feature("ac_grille")
    x0,x1,z0,z1=grille["rect"]
    nx,nz=grille["grid"]
    bar=grille["bar"]
    dx=(x1-x0+bar)/nx
    dz=(z1-z0+bar)/nz
    for sign in (-1,1):
        for i in range(nx):
            for j in range(nz):
                lo=z0+j*dz
                hi=lo+dz-bar
                profile=[(sign*(face_y(z)+d),z) for z,d in
                         [(lo,.5),(hi,.5),(hi,grille["h"]),(lo,grille["h"])]]
                cuts.append(prism_yz(profile,x0+i*dx,x0+(i+1)*dx-bar))
        for detail in params.features("rear","sides","groove"):
            if detail["id"].startswith("ac_side_louvre"):
                cuts+=groove(detail["path"],detail["w"],-detail["h"],
                             lambda x,z,h:(x,sign*(face_y(z)+h),z))
                params.applied(detail["id"])
    params.applied(grille["id"])
    ac=ac.cut(*cuts)
    panel=params.feature("ac_top_panel")
    # Nested drafted outlines meet at the bottom of the engraved V.
    outer=Solid.make_loft([outline(panel,-panel["w"]/2).outer_wire().translate((0,0,top)),
                           outline(panel).outer_wire().translate((0,0,top+panel["h"]))])
    inner=Solid.make_loft([outline(panel,panel["w"]/2).outer_wire().translate((0,0,top)),
                           outline(panel).outer_wire().translate((0,0,top+panel["h"]))])
    ac=ac-(outer-inner)
    params.applied(panel["id"])
    fan=params.feature("ac_fan_ring")
    x,y,r=fan["circle"]
    disk=cyl_z(r,top-.02,top+fan["h"],x,y)
    disk-=cyl_z(r-fan["w"],top+fan["h"]-.3,top+2,x,y)
    disk=finish(disk,[e for e in disk.edges() if abs(e.center().Z-top-fan["h"])<.001],.18,"ac_fan_ring rim")
    ac=ac.fuse(disk)
    params.applied(fan["id"])
    cuts=[]
    for detail in params.features("rear","top","groove"):
        name=detail["id"]
        if name.startswith(("ac_fan_slat","ac_fin")):
            level=top+(fan["h"]-.3 if name.startswith("ac_fan") else 0)
            cuts+=groove(detail["path"],detail["w"],-detail["h"],lambda x,y,h:(x,y,level+h))
            params.applied(name)
    duct=params.feature("ac_duct")
    # The prongs follow the aft slope down to the crown.
    ac=ac.cut(*cuts).fuse(block(duct,base))
    params.applied(duct["id"])
    return ac


def rear_units():
    f=params.feature("pylon")
    pylon=block(f,params.roof_top("rear")-1.5)
    pylon=pylon.cut(box(205,215.2,-12,12,41.5,46),
                    box(205,215.2,-4.5,4.5,41.5,48))
    params.applied(f["id"])
    return [base_unit("rear"),ac_unit(),pylon]
