"""Blue Ressha foot shell. Dimensions are in the finished train's millimetres.

The heel is +X. The exposed screw and the blind toe bore both face +Y.
Only the internal fold envelope and the underfoot rails come from the R9 assembly.
"""
import importlib.util
import json
from pathlib import Path

import manifold3d as md
import numpy as np
from scipy.interpolate import PchipInterpolator

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
R9 = ROOT / "notes/nose3/N3C/assembly"
spec = importlib.util.spec_from_file_location("blue_foot_r9_geometry", HERE.parent/"assembled/geometry.py")
geo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(geo)
M, CS = md.Manifold, md.CrossSection
MAT = list(json.loads((ROOT.parent/"toq-oh/export/scene_green_C5/scene.json").read_text(encoding="utf8"))["materials"])
ID = {v:50000+i for i,v in enumerate(MAT)}
PIN_X, PIN_Z = geo.PIN[[0,2]]
STATIONS = np.array([-29,-25,-21,-16,-12,-7,0,8,16,23,29,36,44,52.5])

def curve(values):
    fit = PchipInterpolator(STATIONS, values)
    return lambda x:fit(np.clip(x,STATIONS[0],STATIONS[-1]))

outer_width = curve([12.6,13.2,14.0,15.25,16.05,16.85,17.7,18.60,19.20,19.43,19.50,19.50,19.47,19.43])
crown = curve([10.50,13.2,17.60,22.3,25.9,29.25,33.05,36.65,39.25,40.72,40.95,40.75,40.55,40.45])
blue_edge = curve([9.45,11.10,13.62,16.5,18.6,20.8,23.9,26.8,29.1,30.65,31.35,31.70,31.70,31.55])
white_edge = curve([9.10,10.49,11.86,13.37,14.65,15.95,17.66,19.05,19.79,20.05,20.14,20.12,20.05,18.36])
sill = curve([8.72,9.9,10.48,11.52,12.45,13.29,14.39,15.34,15.91,16.16,16.19,16.18,16.18,16.11])
reveal = curve([.60,.85,1.06,1.12,1.0,.74,.45,.27,.14,.075,.065,.065,.065,.065])
V = np.array([0.,.16,.34,.52,.63,.72,.80,.87,.93,.97,1.])
DEFLECTION = np.array([0.,.018,.043,.078,.119,.188,.296,.445,.635,.798,1.])

def roof(x,y,hinge_shoulders=True):
    t=np.minimum(1.,np.abs(y)/np.maximum(.1,outer_width(x)-reveal(x)))
    ridge=(.60+1.85*blend(-29.,-23.1,x))*(1.-blend(-17.8,-10.2,x))*np.maximum(0.,1.-t/.91)
    turn=np.interp(t,V,DEFLECTION)
    if hinge_shoulders:
        # The short, nearly full-width crown flanking the hinge still carries
        # the side silhouette through the transverse cut-out in the centre.
        near=blend(.5,9.,x)*(1.-blend(19.,30.,x))
        shoulder=np.interp(t,[0,.5,.72,.82,.865,.90,.935,.97,1.],
                             [0,.016,.041,.060,.083,.155,.32,.63,1.])
        turn=turn+near*(shoulder-turn)
    return crown(x)-(crown(x)-blue_edge(x))*turn+ridge

def side_y(x,z):
    """Outer skin at an XZ point, used for side moulding rather than a flat decal."""
    w=outer_width(x)
    rate=np.clip((crown(x)-z)/np.maximum(.1,crown(x)-blue_edge(x)),0,1)
    # The flank tooling is sampled on the same compound crown as the shell.
    low=np.zeros_like(rate);high=np.ones_like(rate)
    for _ in range(13):
        middle=(low+high)/2
        above=roof(x,middle*(w-reveal(x)))>z
        low=np.where(above,middle,low);high=np.where(above,high,middle)
    above=.5*(low+high)*(w-reveal(x))
    below=w-reveal(x)*np.clip((z-blue_edge(x)+.82)/.82,0,1)
    return np.where(z>=blue_edge(x),above,below)

def poly(points):
    p=np.asarray(points,float)
    if np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1))<0:p=p[::-1]
    return CS([p.copy()])

def rect(a,b,c,d,r=0):
    s=CS.square((b-a-2*r,d-c-2*r)).translate((a+r,c+r))
    return s.offset(r,circular_segments=16) if r else s

def turn_mirror(path):
    d=np.load(path)
    return M(md.Mesh(np.array(d['v'],np.float32,order='C'),np.array(d['f'],np.uint32,order='C'))).mirror((0,1,0))

def tag(s,material):
    if s.is_empty():return s
    m=s.to_mesh64()
    return M(md.Mesh64(np.array(m.vert_properties[:,:3],np.float64,order='C'),
                       np.array(m.tri_verts,np.uint64,order='C'),
                       face_id=np.full(len(m.tri_verts),ID[material],dtype=np.uint32)))

def union(parts):
    return M.batch_boolean(list(parts),md.OpType.Add)

def cap_x(y):
    # Seen from the front the short cap has a shallow peak and returns round both lamp corners.
    return -23.48+.028*np.abs(y)+.0055*np.asarray(y)**2

def tip_x(y):
    return -28.25+.065*np.abs(y)+.0135*np.asarray(y)**2

def forward_of(bound,offset=0):
    ys=np.linspace(-23,23,91)
    return poly([(-42,-23),*[(bound(y)+offset,y) for y in ys],(-42,23)]).extrude(65)

def skin():
    ts=np.r_[-V[:0:-1],V]
    rows=[]
    for x in np.linspace(-29,52.5,158):
        w=outer_width(x); b=blue_edge(x); t=white_edge(x); low=sill(x)+.055
        yy=(w-reveal(x))*ts
        row=[(x,y,roof(x,y)) for y in yy]
        cheek=[(w-.38*reveal(x),max(t+.06,b-.37)),(w,max(t+.035,b-.82)),(w-.005,t),(w-.09,low+.16),(w-.15,low)]
        row.extend((x,y,z) for y,z in cheek)
        row.extend((x,-y,z) for y,z in reversed(cheek))
        rows.append(row)
    n=len(ts)
    def material(edge):
        if edge<n-1:return ID['body']
        if edge in (n+1,n+2,n+3,n+5,n+6,n+7):return ID['white'] if edge in (n+2,n+3,n+5,n+6) else ID['grey']
        return ID['grey']
    return geo.skin(rows,material)

def apron():
    rows=[]
    for x in np.linspace(-29,52.5,102):
        w=outer_width(x)+.11;s=sill(x)-.045
        floor=float(np.interp(x,[-29,-24,-10,5,36,52.5],[7.85,6.20,5.56,5.15,5.13,5.14]))
        rows.append([(x,-w+.26,s),(x,w-.26,s),(x,w,s-.29),(x,w-.04,floor+.65),(x,w-.46,floor),
                     (x,-w+.46,floor),(x,-w+.04,floor+.65),(x,-w,s-.29)])
    return geo.skin(rows)

def cowl_seat(gap):
    """Receiver falls into the centre of the grey cheek but meets the visible blue lip at the wall."""
    rows=[]
    for x in np.linspace(-30,54,129):
        y=np.linspace(-22,22,49)
        w=outer_width(x)-reveal(x)
        fall=min(1.9,.34*(blue_edge(x)-sill(x)))
        z=blue_edge(x)+gap-fall*np.clip(1-(np.abs(y)/w)**4,0,1)
        rows.append([(x,float(a),float(b)) for a,b in zip(y,z)]+[(x,22,-3),(x,-22,-3)])
    return geo.skin(rows)

def shell_plate(cs, high, depth, base=roof, step=1.0):
    """A closed plate whose top and underside follow the same crowned surface."""
    if cs.is_empty():return M()
    solid=cs.extrude(1.).refine_to_length(step)
    def warp(v):
        x,y,q=v.T
        h=high(x,y) if callable(high) else high
        thick=depth(x,y) if callable(depth) else depth
        v[:,2]=base(x,y)+h-thick+q*thick
        return v
    return solid.warp_batch(warp)

def wall_plate(cs, side, lo, hi):
    s=cs.extrude(1.).refine_to_length(.85)
    def warp(v):
        x,z,q=v.copy().T
        v[:,0]=x;v[:,1]=side*(side_y(x,z)+lo+q*(hi-lo));v[:,2]=z
        return v
    # Warping swaps the vertical and longitudinal coordinates (one reflection on +Y).
    if side==1:
        s=s.mirror((0,0,1)).translate((0,0,1))
        def orient(v):
            x,z,q=v.copy().T
            v[:,0]=x;v[:,1]=side*(side_y(x,z)+hi-q*(hi-lo));v[:,2]=z
            return v
        return s.warp_batch(orient)
    return s.warp_batch(warp)

def door_colours(piece):
    """Keep the moulded door's colours continuous with the curved sill, belt and crown."""
    xx=np.linspace(20.,36.,25)
    result=[]
    previous=M()
    for level,material in [(sill,'black'),(white_edge,'white'),(blue_edge,'grey')]:
        below=geo.cross_xz([(20.,-5.),(36.,-5.),*[(x,float(level(x))) for x in xx[::-1]]],-23,23)
        result.append(tag((piece ^ below)-previous,material))
        previous=below
    result.append(tag(piece-previous,'body'))
    return union(result)

def pebbled_insert(a,b,c,d,sign):
    # Fine irregular relief is actual geometry, including a flat lip at the perimeter.
    # The short diagonal glints on n07 are broken up by a second, oblique set of facets.
    xs=np.linspace(a,b,1+int((b-a)/.16));zs=np.linspace(c,d,1+int((d-c)/.17))
    x,z=np.meshgrid(xs,zs);j,i=np.indices(x.shape)
    interior=(i>0)&(i<len(xs)-1)&(j>0)&(j<len(zs)-1)
    x=x+interior*.026*np.sin(i*2.03+j*5.62)
    z=z+interior*.027*np.sin(i*4.71-j*2.29)
    taper=np.clip(np.minimum.reduce([x-a,b-x,z-c,d-z])/.21,0,1)
    h=taper*(.035*np.sin(i*1.88+j*1.13)+.016*np.sin(i*3.17-j*1.74)+.012*np.cos(i*.69+j*2.71))
    base=side_y(x,z)
    rows=[]
    for xx,zz,yy,hh in zip(x,z,base,h):
        face=list(zip(xx,sign*(yy-.34+hh),zz))
        back=list(zip(xx,sign*(yy-.60),zz))
        rows.append(face+back[::-1])
    return geo.skin(rows,paired=True)

def door_cassettes(sign, hand, forbidden):
    parts=[]; cuts=[]
    for label,x0,x1,z0,z1,pane_bottom,pane_top in [
            ('aft',28.38,34.36,11.92,34.85,26.87,33.58),
            ('fore',21.63,27.54,13.84,34.46,26.42,33.21)]:
        prefix=hand+'_'+label+'_'
        outer=rect(x0,x1,z0,z1,.24)
        opening=outer.offset(.09,circular_segments=16)
        cuts.append(wall_plate(opening,sign,-.77,.74))
        # A slightly lowered centre makes the moulded edge and stepped lower sill catch light.
        leaf=wall_plate(outer,sign,-.69,.23)
        field=rect(x0+.27,x1-.27,z0+.34,z1-.32,.15)
        leaf=leaf-wall_plate(field,sign,.015,.56)
        for dz in ([.66,1.27] if label=='aft' else [.63]):
            slot=rect(x0+.52,x1-.50,z0+dz,z0+dz+.18,.07)
            leaf=leaf-wall_plate(slot,sign,-.19,.42)
        # The clasp is a short raised lever on one side of a finger recess.
        hx=x0+.39 if label=='aft' else x1-1.82
        hz=24.75 if label=='aft' else 24.42
        cup=rect(hx,hx+1.44,hz,hz+1.52,.16)
        lever=rect(hx+.17,hx+1.18,hz+.84,hz+1.25,.11)
        leaf=(leaf-wall_plate(cup,sign,-.26,.45))+wall_plate(lever,sign,-.28,.30)
        a,b=x0+1.12,x1-1.00
        aperture=rect(a,b,pane_bottom,pane_top,.11)
        frame=aperture.offset(.40,circular_segments=18)
        leaf=leaf-wall_plate(frame.offset(.075,circular_segments=18),sign,-.88,.68)
        ring=wall_plate(frame,sign,-.66,.19)-wall_plate(aperture,sign,-.72,.55)
        # A second bevel land slopes down towards the granular window insert.
        ring=ring-wall_plate(aperture.offset(.125,circular_segments=12),sign,.026,.59)
        inset=pebbled_insert(a+.08,b-.08,pane_bottom+.08,pane_top-.08,sign)
        inset=inset ^ wall_plate(aperture.offset(-.052,circular_segments=16),sign,-.68,-.22)
        parts.extend([(prefix+'door_leaf',door_colours(leaf-forbidden),'grey'),
                      (prefix+'window_rim',door_colours(ring-forbidden),'grey'),
                      (prefix+'side_window',tag(inset-forbidden,'grey_pebble'),'grey_pebble')])
    cuts.append(wall_plate(rect(22.18,33.74,35.12,35.69,.13),sign,-.20,.34))
    return parts,union(cuts)

def bezel_plan():
    half=[(-15.5,0),(-15.0,1.35),(-12.0,4.35),(-9.2,7.05),(-5.6,8.95),
          (-.9,11.15),(3.9,13.43),(8.0,15.20),(9.45,15.95),(15.1,15.95),(15.1,9.82),
          (9.45,9.82),(9.45,0)]
    return poly(half+[(x,-y) for x,y in half[-2:0:-1]])

def facet_plan():
    return poly([(-9.4,0),(-8.8,1.3),(-5.8,4.45),(-2.2,7.6),(1.4,9.0),(6.40,10.24),
                 (6.40,-10.24),(1.4,-9.0),(-2.2,-7.6),(-5.8,-4.45),(-8.8,-1.3)])

def visor_plan():
    # At the middle of the inner window the upper facet ends in a shallow bow.
    # The lower, sharper triangular chin projects in front of that edge.
    ys=np.linspace(-8.65,8.65,31)
    front=[(-2.50+.040*y*y, y) for y in ys]
    return poly([(6.40,-10.24),*front,(6.40,10.24)]).offset(-.09,circular_segments=12).offset(.09,circular_segments=12)

def blend(a,b,v):
    v=np.clip((v-a)/(b-a),0.,1.)
    return v*v*(3.-2.*v)

def raised(x,y):
    # The car-side edge is one line in space. The ridge emerges in front of
    # that line and its low forward chin casts the second V, inside the first.
    half=np.interp(x,[-9.4,-5.8,-2.2,1.4,7.68],[1.4,4.45,7.6,9.,10.24])
    ridge=.55+.60*blend(-9.4,-6.4,x)
    high=.36+ridge*np.maximum(0,1-np.abs(y)/half)
    rear=blend(1.5,6.40,x)
    return (1.-rear)*high+rear*(35.35-window_ground(x,y))

def chin_top(x,y):
    return np.maximum(-.18,raised(x,y)-.68)

def window_ground(x,y):
    # The shield is let down into the sloping body. Its V-shaped lip can cast a
    # shadow in front without lifting a black fin above the blue side silhouette.
    curved=roof(x,y,hinge_shoulders=False)-1.10
    rear=blend(6.,9.1,x)*(1.-blend(9.7,13.1,np.abs(y)))
    return curved+rear*(crown(x)-1.10-curved)-.64*(1.-blend(3.,8.5,x))

def lens_plan(side):
    # Broader at the cap seam; narrow end lies rearwards, at the outside shoulder.
    p=[(cap_x(6.20)+.27,6.20),(cap_x(9.30)+.27,9.30),(cap_x(11.80)+.25,11.80),
       (-18.66,12.02),(-14.35,12.96),(-10.55,13.65),(-10.92,13.24)]
    return poly([(x,side*y) for x,y in p])

def build():
    sweep=turn_mirror(R9/'rotary-clearance-a2fe39b49ce3.npz')
    bore=geo.cylinder_y(PIN_X,PIN_Z,1.56,-19.15,23)
    back_counter=geo.cylinder_y(PIN_X,PIN_Z,3.32,17.5,23)
    front_bore=geo.cylinder_y(-12.65,15.25,2.95,11.30,22)
    holes=union([bore,back_counter,front_bore])
    aft=geo.aft_limit()
    bow=forward_of(tip_x)
    # Keep the moving fork's true landing faces, and carry the flat sill farther towards the toe.
    rails=turn_mirror(R9/'solids/sole_fork.npz') ^ geo.box((-34,-24,-2),(56,24,7.16))
    well=geo.box((-19.0,-13.25,2.5),(43.,13.25,13.98))
    plain=(apron() ^ aft)-bow-well
    sole=(rails+plain)-sweep-holes
    # The fixed A tongue shows through the squared opening, with a black slot on both sides.
    opening=poly([(9.63,-9.42),(12.0,-10.06),(53,-10.06),(53,10.06),(12.0,10.06),(9.63,9.42)]).extrude(48).translate((0,0,24.1))
    inner=geo.box((-17.8,-12.00,3.1),(41,12.00,14.50))
    drilled_stock=((skin() ^ aft)-bow)-sweep-opening-inner
    shell=drilled_stock-holes
    extras=[]
    # The two stepped door leaves straddle the visible countersink only on +Y.
    for sign,hand in [(1,"port"),(-1,"starboard")]:
        doors,tooling=door_cassettes(sign,hand,holes+sweep)
        extras.extend(doors)
        shell=shell-tooling;sole=sole-tooling
    bezel=bezel_plan(); inside=facet_plan();visor=visor_plan() ^ inside
    for side,hand in [(1,'port'),(-1,'starboard')]:
        half=rect(-35,44,.072,23) if side>0 else rect(-35,44,-23,-.072)
        # A real pocket, an outer bevel belt and a stepped inner black brow. All are independently closed.
        cs=bezel ^ half
        shell=shell-tag(shell_plate(cs.offset(.075,circular_segments=16),8.0,8.72,base=window_ground,step=.78),'body')
        footprint=cs.offset(-.02,circular_segments=16)
        body=shell_plate(footprint,.075,.72,base=window_ground)-shell_plate(inside.offset(.12,circular_segments=16),2.0,2.33,base=window_ground)
        body=body-sweep-opening
        lower=shell_plate(inside ^ half,chin_top,lambda x,y:chin_top(x,y)+.25,base=window_ground,step=.62)-sweep-opening
        high=shell_plate(visor ^ half,raised,lambda x,y:raised(x,y)-chin_top(x,y)-.035,base=window_ground,step=.53)-sweep-opening
        lower=lower-high
        body=body-lower-high
        # Each end of the rear window rail surrounds a real black-bottomed slot.
        # The central 19.6-mm opening admits the A hinge throughout its fold.
        ya,yb=sorted((side*10.12,side*15.04))
        slot=rect(9.93,14.70,ya,yb,.22)
        well_cut=shell_plate(slot,.6,1.31,base=window_ground,step=.45)
        body=body-well_cut
        dark_floor=shell_plate(slot.offset(-.07,circular_segments=12),-.57,.14,base=window_ground,step=.44)-sweep-opening
        # Retain the moulded frame. Minute disconnected chips can be produced
        # where the curved floor just grazes the rectangular pocket cutter.
        body=max((body-dark_floor).decompose(),key=lambda component:component.volume())
        extras.append(('outer_V_window_'+hand,body,'pane_recess'))
        extras.append(('hinge_well_floor_'+hand,dark_floor,'black'))
        extras.append(('V_chin_'+hand,lower,'glass'))
        extras.append(('brow_facet_'+hand,high,'glass'))
        lamp=lens_plan(side)
        shell=shell-tag(shell_plate(lamp.offset(.065,circular_segments=20),.62,1.21,step=.68),'body')
        extras.append(('amber_corner_'+hand,shell_plate(lamp.offset(-.035,circular_segments=16),.015,.54,step=.60),'lamp'))
    # A narrow divider reveals a real step at the front of the raised pane.
    seam=geo.box((-35,-.065,7),(60,.065,52))
    shell=shell-seam-tag(union([s for _,s,_ in extras]),'body')
    cap=forward_of(cap_x,-.075); cab_cut=forward_of(cap_x,.12)
    pieces=[('planting_sole',tag(sole,'black'),'black')]
    bonnet=(shell-cab_cut)-tag(cowl_seat(.026),'body')
    cradle=(shell-cab_cut)^tag(cowl_seat(-.028),'grey')
    for side,hand in [(1,'port'),(-1,'starboard')]:
        hp=(0,side,0)
        pieces.append(('bonnet_'+hand,bonnet.trim_by_plane(hp,.03),'body'))
        pieces.append(('cheek_cradle_'+hand,cradle.trim_by_plane(hp,.03),'grey'))
        pieces.append(('short_nose_cap_'+hand,(shell ^ cap).trim_by_plane(hp,.03),'body'))
    annulus=geo.cylinder_y(PIN_X,PIN_Z,3.25,17.58,17.89)-bore
    front_tube=(geo.cylinder_y(-12.65,15.25,2.915,11.53,21)-geo.cylinder_y(-12.65,15.25,2.71,11.40,22))
    front_tube=front_tube ^ drilled_stock.translate((0,-.16,0))
    extras.extend([('axle_recess_liner',annulus,'black'),('toe_socket_liner',front_tube,'black'),
                   ('toe_socket_back',geo.cylinder_y(-12.65,15.25,2.87,11.31,11.52),'black')])
    for name,solid,material in extras:
        pieces.append((name,solid if name.endswith(('door_leaf','window_rim')) else tag(solid,material),material))
    if any(s.is_empty() or s.status()!=md.Error.NoError or s.volume()<=0 for _,s,_ in pieces):
        raise ValueError([(n,str(s.status()),s.volume()) for n,s,_ in pieces if s.is_empty() or s.status()!=md.Error.NoError or s.volume()<=0])
    return pieces
