"""Fixed outer mouldings in the assembled train frame, millimetres."""
from collections import defaultdict
from build123d import Axis, Face, Plane, Polygon, Solid
from cad import params, roof
from cad.relief import (L, W, cut, envelope, finish, merge, outline,
                        side_grooves, side_relief, wall)
from cad.util import box, cyl_x, cyl_y, cyl_z


def boundary(f, sign):
    line=f["path"]
    a,b=line[0][0],line[-1][0]
    points=[(a,0),(b,0),*reversed(line)]
    section=Polygon(*map(tuple,points),align=None).face()
    corners=[v for v in section.vertices() if a+.001<v.X<b-.001]
    if corners:
        try:
            section=section.fillet_2d(.4,corners)
        except (ValueError,RuntimeError):
            from cad.relief import FALLBACKS
            FALLBACKS.add(f["id"]+" notch rounds")
    return wall(section,0,sign*24)


def layers(car, shell, sign, edge):
    a,b=params.CARS[car]
    stripe=params.feature("stripe_"+car)
    edges=boundary(edge,sign)
    def layer(half,z0,z1):
        return box(a,b,*sorted((0,sign*half)),z0,z1)
    upper=(shell & layer(W["body_colour"],L["sill_bottom"],params.roof_top(car)+1))-edges
    lip=[e for e in upper.edges() if abs(e.center().Y-sign*W["body_colour"])<1e-4
         and e.center().Z<L["wall_top"]-.3 and e.bounding_box().size.X<b-a-.7
         and e.bounding_box().size.Y<1e-5 and a+.3<e.center().X<b-.3]
    upper=finish(upper,lip,.15,edge["id"]+" lower lip",True)
    result={"body":upper}
    for mat,half,z0,z1 in [
        ("grey",W["grey_band"],L["stripe_top"],max(p[1] for p in edge["path"])+1),
        ("white",W["white_stripe"],stripe["rect"][2],stripe["rect"][3]),
        ("skirt",W["black_skirt"],L["sill_top"],L["stripe_bottom"]),
        ("sill",W["sill"],L["sill_bottom"],L["sill_top"])]:
        piece=layer(half,z0,z1)
        if mat=="grey" or car=="nose":
            piece=piece & edges
        if car=="nose" or (car=="rear" and mat=="grey" and sign==-1):
            piece=piece & shell
        # The small bevel on both vertical end edges is continuous across colours.
        ends=[e for e in piece.edges().filter_by(Axis.Z) if abs(e.center().Y-sign*half)<1e-5
              and (abs(e.center().X-a)<1e-5 or abs(e.center().X-b)<1e-5)]
        if mat=="sill":
            ends.extend(e for e in piece.edges().filter_by(Axis.Y) if abs(e.center().Z-z0)<1e-5
                        and (abs(e.center().X-a)<1e-5 or abs(e.center().X-b)<1e-5))
        result[mat]=finish(piece,ends,.3,car+" "+mat+" ends",True)
    params.applied(edge["id"])
    params.applied(stripe["id"])
    return result


def side(car,sign,shell,extra_cuts,skins,pebble):
    which="right" if sign==1 else "left"
    features=params.features(car,which)
    edge=next(f for f in features if f["id"].startswith("body_edge"))
    base=layers(car,shell,sign,edge)
    additions=defaultdict(list)
    seated=[]
    cutters=defaultdict(list)
    common=list(extra_cuts)
    pads=[]
    for f in features:
        name,kind=f["id"],f["kind"]
        if kind=="paint" or name.startswith("ac_"):
            continue
        if kind=="groove":
            zs=[v for _,v in f["path"]]
            for mat,half,lo,hi in [
                    ("skirt",W["black_skirt"],L["sill_top"],L["stripe_bottom"]),
                    ("white",W["white_stripe"],L["stripe_bottom"],L["stripe_top"]),
                    ("grey",W["grey_band"],L["stripe_top"],max(p[1] for p in edge["path"])),
                    ("body",W["body_colour"],min(p[1] for p in edge["path"]),L["roof_edge"])]:
                if min(zs)<hi+.001 and max(zs)>lo-.001:
                    cutters[mat].extend(side_grooves(f,sign,half))
        elif kind=="hole":
            x,z,r=f["circle"]
            half=(W["black_skirt"] if z<L["stripe_bottom"] else
                  W["body_colour"] if z>=params.body_edge(car) else W["grey_band"])
            floor=half+f["h"]
            common.append(cyl_y(r,sign*(floor-.12),sign*23,x,z))
            # Countersink on the actual outside of the pad/boss or plain wall.
            mouth=half+(.4 if any(v["id"]==name+"_boss" for v in features) else
                        .2 if any(v["kind"]=="pad" and "rect" in v and
                        v["rect"][0]<=x<=v["rect"][1] and v["rect"][2]<=z<=v["rect"][3] for v in features) else 0)
            cone=Solid.make_cone(r,r+.20,.20,Plane(origin=(x,sign*(mouth-.20),z),z_dir=(0,sign,0)))
            common.extend([cone,cyl_y(r+.20,sign*mouth,sign*23,x,z)])
            floor_piece=cyl_y(r,sign*(floor-.12),sign*floor,x,z)
            if z-r<L["sill_bottom"]:
                floor_piece &= box(x-r-1,x+r+1,-24,24,L["sill_bottom"],z+r+1)
            additions["floors"].append(floor_piece)
        elif kind=="opening":
            continue  # The liner and cavity are built together by the car-specific tooling.
        elif kind in ("pad","raised","rib"):
            mat=f.get("mat","grey")
            mat="grey" if kind=="pad" else "skirt" if mat=="black" else mat
            half={"body":W["body_colour"],"grey":W["grey_band"],"skirt":W["black_skirt"]}[mat]
            if name=="hole_mid_roof_boss":
                half=W["body_colour"]
            if kind=="pad":
                height=half+.20
                pad=wall(outline(f),sign*(half-.02),sign*height)
                cap=[e for e in pad.edges() if abs(e.center().Y-sign*height)<1e-5]
                s=finish(pad,cap,.08,name+" pad bevel",True)
                if pebble:
                    pads.append((f,height,s))
            else:
                s=side_relief(f,sign,half,f["h"], .65 if "_boss" in name or name in ("shoulder_bay_frame","bay_front_post","nose_port_rim") else .025)
                if kind=="raised":
                    # Round only the outer shoulder of the relief, preserving its footprint.
                    def outer_edge(e):
                        p=e.center()
                        cant=(W["body_colour"]-W["roof_edge"])/(L["roof_edge"]-L["wall_top"])
                        surface=min(half,W["body_colour"]-max(0,p.Z-L["wall_top"])*cant)
                        return abs(sign*p.Y-surface-f["h"])<1e-5
                    s=finish(s,filter(outer_edge,s.edges()),min(.3,f["h"]-.015),name+" top rim")
            additions[mat].append(s)
            if mat=="grey" and ("_boss" in name or name in ("shoulder_bay_frame","nose_port_rim","bay_front_post")):
                seated.append(s)
                seat=s
                if "_boss" in name:
                    # Machine the full counterbore before fitting its grey annulus.
                    # Five microns of radial clearance avoid a tangent seam at the cant rib.
                    x,z,r=f["circle"]
                    blank={**f,"circle":(x,z,r+.005),"kind":"raised"}
                    seat=side_relief(blank,sign,half,f["h"],.65)
                for other in ("body","white","skirt","sill"):
                    cutters[other].append(seat)
        else:
            raise ValueError(f"Unhandled side detail {name}")
        params.applied(name)
    for f,height,pad in pads:
        from cad.pebble import skin
        trim=common+cutters["grey"]+cutters["body"]
        if car=="nose":
            trim=trim+[base["body"]]
        skins.append(skin(f,sign,height,cut(pad,trim)))
    result=defaultdict(list)
    for mat,piece in base.items():
        # Some door strips on the nose extend under the yellow lip in the drawing.
        items=additions[mat]
        if mat=="grey" and car=="nose":
            items=[cut(s,[base["body"]]) if not any(s is b for b in seated) else s for s in items]
        whole=merge([piece,*items])
        result["black" if mat in ("sill","skirt") else mat].append(cut(whole,common+cutters[mat]))
    result["black"].extend(additions["floors"])
    return result


def swivel(car):
    x=params.CARS[car][1 if car=="nose" else 0]
    sign=-1 if car=="nose" else 1
    return cyl_x(params.SWIVEL["pin_r"]+.15,x-sign*.1,x+sign*3.2,0,params.SWIVEL["axis_z"])


def build_car(car, pebble=True):
    if car not in ("mid","rear","nose"):
        raise ValueError(car)
    shell=envelope(car)
    tools=[]
    extras=defaultdict(list)
    if car in ("mid","nose"):
        tools.append(swivel(car))
    if car=="nose":
        from cad import nose
        raw_shell=shell
        shell=nose.build_shell(raw_shell)
        front_tools,trim=nose.fittings(shell,raw_shell)
        tools.extend(front_tools)
        for mat,items in trim.items():
            extras[mat].extend(items)
        port=params.feature("nose_port")
        wall_y=-W["grey_band"]
        cups,liner=cavity(port,wall_y,wall_y-port["h"])
        tools.extend(cups)
        extras["black"].append(liner)
        params.applied(port["id"])
    if car=="mid":
        extras["body"].append(roof.base_unit(car))
    if car=="rear":
        extra,liner=rear_tooling(shell)
        tools.extend(extra)
        extras["black"].append(liner)
        extras["body"].extend(roof.rear_units())
    crown_cuts=[] if car=="nose" else roof.engraved_crown(car)
    skins=[]
    pieces=defaultdict(list)
    for sign in (-1,1):
        for mat,items in side(car,sign,shell,tools+crown_cuts,skins,pebble).items():
            pieces[mat].extend(items)
    for mat,items in extras.items():
        pieces[mat].extend(items)
    names={"body":"upper","black":"under","grey":"band","white":"stripe","glass":"visor","lamp":"lamps"}
    result={f"{car}_{names[mat]}__{mat}":merge(items) for mat,items in pieces.items()}
    if skins:
        import trimesh
        result[f"{car}_windows__grey_pebble"]=trimesh.util.concatenate(skins)
    return result


def cavity(f, outer_y, back_y):
    """Replace the cut surfaces with a thin moulded black cup."""
    face=outline(f)
    outer=Face(face.outer_wire().offset_2d(.14))
    blank=wall(outer,outer_y,back_y+.14)
    opening=wall(face,-24,back_y)
    return [blank,opening],blank-opening


def rear_tooling(shell):
    from cad.relief import groove
    pocket=params.LINK["pocket"]
    x0,x1=pocket["x"]
    half=pocket["half_y"]
    tools=[box(x0-.1,x1,-half,half,*pocket["z"])]
    bay=params.feature("shoulder_bay")
    back=-W["body_colour"]-bay["h"]
    cuts,liner=cavity(bay,-W["grey_band"],back)
    tools.extend(cuts)
    liner=liner & shell
    params.applied(bay["id"])
    px,py=params.SHOULDER["pivot"]
    pin=params.SHOULDER["pin"]
    socket=cyl_z(pin["r"]+.2,pin["z"][0]-.1,pin["z"][1]+.1,px,py)
    tools.append(socket)
    x0,z0=bay["poly"][0]
    x1=bay["poly"][-1][0]
    tray=box(x0,x1,-W["body_colour"],back,z0-.6,z0)
    tools.append(tray)
    liner=merge([liner,tray])-socket
    tail=params.CARS["rear"][1]
    door=[(-5.5,17),(-5.5,35.5),(5.5,35.5),(5.5,17),(-5.5,17)]
    tools.extend(groove(door,.4,.3,lambda y,z,h:(tail+h,y,z)))
    tools.append(box(tail-2,tail+.1,-5,5,10.6,15.6))
    return tools,liner
