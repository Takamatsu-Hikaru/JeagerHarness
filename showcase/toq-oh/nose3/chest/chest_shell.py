"""Chest cap in train coordinates. The side elevation and plan shoulder have independent guides."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"assembled"))
import geometry as g
import assembly_io as io

X=357.36
L=55.8
roof=g.profile([(0,40.78,21),(.045,41.24,-6),(.16,38.98,-26),(.36,32.73,-34),(.50,27.36,-43),(.62,21.85,-47),(.72,17.8,-33)])
deck=g.profile([(0,29.0,-12),(.28,25.62,-14),(.48,22.93,-12),(.64,20.84,-13),(.80,18.15,-20),(.94,14.93,-28),(1,12.40,-67)])
edge=g.profile([(0,27.78,-12),(.33,23.64,-12),(.64,18.96,-16),(.86,15.32,-18),(1,10.90,-44)])
fold=g.profile([(0,35.35,3),(.10,35.23,-12),(.33,30.13,-26),(.49,25.32,-32),(.64,20.52,-34),(.72,17.0,-35)])
sole=g.profile([(0,7.22,0),(.51,7.36,0),(.76,7.48,1),(.94,8.02,6),(1,9.06,25)])
def s(a,b,u):
    t=min(1,max(0,(u-a)/(b-a)))
    return t*t*(3-2*t)
def width(u):return 19.23-.23*s(.18,.58,u)-1.14*s(.56,.89,u)-4.9*max(0,(u-.80)/.20)**2.25
def run(u):return .12+1.82*s(.07,.59,u)+3.90*s(.48,.83,u)-.68*s(.85,1,u)
def shoulder_z(u):return deck(u)+.33
def crown_width(u):return width(u)-run(u)-.14-(2.42-.98*s(.27,.68,u))
def scallop(u,y):return 4.25*s(.74,1,u)*(1-np.sqrt(max(.014,1-.986*(y/width(u))**2)))
def point(u,y,z):return (X+L*u-scallop(u,y),y,z)
def crown(u,y):return roof(u)-(.44+.32*s(.15,.6,u))*(y/crown_width(u))**2
def sill(u):
    return 16.42-.30*s(.24,.54,u)-2.30*s(.82,1,u)-1.79*s(.49,.515,u)+1.38*s(.675,.71,u)-1.87*s(.70,1,u)

def symmetric_row(u,half,base):
    yz=half+[(-y,z) for y,z in half[-2::-1]]
    yz+=base
    return [point(u,y,z) for y,z in yz]

def lower_row(u):
    w,r,z,b=width(u),run(u),deck(u),sill(u)
    h=edge(u)
    half=[(w-.15,b),(w,b+.20),(w,h)]
    for t in np.linspace(0,1,9)[1:]:
        half.append(g.bez((w,h),(w-.06*r,h+.46*(z-h)),(w-.62*r,z-.04*(z-h)),(w-r,z),t))
    bead=.05+.95*s(.58,.72,u)
    half.extend([(w-r-.04*bead,z+.085*bead),(w-r-.10*bead,z+.04*bead),
                 (w-r-.13*bead,z-.075*bead),(w-r-.22*bead,z-.075*bead)])
    half.extend(((w-r)*t,z+.33*(1-t*t)) for t in np.linspace(1,0,17)[1:])
    return symmetric_row(u,half,[(y,b) for y in np.linspace(-w+.15,w-.15,26)[1:-1]])

def under_row(u):
    w,h,b=width(u),sill(u)-.018,sole(u)
    half=[(w-.49,b),(w-.04,b+.46),(w,h-.24),(w-.23,h)]
    half.extend((t*(w-.23),h) for t in np.linspace(1,0,19)[1:])
    return symmetric_row(u,half,[(y,b) for y in np.linspace(-w+.49,w-.49,25)[1:-1]])

def cowl_row(u):
    w=width(u)-run(u)-.05
    cw=crown_width(u);z=crown(u,cw);b=deck(u)-1.44
    k=max(b+.25,min(fold(u),z-.30))
    # Two mould surfaces turn about a shallow convex chine, then soften into the roof.
    half=[(w,b),(w-.018,b+.34*(k-b)),(w-.12,k-.15),(w-.14,k),(w-.24,k+.15)]
    for t in np.linspace(0,1,15)[1:]:
        half.append(g.bez((w-.24,k+.15),(w-.36*(w-cw),k+.52*(z-k)),(cw+.50*(w-cw),z-.10*(z-k)),(cw,z),t))
    half.extend((cw*v,crown(u,cw*v)) for v in np.linspace(1,0,21)[1:])
    return symmetric_row(u,half,[])

def patch(side,points,inner,outer):
    lo,hi=sorted((side*inner,side*outer))
    shape=g.cross_xz([(X+L*u,z) for u,z in points],lo,hi)
    def warp(verts):
        for v in verts:
            u=(v[0]-X)/L
            v[1]+=side*width(u);v[0]-=scallop(u,v[1])
        return verts
    return shape.warp_batch(warp)

def panel(kind,t0,t1,v0,v1,h,d,corner=0):
    rows=[]
    for a in np.linspace(0,1,15):
        top=[];bottom=[]
        for b in np.linspace(0,1,33):
            t=t0+(t1-t0)*a
            v=v0+(v1-v0)*b+corner*(1-2*b)*max(0,(abs(2*a-1)-.65)/.35)**2
            if kind=="screen":
                u=.017+.394*t-(.006+.105*t)*abs(v)**2.65
                y=(16.02-2.04*t)*v
            else:
                u=.420+.149*t-(.094-.034*t)*abs(v)**2.4
                u+=.017*s(0,.25,t)*(1-.27*s(.83,1.0,t))
                y=(14.04-.59*t)*v
            x,y,z=point(u,y,crown(u,y))
            top.append((x,y,z+(h(a,b) if callable(h) else h)));bottom.append((x,y,z-d))
        rows.append(top+bottom[::-1])
    return g.skin(rows,paired=True)

def build():
    U=np.unique(np.r_[np.linspace(0,1,95),[.49,.515,.675,.71,.80,.94]])
    # Indexed edges follow the material junction down both sides of the lower shell.
    half=31
    def mat(j):
        k=min(j,2*half-3-j)
        return io.ID["grey" if k<14 else "body"]
    bow=lambda y:point(1,y,0)[0]
    lower=g.skin([lower_row(u) for u in U],mat,tip_surface=bow)
    bottom=io.tag(g.skin([under_row(u) for u in U],tip_surface=bow),"black")
    cowl=io.tag(g.skin([cowl_row(u) for u in np.linspace(0,.665,72)]),"body")
    # Rear axle and keyed sleeve reproduce the stock moving housing in these two bounded regions.
    old=next(p for p in io.SPEC["parts"] if p["id"]=="s_nose")
    stock=io.unite([io.from_stl(io.BASE/p["mesh"]) for p in old["pieces"] if p["name"].startswith("s_nose__")])
    sleeve=g.box((357.21,-5.4,18.48),(374.0,5.4,29.2))
    key=g.box((357.20,11.50,8.35),(360.38,16.5,16.1))
    blank=sleeve+key
    bottom=(bottom-io.tag(key,"black"))+io.tag(stock^key,"black")
    pockets=io.tag(blank-stock,"black")
    rear=g.cylinder_y(X+.289*L,24.46,3.66,-25,-12.37)
    xf,zf,rf=X+.653*L,18.72,3.94
    # At the inboard end the blind drill rounds over into the dark pocket.
    # Its intersection with the sloping shoulder is a teardrop in plan.
    revolved=g.M.sphere(1,72).scale((rf,6.95,rf)).translate((xf,-15.40,zf))
    front=g.cylinder_y(xf,zf,rf,-25,-15.40)+revolved
    outer_lip=g.box((380,-26,9),(405,-18.46,28))
    holes=io.tag(rear,"grey")+io.tag(front^outer_lip,"grey")+io.tag(front-outer_lip,"pane_recess")
    relief=[]
    for side in [-1,1]:
        ski=patch(side,[(.17,8.50),(.182,7.12),(.245,2.91),(.38,2.20),(.70,2.20),(.815,2.95),(.832,3.96),(.766,8.7)],-3.0,-.48)
        bottom+=io.tag(ski,"black")
        lip=[(u,sill(u)+.14) for u in np.linspace(.003,.985,60)]
        rev=[(u,sill(u)+.58+.32*s(.46,.55,u)) for u in np.linspace(.985,.003,60)]
        relief.append(("lower_trim_"+str(side),io.tag(patch(side,lip+rev,-.19,.088)-holes,"grey_light"),"grey_light"))
        stripe=patch(side,[(.003,16.93),(.006,20.75),(.22,20.58),(.42,20.65),(.551,20.91),(.399,18.95),(.235,17.28)],-.32,.073)
        stripe=stripe-holes
        n,mould,m=relief[-1]
        relief[-1]=(n,mould-stripe,m)
        relief.append(("silver_flash_"+str(side),io.tag(stripe,"white"),"white"))
    # Each relief piece gets a matching surface in its host.
    lower-=io.unite([p for _,p,_ in relief])
    bottom-=io.unite([p for _,p,_ in relief])
    glazing=[]
    cut_screen=panel("screen",-.003,1.005,-1.003,1.003,3,.46)
    cowl-=io.tag(cut_screen,"glass")
    for sign,name in [(-1,"port"),(1,"starboard")]:
        def span(a,b):return sorted((sign*a,sign*b))
        v0,v1=span(.004,1)
        lens=io.tag(panel("screen",0,.765,v0,v1,lambda a,b:.25+.16*np.sin(np.pi*a),.455),"glass")
        rim=io.tag(panel("screen",.768,1,v0,v1,.19,.455),"glass")
        inset=panel("screen",.795,.961,*span(.042,.95),1,.16,corner=.007)
        rim-=io.tag(inset,"pane_recess")
        glazing.extend([("windshield_"+name,lens,"glass"),("eyebrow_window_"+name,rim,"glass")])
        # The wider green brow turns the band down. Lens and bridge share this raised belt.
        amber=panel("band",.255,.795,*span(.395,.964),lambda a,b:1.32-.51*a+.18*np.sin(np.pi*a)*np.sin(np.pi*b),.23,.018)
        glazing.append(("headlamp_"+name,io.tag(amber,"lamp"),"lamp"))
        band=io.tag(panel("band",.0,1,v0,v1,lambda a,b:.23+1.37*s(0,.20,a)-.89*s(.26,.96,a),.34),"body")
        band-=io.tag(panel("band",.239,.815,*span(.384,.976),2.4,.25,.018),"body")
        # The bridge has its own crowned face and stands ahead of the lenses.
        bridge=io.tag(panel("band",.23,.89,*span(.005,.381),lambda a,b:1.63-.63*a+.10*np.sin(np.pi*a),.30,.013),"body")
        band=band+bridge
        cowl-=io.tag(panel("band",-.002,1.002,v0,v1,2,.345),"body")
        cowl-=io.tag(panel("band",1.002,1.021,v0,v1,2,.19),"body")
        glazing.append(("lamp_frame_"+name,band,"body"))
    # The cap is a separate mould. Its bowed transverse joint continues through both silver shoulders.
    full=io.unite([lower,cowl])-holes-pockets
    # Smooth transverse sweep sampled across y; positive opening at both ends of the joint.
    def divider(offset):
        rows=[]
        for y in np.linspace(-23,23,41):
            x=X+.785*L-.0092*y*y+offset
            rows.append([(x,y,-5),(435,y,-5),(435,y,58),(x,y,58)])
        return g.skin(rows)
    forward=full^divider(.080);aft=full-divider(-.080)
    # The visible split continues around the skin; a hidden dowel seats the cap on the carrier.
    tie=g.box((X+.755*L,-2.7,15.1),(X+.828*L,2.7,16.32))
    forward-=tie
    aft+=io.tag(tie,"body")
    # A thin centre groove is limited to the visible skin; the housing remains one carrier.
    groove=g.cross_xz([(X+L*u,max(shoulder_z(u),roof(u) if u<.655 else -20)-.17) for u in np.linspace(0,1,80)]+[(416,52),(355,52)],-.055,.055)
    x=X+.289*L
    floor=g.cylinder_y(x,24.46,3.62,-12.444,-12.35)^(lower+cowl)
    glazing.append(("rear_bore_end",io.tag(floor,"black"),"black"))
    inserts=io.unite([sh for _,sh,_ in relief+glazing])
    bottom=bottom-holes-pockets-inserts
    # Subtract final moulds after the bowed tip is closed. This leaves each insert a real seat.
    homes=[("cab_housing",aft-groove-inserts-bottom,"body"),
           ("toe_cover",forward-groove-inserts-bottom,"body"),("underframe",bottom,"black")]
    return [(n,sh,m) for n,sh,m in homes+relief+glazing if not sh.is_empty()]
