"""Build the foot mould as a lower deck, a crowned cab and individual face/door pieces."""
import argparse
import numpy as np
import manifold3d as md
from geometry import *
import assembly_io as io

def at_station(x):return (40.25-x)/LENGTH

def deck_material(edge):
    if edge>=52:return io.ID["grey"]
    edge=min(edge,51-edge)
    if edge>=14:return io.ID["body"]
    if edge==0 or 2<=edge<8:return io.ID["grey_joint"]
    return io.ID["grey"]

def belt(side,points,ylow,yhigh):
    a,b=sorted((side*ylow,side*yhigh))
    return cross_xz(points,a,b)

def split_color(shape,levels):
    components=[]
    for low,high,mat in levels:
        piece=shape ^ box((-60,-27,low),(70,27,high))
        if not piece.is_empty():components.append(io.tag(piece,mat))
    return io.unite(components)

def skirt_patch(side,points,lo,hi):
    # Draw in the side view, then lay the polygon back onto the curved outside wall.
    shape=belt(side,points,lo,hi)
    def lay_on(vertices):
        vertices[:,1]+=side*np.array([width(at_station(x)) for x in vertices[:,0]])
        return vertices
    return shape.warp_batch(lay_on)

def skirt_trace(side,points,half_width,lo,hi):
    strips=[]
    for a,b in zip(points,points[1:]):
        a=np.array(a);b=np.array(b);delta=b-a
        n=np.array([-delta[1],delta[0]])*(half_width/np.linalg.norm(delta))
        strips.append(skirt_patch(side,[a-n,b-n,b+n,a+n],lo,hi))
    return io.unite(strips)

def mould_skirt(sole_part,side):
    # 729 / n14: raised threshold below the doors, recessed steps in the outer black wall.
    rear_shoe=[(10.5,7.4),(11.0,3.8),(15.3,3.7),(17.0,2.1),(42.7,2.1),
               (44.4,3.5),(46.4,3.5),(47.9,1.55),(50.5,1.55),(51.65,5.9),(51.65,10.1),(10.5,10.1)]
    sole_part=sole_part+io.tag(skirt_patch(side,rear_shoe,-2.45,-.10),"black")
    threshold=[(15.6,6.75),(38.7,6.75),(40.35,7.10),(44.40,7.10),(44.2,4.92),
               (42.75,3.75),(18.00,3.75),(16.25,4.86)]
    foot=skirt_patch(side,threshold,-.68,.19)
    lip=skirt_patch(side,[(17.0,6.48),(40.0,6.48),(41.5,6.70),(43.87,6.70),
                          (43.61,5.01),(42.58,4.27),(18.1,4.27),(17.0,5.0)],-.04,.39)
    sole_part=sole_part+io.tag(foot+lip,"black")
    # m00/m01 show the release-like short bar bridging two shallow side panels.
    # Their edges are proud of the shell and stay dark until a side light catches them.
    for x0,x1 in [(10.5,17.3),(17.7,27.4),(27.78,37.6)]:
        panel=skirt_patch(side,rounded_rect(x0,6.30,x1,10.65,.30),-.58,.24)
        pad=skirt_patch(side,rounded_rect(x0+.25,6.56,x1-.25,10.39,.17),-.06,.34)
        sole_part=sole_part+io.tag(panel+pad,"black")
    bar=[(23.9,10.18),(24.6,9.66),(30.75,9.66),(31.86,10.49),
         (30.85,11.32),(24.60,11.32),(23.9,10.86)]
    ear=[(25.93,11.03),(25.93,12.16),(26.29,12.52),(28.71,12.52),(29.03,12.15),(29.03,11.03)]
    sole_part=sole_part+io.tag(skirt_patch(side,bar,-.35,.68)+skirt_patch(side,ear,-.40,.41),"black")
    for x,z in [(15.55,9.0),(20.05,9.15),(35.40,8.65),(18.0,5.47),(18.1,4.45)]:
        ring=[(x+.19*np.cos(a),z+.19*np.sin(a)) for a in np.linspace(0,2*np.pi,17)[:-1]]
        sole_part=sole_part-io.tag(skirt_patch(side,ring,-.17,.80),"black")
    groove=[(18.65,4.28),(19.85,5.06),(39.86,5.06),(40.89,4.28)]
    sole_part=sole_part-io.tag(skirt_trace(side,groove,.14,.10,.67),"black")
    sole_part=sole_part+io.tag(skirt_patch(side,rounded_rect(49.08,1.78,50.74,9.92,.23),-.50,.16),"black")
    boundary=[(-19.1,8.6),(-16.6,8.6),(-15.6,9.30),(6.7,9.52),(12.3,9.45),(12.60,6.85)]
    sole_part=sole_part-io.tag(skirt_trace(side,boundary,.13,-.36,.62),"black")
    return sole_part

def stippled_window(side,a,b,c,d):
    # Fine relief on the inset door insert is visible in the Studio mesh without a texture file.
    rows=[]
    for j,z in enumerate(np.linspace(b,d,47)):
        rect=[];back=[]
        for i,x in enumerate(np.linspace(a,c,21)):
            height=.082*np.sin(i*1.91+j*1.24)+.035*np.sin(i*2.51-j*2.17)
            rect.append((x,side*(19.03+height),z));back.append((x,side*18.71,z))
        rows.append(rect+back[::-1])
    return skin(rows,paired=True)

def parts_for_doors(cab,under,side):
    extras=[]; carve=[]
    for which,x0,x1,z0 in [("rear",30.0,35.7,12.1),("front",22.3,29.0,14.1)]:
        side_tag="R" if side==1 else "L"
        base=f"door_{which}_{side_tag}";z1=35.05
        def rect(a,b,c,d,lo,hi,r=.25):
            return belt(side,rounded_rect(a,b,c,d,r),lo,hi)
        carve.append(rect(x0-.10,z0-.10,x1+.10,z1+.10,18.65,21))
        outer=rect(x0,z0,x1,z1,18.60,19.66)
        inner=rect(x0+.32,z0+.40,x1-.33,z1-.46,19.39,21)
        leaf=outer-inner
        margin=(x1-x0)*.20
        pane=(x0+margin,26.05,x1-margin,33.65)
        a,b,c,d=pane
        leaf=leaf-rect(a-.27,b-.3,c+.27,d+.28,18.80,22)
        for k in range(2 if which=="front" else 3):
            z=z0+.48+k*.90
            leaf=leaf-rect(x0+.53,z,x1-.46,z+.21,19.26,21,.095)
        levels=[(-5,16.4,"black"),(16.4,19.7,"white"),(19.7,30.38,"grey"),(30.38,50,"body")]
        extras.append((base,split_color(leaf,levels),"grey"))
        bezel=rect(a-.25,b-.26,c+.25,d+.26,18.75,19.72)-rect(a,b,c,d,18.7,21)
        extras.append((base+"_window_frame",split_color(bezel,levels),"grey"))
        extras.append((base+"_window",io.tag(stippled_window(side,a+.06,b+.08,c-.06,d-.08),"grey_pebble"),"grey_pebble"))
        hatch=rect(x0+.60 if which=="front" else x1-1.33,21.25,
                   x0+1.35 if which=="front" else x1-.58,22.12,19.36,19.58,.10)
        extras.append((base+"_latch",io.tag(hatch,"grey"),"grey"))
    lintel=belt(side,rounded_rect(22.4,36.05,34.4,37.05,.30),16.25,19.32)
    extras.append(("door_head_"+str(side),io.tag(lintel,"body"),"body"))
    cutter=io.unite(carve)
    return cab-cutter,under-cutter,extras

def make_face():
    pieces=[];lamp_sockets=[]
    # A pair of stepped windscreen leaves, a proud green brow and individually seated amber lenses.
    def panel(name,a,b,v0,v1,h,mat,depth=.67,corner=0.,window=False):
        shape=face_plate(a,b,v0,v1,h,depth,corner,window)
        pieces.append((name,io.tag(shape,mat),mat))
    for sign,hand in [(-1,"L"),(1,"R")]:
        def limits(a,b):return sorted([sign*a,sign*b])
        for n,a,b,h in [("windshield_rear",.452,.523,.53),("windshield_lower",.524,.580,.38)]:
            v0,v1=limits(.006,1.00)
            glass=io.tag(face_plate(a,b,v0,v1,lambda t,r,v,h=h:.04+.56*h*(1-t)+.10*np.sin(np.pi*t),.68,windshield=True),"glass")
            if n=="windshield_lower":
                opening=face_plate(.534,.571,*limits(.043,.931),lambda t,r,v:2.0,.23,corner=.012,windshield=True,end_wall=True)
                glass=glass-io.tag(opening,"pane_recess")
            pieces.append((n+"_"+hand,glass,"glass"))
        v0,v1=limits(.007,1.0)
        panel("brow_"+hand,.586,.619,v0,v1,lambda t,r,v:.38+.44*np.sin(np.pi*t),"body")
        panel("lamp_bridge_"+hand,.620,.684,*limits(.006,.435),lambda t,r,v:.39+.21*np.sin(np.pi*t),"body")
        panel("lamp_outer_border_"+hand,.620,.684,*limits(.95,1.),lambda t,r,v:.39+.21*np.sin(np.pi*t),"body")
        panel("amber_lens_"+hand,.629,.676,*limits(.446,.944),lambda t,r,v:.42+.27*np.sin(np.pi*t)*np.sin(np.pi*r),"lamp",corner=.025)
        lamp_sockets.append(face_plate(.628,.677,*limits(.445,.945),lambda t,r,v:2.,.29,corner=.025))
        panel("lamp_lower_lip_"+hand,.685,.700,v0,v1,lambda t,r,v:.15+.22*np.sin(np.pi*t),"body")
    post=face_plate(.452,.580,-.012,.012,lambda t,r,v:-.02,.92,windshield=True)
    pieces.append(("window_mullion",io.tag(post,"glass"),"glass"))
    seat=face_plate(.451,.581,-1.002,1.002,lambda t,r,v:12.,.56,windshield=True)
    return pieces,seat,io.unite(lamp_sockets)

def grey_landing(side):
    rows=[]
    for u in grid(78,-.16,.754):
        y=width(u)-shoulder_run(u);z=deck(u);size=1-.93*ease(.65,.754,u)
        row=[]
        for dy,dz in [(-.14,-.28),(.08,-.32),(.22,-.15),(.21,-.025),
                      (.16,.062),(.025,.095),(-.105,.008)]:
            yy=side*(y+dy*size);row.append((abscissa(u,yy),yy,z+dz*size))
        rows.append(row)
    return io.tag(skin(rows),"grey")

def build(cutter):
    aft=io.tag(aft_limit(),"grey")
    tip=lambda y:abscissa(1.,y)
    slab=skin([lower_row(u) for u in grid(120,-.22,1)],deck_material,tip_surface=tip)
    slab=slab+grey_landing(-1)+grey_landing(1)
    cab=io.tag(skin([cowl_row(u) for u in grid(108,-.22,.81)]),"body")
    sole_part=io.tag(skin([lower_row(u,True) for u in grid(92,-.22,1)],tip_surface=tip),"black")
    # Through opening for the real A-part tongue and the dark pockets to either side of it.
    well_plan=[(9.54,-15.04),(11.1,-15.04),(17.1,-10.44),(21.4,-9.44),
               (62,-9.44),(62,9.44),(21.4,9.44),(17.1,10.44),(11.1,15.04),(9.54,15.04)]
    pocket=io.tag(CS([well_plan]).extrude(35).translate((0,0,24.2)),"black")
    # Inside of the toe: keep the shell walls, toe seam, pin boss and underframe ledges.
    inner=box((-19.0,-13.25,3.0),(43.,13.25,14.0))
    face,seats,lamp_sockets=make_face()
    backing=io.tag(face_plate(.452,.583,-1.,1.,lambda t,r,v:-.12,3.1,windshield=True),"black")
    lamp_band=io.tag(face_plate(.620,.684,-.992,.992,lambda t,r,v:.23+.22*t,.60),"body")
    shell=((((((slab+cab)^aft)-pocket)+backing+lamp_band)-seats)-lamp_sockets)-inner
    sole_part=(sole_part ^ aft)-inner
    extras=[]
    for side in (-1,1):
        shell,sole_part,doors=parts_for_doors(shell,sole_part,side);extras.extend(doors)
        # The white wedge lies on the vertical wall, ending before the front socket.
        points=[(49.,16.25),(49.,18.45),(42.,20.05),(19.,20.1),(4.,19.32),
                (1.8,19.12),(2.45,18.73),(16.6,16.46)]
        strip=belt(side,points,19.12,19.55)
        strip=strip ^ aft
        # Keep the physical groove around both door leaves.
        for x0,x1 in [(22.2,29.1),(29.9,35.8)]:
            strip=strip-box((x0,-24,11),(x1,24,35))
        extras.append(("white_wedge_"+str(side),io.tag(strip,"white"),"white"))
    # Locate the shell on the sole through real hidden sockets and overlapping spigots.
    for side in (-1,1):
        x,y=6.5,side*15.9;z=sill(at_station(x))
        peg=M.cylinder(2.2,1.05,1.05,32).translate((x,y,z-.4))
        seat=M.cylinder(.48,1.80,1.80,40).translate((x,y,z-.445))
        slot=M.cylinder(2.28,1.17,1.17,32).translate((x,y,z-.10))
        sole_part=sole_part+io.tag(peg+seat,"black");shell=shell-slot
    bore=cylinder_y(PIN[0],PIN[2],1.55,-19.13,23)
    counter=cylinder_y(PIN[0],PIN[2],3.41,17.95,23)
    forward=cylinder_y(-9.7,14.45,2.97,13.72,24)
    holes=io.unite([bore,counter,forward])
    # Longitudinal split and separately moulded forward cap; the cross seam wraps over its two shoulders.
    seam=box((-50,-.070,7.8),(62,.070,55))
    def bow_boundary(y):return -17.22+1.10*(abs(y)/19.)**2+2.05*max(0,(abs(y)-12.4)/6.6)
    ys=grid(60,-23,23)
    def toe_trim(gap):
        return CS([[[-42.,-23.],*[ [bow_boundary(y)+gap,y] for y in ys],[-42.,23.]]]).extrude(55)
    # Native black blades belong to the sole; only the old housing is replaced.
    moving=next(p for p in io.SPEC["parts"] if p["id"]=="f_nose")
    for item in moving["pieces"]:
        if "blade" in item["name"]:
            s=io.from_stl(io.BASE/item["mesh"])
            # Keep the stock bearing face and planted sole. Both end faces of the visible
            # shoe draw back on a slope, with a shorter step at the heel (m00, 729).
            side=1 if "_r__" in item["name"] else -1
            profile_points=np.array([(-20.20,1.24),(-19.72,.55),(-14.9,.1044),(-8.2,.31),
                                     (2.2,1.59),(3.95,2.27),(6.48,5.43),(6.24,6.00),
                                     (-16.76,6.85),(-16.45,5.66),(-19.96,2.05)])
            mid=profile_points.mean(axis=0);rows=[]
            for rail_y,scale in [(13.23,.96),(13.52,1.),(18.98,1.),(19.27,.968)]:
                rows.append([(x,side*rail_y,z) for x,z in mid+(profile_points-mid)*scale])
            stem=(s ^ belt(side,[(-14,5.9),(6.3,5.9),(6.3,7),(-14,7)],13.6,18.8))
            s=skin(rows)+stem
            sole_part=sole_part+io.tag(s,"black")
        if item["name"]=="f_nose__black":
            rails=io.from_stl(io.BASE/item["mesh"]) ^ box((8,-21,-2),(52,21,7))
            sole_part=sole_part+io.tag(rails,"black")
    for side in (-1,1):
        sole_part=mould_skirt(sole_part,side)
    # The core of the opening is black. At a green cheek the cut exposes the same
    # green resin as the outside wall. Keep the machined pin bores grey.
    m=cutter.to_mesh();cent=m.vert_properties[m.tri_verts,:3].mean(axis=1)
    cheek=(abs(cent[:,1])>14.7)&(cent[:,2]>30)&(cent[:,0]<22)&(cent[:,0]>7.8)
    cutter=io.tag(cutter,np.where(cheek,io.ID["body"],io.ID["black"]))
    common_cut=cutter+io.tag(holes,"grey")
    shell=shell-common_cut-seam
    sole_part=sole_part-common_cut
    toe=shell ^ toe_trim(-.12)
    cab=shell-toe_trim(.12)
    pieces=[("sole_fork",sole_part,"black")]
    for body,name in [(cab,"cab"),(toe,"toe_cap")]:
        for sign,hand in [(1,"R"),(-1,"L")]:
            part=body.trim_by_plane((0,sign,0),0)
            pieces.append((name+"_"+hand,part,"body"))
    for name,s,m in extras+face:
        pieces.append((name,s-common_cut,m))
    # The annular black liner seats against the counterbore wall and the pin remains fixed.
    head=cylinder_y(PIN[0],PIN[2],3.46,17.55,18.04)-bore
    pieces.append(("pivot_recess_bushing",io.tag(head,"black"),"black"))
    floor=cylinder_y(-9.7,14.45,2.94,13.71,13.86)
    pieces.append(("front_bore_floor",io.tag(floor,"black"),"black"))
    for name,solid,_ in pieces:
        if solid.status()!=md.Error.NoError:raise ValueError(f"{name}: {solid.status()}")
    if sole_part.is_empty():raise ValueError("The assembled black underframe is empty")
    return [(name,s,mat) for name,s,mat in pieces if not s.is_empty()]

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--version",default="r1")
    args=parser.parse_args()
    import hashlib,inspect
    digest=hashlib.sha256(inspect.getsource(io.sweep_cutter).encode()+PIN.tobytes())
    for piece in next(g for g in io.SPEC["parts"] if g["id"]=="lower")["pieces"]:
        digest.update((io.BASE/piece["mesh"]).read_bytes())
    cache=io.OUT/("rotary-clearance-"+digest.hexdigest()[:12]+".npz")
    if cache.is_file():
        data=np.load(cache);cutter=M(md.Mesh(data["v"],data["f"]))
    else:
        cutter=io.sweep_cutter(io.all_fixed())
        m=cutter.to_mesh();np.savez_compressed(cache,v=m.vert_properties[:,:3],f=m.tri_verts)
    io.publish(build(cutter),args.version)

if __name__=="__main__":main()
