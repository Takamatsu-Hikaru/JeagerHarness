"""Blue S nose. u increases from the D shoulder towards the nose, in train coordinates."""
from functools import lru_cache
from pathlib import Path
import sys

import manifold3d as md
import numpy as np
from scipy.interpolate import PchipInterpolator

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'nose3/assembled'))
import assembly_io as io
import geometry as g

X,L=357.36,55.80
REAR_HOLE=(.307,24.50,3.38)
FRONT_HOLE=(.670,19.24,3.40)
WINDOW_START,WINDOW_END=.014,.720


def guide(points):
    x,y=np.asarray(points).T
    spline=PchipInterpolator(x,y)
    @lru_cache(maxsize=8192)
    def sample(t):
        return float(spline(min(max(t,x[0]),x[-1])))
    return sample


width=guide([(0,19.23),(.20,19.21),(.40,18.89),(.59,18.33),(.74,17.38),
             (.85,16.38),(.94,15.02),(1,12.10)])
roof=guide([(0,40.83),(.037,41.05),(.16,39.75),(.36,35.72),(.53,31.17),
            (.67,26.10),(.79,21.58),(.90,16.92),(.97,13.73),(1,11.9)])
grey=guide([(0,30.56),(.16,29.37),(.34,27.21),(.55,23.94),(.73,19.85),
            (.88,15.47),(.97,12.45),(1,11.06)])
white=guide([(0,22.20),(.20,21.46),(.39,20.01),(.58,17.98),(.77,15.04),
             (.91,12.75),(1,10.62)])
sill=guide([(0,17.05),(.18,16.75),(.39,15.90),(.61,14.55),(.79,12.90),
            (.93,11.33),(1,10.25)])
keel=guide([(0,7.20),(.47,7.31),(.73,7.50),(.91,7.96),(1,8.81)])
outer_width=guide([(WINDOW_START,16.95),(.12,16.39),(.27,15.03),(.42,12.99),
                   (.53,11.00),(.610,9.18),(.622,8.88),(.631,8.21),
                   (.681,4.01),(.702,2.30),(.713,1.59),(WINDOW_END,1.34)])
inner_width=guide([(.024,15.91),(.12,14.32),(.25,11.27),(.38,7.75),
                   (.472,4.28),(.531,1.62),(.547,.49)])


def ease(a,b,x):
    t=min(1.,max(0.,(x-a)/(b-a)))
    return t*t*(3-2*t)


def world_x(u,y):
    # The two front planes turn around a small, softened centre vertex.
    t=min(1.,abs(y)/width(u))
    corner=(np.sqrt(t*t+.08**2)-.08)/(np.sqrt(1+.08**2)-.08)
    return X+L*u-6.15*ease(.79,1,u)*(.82*corner+.18*corner*corner)


def xyz(u,y,z):
    return (world_x(u,y),y,z)


def blue_width(u):
    return width(u)-(.18+.83*ease(.15,.74,u)-.29*ease(.87,1,u))


def top(u,y):
    a=min(1.,abs(y)/blue_width(u))
    # Broad crown and a separate change of direction onto the blue side wall.
    # The curved window and amber inserts both sit on this same normal field.
    lamp_land=ease(.53,.66,u)*(1-ease(.84,.94,u))
    knee=.915-.095*ease(.21,.84,u)+.145*lamp_land
    drop=roof(u)-grey(u)-(.055+.14*ease(.24,.72,u))
    roll=(.045+.095*ease(.2,.77,u)-.099*lamp_land)*drop
    if a<=knee:
        shaped=roof(u)-roll*(.52*(a/knee)**1.3+.48*(a/knee)**3.8)
    else:
        t=(a-knee)/(1-knee)
        shaped=roof(u)-roll-(drop-roll)*(.13*t+.87*t**1.72)
    # The nose cap's centre rib is already rising at the lamp feet. Its two
    # broad side planes meet at the same centre arris as the plan outline.
    engage=ease(.799,.862,u)
    arris=(np.sqrt(a*a+.047**2)-.047)/(np.sqrt(1+.047**2)-.047)
    ridged=roof(u)+1.32-.53*ease(.944,1,u)
    ridged-=(ridged-grey(u)-.105)*(.86*arris+.14*arris**2)
    return shaped+(ridged-shaped)*engage


def crown_row(u):
    w=width(u);low=sill(u);sw=white(u);sg=grey(u)
    lip=blue_width(u);ledge=w-lip
    half=[(w-.15,low),(w,low+.075),(w,sw-.10),(w-.013,sw),
          (w-.046,sw+.10),(w-.07,sg-.45),(w-.13*ledge,sg-.17),
          (w-.40*ledge,sg+.02),(w-.78*ledge,sg+.085),(lip,top(u,lip))]
    for frac in np.r_[np.linspace(.983,.86,10),np.linspace(.84,.0,35)]:
        half.append((lip*frac,top(u,lip*frac)))
    yz=half+[(-y,z) for y,z in half[-2::-1]]
    yz.extend((y,low) for y in np.linspace(-w+.15,w-.15,25)[1:-1])
    return [xyz(u,y,z) for y,z in yz]


def crown_mat(index):
    half=10+10+35
    j=min(index,2*half-3-index)
    mat='white' if 0<=j<3 else 'grey' if 3<=j<9 else 'body'
    return io.ID[mat]


def under_row(u):
    w=width(u)+.045+.37*ease(.69,.91,u)
    low,hi=keel(u),sill(u)-.012
    yz=[(y,hi) for y in np.linspace(-w+.28,w-.28,35)]
    yz.extend([(w-.06,hi-.12),(w,hi-.33),(w,low+.59),(w-.16,low+.22),
               (w-.50,low)])
    yz.extend((y,low) for y in np.linspace(w-.50,-w+.50,29)[1:-1])
    yz.extend([(-w+.50,low),(-w+.16,low+.22),(-w,low+.59),(-w,hi-.33),(-w+.06,hi-.12)])
    return [xyz(u,y,z) for y,z in yz]


def outer_face(u,y):
    t=min(1.,abs(y)/outer_width(u))
    cradle=1-.86*ease(.48,.70,u)
    return top(u,y)-.13-.86*cradle*(1-t**1.45)


def inner_face(u,y):
    t=min(1.,abs(y)/inner_width(u))
    rise=(.50+.50*ease(.024,.14,u))*(1-.97*ease(.422,.547,u))
    # The paired facets meet in a softened arris, most visible in the 703 V.
    return outer_face(u,y)+.065+rise*(.11+1.11*(1-t**1.25))


def patch(rows,uv,height,base,cols=34):
    strips=[]
    for t in rows:
        upper=[];underside=[]
        for v in np.linspace(-1,1,cols+1):
            u,y=uv(float(t),float(v))
            upper.append(xyz(u,y,height(u,y)))
            underside.append(xyz(u,y,base(u,y)))
        strips.append(upper+underside[::-1])
    return g.skin(strips,paired=True)


def glass_patch(inner):
    start,end=(.024,.547) if inner else (WINDOW_START,WINDOW_END)
    half=inner_width if inner else outer_width
    upper=inner_face if inner else outer_face
    support=outer_face if inner else top
    uv=lambda t,v:(t,half(t)*v)
    underside=(lambda u,y:support(u,y)-.29) if inner else (lambda u,y:outer_face(u,y)-.48)
    stations=np.linspace(start,end,73) if inner else window_stations()
    return patch(stations,uv,upper,underside)


def window_stations():
    return np.unique(np.r_[np.linspace(WINDOW_START,WINDOW_END,81),[.610,.622,.631,.681,.702,.713]])


def glass_socket():
    # Mill right through the former crown, down to the real insert's underside.
    # The outer blue shoulders retain the upper side silhouette seen in n10/m16.
    return patch(window_stations(),lambda u,v:(u,outer_width(u)*v),
                 lambda u,y:top(u,y)+4.2,lambda u,y:outer_face(u,y)-.48)


def toe_joint(y):
    return .845+.026*(abs(y)/16.8)**1.7


def lamp(side):
    # u=0 here is the narrow rear corner. At u=1 the whole broad edge follows
    # the curved toe joint, with a visible narrow strip of blue plastic between.
    def uv(t,v):
        taper=.015+.985*t**.94
        outer=.895-.006*t
        frac=outer-(1-v)*.5*.314*taper
        u=.657+(.844-.657)*t
        for i in range(3):
            y=side*width(u)*frac
            u=.657+(toe_joint(y)-.0063-.657)*t
        return u,side*width(u)*frac
    def surface(u,y):
        return top(u,y)+.055+.045*ease(.659,.711,u)
    return patch(np.linspace(0,1,48),uv,surface,lambda u,y:top(u,y)-.43,cols=16)


def split_plane(offset):
    rows=[]
    for y in np.linspace(-23,23,53):
        u=toe_joint(y);x=world_x(u,y)+offset
        rows.append([(x,y,-3),(432,y,-3),(432,y,55),(x,y,55)])
    return g.skin(rows)


def upper_groove(start,end,profile,depth):
    path=[(world_x(u,0),profile(float(u),0)-depth) for u in np.linspace(start,end,100)]
    return g.cross_xz(path+[(path[-1][0],59),(path[0][0],59)],-.052,.052)


def stock(name):
    path=PROJECT/'notes/nose3/N3C/chest/solids'/(name+'.npz')
    with np.load(path) as f:
        body=md.Manifold(md.Mesh(f['v'].astype(np.float32,order='C'),f['f'].astype(np.uint32,order='C')))
    return body.mirror((0,1,0))


def blue_tip(shape):
    # The side stripe narrows onto the black sole. The transverse end face is
    # blue on m15/703, including the forward return around the two corners.
    mesh=shape.to_mesh()
    v=mesh.vert_properties[:,:3]
    faces=mesh.tri_verts
    ids=np.array(mesh.face_id,dtype=np.uint32,copy=True)
    threshold=np.array([world_x(1,y)-.335 for y in v[:,1]])
    front=np.all((v[:,0]>=threshold)[faces],axis=1)
    ids[front]=io.ID['body']
    return md.Manifold(md.Mesh(v.copy(order='C'),faces.copy(order='C'),face_id=ids))


def front_drill():
    u,z,r=FRONT_HOLE
    x=X+L*u
    drill=g.cylinder_y(x,z,r,13.70,25)
    return drill+md.Manifold.sphere(1,52).scale((r,5.04,r)).translate((x,13.70,z))


def build():
    u=np.unique(np.r_[np.linspace(0,1,96),[WINDOW_START,.024,.037,.547,.657,WINDOW_END,.865,.97]])
    body=blue_tip(g.skin([crown_row(t) for t in u],crown_mat,tip_surface=lambda y:world_x(1,y)))
    tray=io.tag(g.skin([under_row(t) for t in u],tip_surface=lambda y:world_x(1,y)),'black')
    old_tray=stock('underframe')
    # Preserve the mirrored S4 sleeve clearance, D anti-roll key and concealed
    # ski runners at the actual attachment coordinates of the live mechanism.
    sleeve=g.box((357.20,-5.4,18.48),(374.0,5.4,29.2))
    key=g.box((357.20,-16.50,8.35),(360.38,-11.50,16.10))
    register=sleeve+key
    mould=stock('cab_housing')
    body=(body-register)+io.tag(mould^register,'body')
    tray=(tray-register)+io.tag(old_tray^register,'black')
    shoes=old_tray^g.box((360.4,-21,1.9),(407,21,8.15))
    tray+=io.tag(shoes,'black')
    # Two internal seats connect the undertray to the carrier beside the roll sleeve.
    pegs=io.unite([md.Manifold.cylinder(1.72,1.25,1.16,32).translate(
        (X+.413*L,y,sill(.413)-.68)) for y in (-7.7,7.7)])
    pegs=io.tag(pegs,'black')
    tray+=pegs;body-=pegs
    # The outside seam must stay open for the fold. Two staggered black returns
    # behind it break the bright sight line while passing the core and D stop.
    back=[(357.17,9.30),(357.91,9.30),(357.91,38.50),
          (356.96,38.50),(356.98,32.25),(357.17,31.55)]
    returns=io.tag(g.cross_xz(back,13.20,14.10)+g.cross_xz(back,-17.50,-16.85),'black')
    tray+=returns;body-=returns
    u,rear_z,r=REAR_HOLE
    rear_x=X+u*L
    rear=g.cylinder_y(rear_x,rear_z,r,12.23,25)
    bore=front_drill()
    holes=io.tag(rear,'grey')+io.tag(bore,'pane_recess')
    body-=holes;tray-=holes
    rear_end=g.cylinder_y(rear_x,rear_z,3.31,12.23,12.59)
    head=g.cylinder_y(rear_x,rear_z,2.18,12.56,13.06)
    drive=g.box((rear_x-.30,12.85,rear_z-1.39),(rear_x+.30,13.18,rear_z+1.39))
    drive+=g.box((rear_x-1.39,12.85,rear_z-.30),(rear_x+1.39,13.18,rear_z+.30))
    rear_end=io.tag(rear_end+(head-drive),'black')
    outer=io.tag(glass_patch(False),'glass');inner=io.tag(glass_patch(True),'glass')
    # A tiny real centre line divides the two mould facets. The housing remains continuous below it.
    pivot=np.mean(np.asarray(inner.bounding_box()).reshape(2,3),axis=0)
    seat=inner.translate(-pivot).scale((1.0013,1.0013,1)).translate(pivot)
    seat=seat.translate((0,0,-.04))+seat.translate((0,0,.04))+inner
    outer=outer-upper_groove(WINDOW_START,WINDOW_END,outer_face,.11)-seat
    inner-=upper_groove(.024,.547,inner_face,.13)
    for y0 in (-3.8,3.8):
        foot=patch(np.linspace(.205,.231,5),lambda u,v:(u,y0+.68*v),
                   lambda u,y:outer_face(u,y)-.18,lambda u,y:outer_face(u,y)-.433,cols=5)
        inner+=io.tag(foot,'glass');outer-=foot
    lenses=[io.tag(lamp(side),'lamp') for side in (-1,1)]
    body=body-io.tag(glass_socket(),'body')-io.unite([inner,*lenses])
    body-=upper_groove(WINDOW_END-.003,1,top,.10)
    cap=body^split_plane(.081);carrier=body-split_plane(-.081)
    # Hidden tongue under the blue bridge joins the forward mould to its seat.
    tab=g.box((X+.841*L,-2.5,14.64),(X+.891*L,2.5,16.0))
    cap=cap-tab-tray;carrier+=io.tag(tab,'body')
    carrier=md.Manifold.compose([s for s in carrier.decompose() if abs(s.volume())>1e-6])
    return [('s_blue_cab',carrier,'body'),('s_blue_nose_cap',cap,'body'),
            ('s_blue_underframe',tray,'black'),('s_blue_outer_window',outer,'glass'),
            ('s_blue_inner_window',inner,'glass'),('s_blue_lamp_port',lenses[0],'lamp'),
            ('s_blue_lamp_starboard',lenses[1],'lamp'),('s_blue_rear_screw',rear_end,'black')]
