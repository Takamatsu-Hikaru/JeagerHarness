"""Build the x03 flanking launch towers and folding umbilicals in their SfM gauge."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

import json
import math
import random
from pathlib import Path
import bpy
from mathutils import Vector, Matrix, Euler

ROOT = Path(r"D:\Craft\projects\shot-replica")
SHOT = ROOT / "shots/x03_platform"
MID = 271
NAME = "x03_gantry"
TRACE = SHOT / "r2_geometry.json"
DARK, GREY, LIGHT = (0.07, 0.08, 0.078), (0.155, 0.168, 0.163), (0.52, 0.51, 0.46)
keys = json.loads((SHOT / "sfm/keys_0.json").read_text())
keys = {k["f"]: k for k in keys}
key = keys[MID]
rot = Euler(tuple(math.radians(a) for a in key["rot"])).to_matrix()
eye = Vector(key["loc"])
forward = rot @ Vector((0, 0, -1))
right = rot.col[0]
up = rot.col[1]
focal = key["lens"] * 1280 / 36
reference = json.loads(TRACE.read_text()) if TRACE.exists() else {}
geometry = reference.get("lines", {})
anchors = reference.get("anchors", {})

def unproject(px, z, frame=MID):
    k = keys[frame]
    ori = Euler(tuple(math.radians(a) for a in k["rot"])).to_matrix()
    return Vector(k["loc"]) + ori @ Vector(((px[0]-640)*z/focal, (282-px[1])*z/focal, -z))

def interp(x, coords):
    if x <= coords[0][0]:
        return coords[0][1]
    for (a, u), (b, v) in zip(coords,coords[1:]):
        if x <= b:
            return u+(v-u)*(x-a)/(b-a)
    return coords[-1][1]

def level_depth(x):
    # Sloped facade seen nearly edge-on on the sunward (right) pillar.
    if x < 400:
        return interp(x,[(-65,85),(10,94),(40,96),(65,98),(100,101),(140,102.6),(177,105)])
    return interp(x,[(1045,88),(1070,85),(1090,81),(1120,79),(1150,76),(1180,73),
                     (1205,66),(1223,55.5),(1269,54),(1360,52)])

def W(x, y, inset=0):
    # x measured at the cabinet sill; +inset is towards the rear.
    lean = .042 if x < 400 else -.052
    d = level_depth(x) + (y-100)*.0095 + inset
    return unproject((x+(y-145)*lean, y), d)

def material(tag, rgb, rough=.66, wear=.45):
    return sr.mat.paint("X03 gantry "+tag, rgb, rough=rough, wear=wear)

def mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    center = sum(verts, Vector())/len(verts)
    me.from_pydata([v-center for v in verts], [], faces)
    me.update()
    ob=bpy.data.objects.new(name,me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location=center
    me.materials.append(mat)
    return ob

def polygon(name, xy, fn, mat, depth=.16):
    pts=[fn(*p) for p in xy]
    vs = pts + [p+(p-eye)*(depth/(p-eye).dot(forward)) for p in pts]
    n=len(pts)
    faces=[list(range(n-1,-1,-1)),list(range(n,2*n))]
    faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return mesh(name,vs,faces,mat)

def rectangle(name,x,y,w,h,inset,mat,depth=.16,cut=0):
    # Subdivide along the changing depth of the facade. A single broad chord
    # would cut in front of recessed hardware at the middle of this sloping wall.
    nx=max(1, math.ceil(w/12))
    ny=max(1, math.ceil(h/55))
    pts=[]
    for row in range(ny+1):
        v=y+h*row/ny
        chamfer=min(cut,w*.22,h*.2) if row in (0,ny) else 0
        for col in range(nx+1):
            pts.append(W(x+chamfer+(w-2*chamfer)*col/nx,v,inset))
    n=len(pts)
    pts.extend([p+(p-eye)*(depth/(p-eye).dot(forward)) for p in pts[:n]])
    fs=[]
    for j in range(ny):
        for i in range(nx):
            k=j*(nx+1)+i
            quad=(k,k+1,k+nx+2,k+nx+1)
            fs.append(tuple(reversed(quad)))
            fs.append(tuple(q+n for q in quad))
    outer=list(range(nx+1))+[j*(nx+1)+nx for j in range(1,ny+1)]
    outer += [ny*(nx+1)+j for j in range(nx-1,-1,-1)]+[j*(nx+1) for j in range(ny-1,0,-1)]
    for u,v in zip(outer,outer[1:]+outer[:1]):
        fs.append((u,v,v+n,u+n))
    return mesh(name,pts,fs,mat)

def rod(name,a,b,r,mat,n=12):
    return sr.geo.tube(name,a,b,r,verts=n,mat=mat)

def curve(name,pts,radius,mat,n=3):
    cu=bpy.data.curves.new(name,'CURVE')
    cu.dimensions='3D'
    cu.resolution_u=3
    cu.bevel_depth=radius
    cu.bevel_resolution=n
    cu.resolution_u=2
    spl=cu.splines.new('POLY')
    spl.points.add(len(pts)-1)
    for p,pos in zip(spl.points,pts):
        p.co=(*pos,1)
    ob=bpy.data.objects.new(name,cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(mat)
    return ob

def tower_walls():
    for tag, a, b, edge, ribs in [
        ("L",-65,175,165,[-15,27,44,75,92,111,128,141,157]),
        ("R",1065,1350,1069,[1075,1099,1113,1135,1153,1161,1184,1200,1211])]:
        rectangle(tag+" structural web",a,-210,b-a,970,2.9,M["shadow"],4.2)
        for j,x in enumerate(ribs):
            w=(3,6,4,8,5,3,6,4,9)[j]
            rectangle(tag+" rolled channel",x,-145,w+2,865,1.6,M["dark"],2)
            rectangle(tag+" channel lip",x+w-2,-145,2.7,865,-.05,M["grey"],1.25)
        # The long edge caps carry broad planar highlights, with narrow side returns.
        strip=12 if tag=="L" else 16
        rectangle(tag+" inner upright",edge-3,-185,strip,935,1.1,M["grey"],2.5)
        rectangle(tag+" inner rail face",edge,-185,strip*.68,935,-.3,
                  M["pale"] if tag=="R" else M["cap"],1.5)
        rectangle(tag+" inner rail groove",edge+strip*.68,-185,3.1,935,.38,M["dark"],1.3)
        for z in (-117,148):
            rectangle(tag+" cabinet floor crossbearer",a,z,b-a-24,6,.2,M["cap"],1.5)
            rectangle(tag+" bearer rim",a,z-1,b-a-24,1.6,.02,M["grey"],.6)
    # Segmented sunlit cladding: narrow, softer warm outer panel above the dark skeleton.
    rectangle("R concrete side backing",1216,-210,162,970,-.55,M["concrete_gap"],2)
    for i,(a,b) in enumerate(zip([-210,-103,-27,22,54,103,160,222,282,331,398,462,529,593,667],
                                 [-103,-27,22,54,103,160,222,282,331,398,462,529,593,667,760])):
        rectangle("R sunlit precast "+str(i),1217,a+.75,160,b-a-1.15,-.84,M["concrete"],1.05)
    rectangle("R flank gasket",1208,-192,8,933,-.58,M["dark"],1)
    rectangle("R polished edge",1213,-192,3.2,933,-.74,M["pale"],.6)

def cabinets():
    for side,x,w,bottom,badge,mat in [
        ("L",44,49,145,66,M["left_cab"]),("R",1128,76,145,1149,M["right_cab"])]:
        rectangle(side+" service cabinet foot",x-4,bottom-3,w+8,10,-.3,M["shadow"],1.5)
        rectangle(side+" service cabinet plinth",x+4,bottom+1,w-14,15,-.7,M["cap"],1.2)
        rectangle(side+" service cabinet back",x-3,-132,w+6,bottom+133,-.45,M["dark"],1.7)
        rectangle(side+" service cabinet door",x,-135,w,bottom+135,-1.15,mat,1.2,cut=1.7)
        h=88 if side=="L" else 74
        if side=="L":
            rectangle("L separate control housing",-14,-130,55,276,-.72,M["dark"],.65)
            rectangle("L access return",8,-62,29,121,-1.12,M["cap"],.2)
            rectangle("L service aperture",10,52,24,46,-1.13,M["dark"],.25,cut=2)
            for by in [65,79,91]:
                rectangle("L vent louvre",11,by,22,2.6,-1.24,M["grey"],.2)
        else:
            rectangle("R outboard door leaf",1166,-136,38,281,-1.50,M["cap"],.32,cut=1)
            rectangle("R lock well",1182,-86,21,111,-1.27,M["dark"],.28,cut=4)
            rectangle("R handle rail",1186,-79,4,97,-1.52,M["cap"],.23,cut=1.2)
            rectangle("R lower cover seam",1177,117,26,2,-1.28,M["shadow"])
        for y in (h-21,h+28):
            hx=badge+25 if side=="L" else x-15
            rectangle(side+" hinge seat",hx,y-4,18,12,-.7,M["dark"],.7,cut=1)
            rectangle(side+" hinge leaf",hx+1,y-1,13,8,-1.34,mat,.48,cut=1.3)
            rod(side+" hinge pin",W(hx+11,y,-1.40),W(hx+11,y+9,-1.40),.14,M["bright"])
        for k in range(2):
            cx=badge+(2*k-1)*2.3
            sign=2*k-1
            pts=[W(cx+sign*(5.2*math.sin(math.pi*t)),h-6+12*t,-1.25) for t in [i/20 for i in range(21)]]
            curve(side+" inspection wreath",pts,.046,M["ink"])
            for j in range(2,17,3):
                t=j/20
                p=pts[j]
                stem=W(cx+sign*(5.2*math.sin(math.pi*t)+1.9),h-7.7+12*t,-1.26)
                rod(side+" laurel leaf",p,stem,.055,M["ink"],7)
        for u,v in [(badge-2,h-2),(badge+2.5,h+2)]:
            rectangle(side+" inspection stamp",u,v,3.1,2,-1.27,M["ink"],.07)
        for i in range(5):
            rectangle(side+" fine stencil",badge-6+i*3,h+11,1.9,1.3,-1.25,M["ink"],.07)
        for u in [x+4,x+w-5]:
            for v in [-41,22,124,139]:
                rod(side+" panel screw",W(u,v,-1.18),W(u,v,-1.26),.053,M["dark"],8)

def wall_equipment():
    rng = random.Random(21)
    for tag, x0 in [("L",16),("R",1090)]:
        for j in range(6):
            x=x0+j*(13 if tag=="L" else 15)
            y0=158+rng.randrange(5,28)
            y1=490+rng.randrange(30,71)
            rectangle(tag+" inset electronics bay",x,y0,10,y1-y0,1.85,M["shadow"],.8,cut=3)
            for n in range(3):
                cx=x+1.3+n*2.1
                pts=[W(cx+4,y0+1,1.22),W(cx+1,y0+3,1.16),W(cx,y0+8,1.14),W(cx,y1,1.14)]
                curve(tag+" vertical conduit",pts,.055 if n!=1 else .10,M["tube"])
                for v in (y0+44,y0+109,y0+191):
                    rectangle(tag+" cable clamp",cx-1.1,v,2.8,2,1.01,M["grey"],.25)
            if j%2==0:
                rectangle(tag+" local motor cover",x-2,y0+14,15,32,1.05,M["cap"],1,cut=2)
                for n in range(6):
                    rectangle(tag+" ventilator slat",x,y0+20+3*n,10,1.2,.91,M["dark"],.26)
        pts=[W(x0+8,455,.85),W(x0+41,379,.85),W(x0+44,365,.85)]
        for a,b in zip(pts,pts[1:]):
            rod(tag+" inner diagonal brace",a,b,.21,M["cap"])
        loc=W(x0-11,26,-.2)
        appliance=sr.kit.hull_block((1.18,.48,3.7),seed=14,markings=False,dirty=True,
                                    name=tag+" instrument cassette",loc=loc)
        for i in range(len(appliance.data.materials)):
            appliance.data.materials[i]=M["cap"] if i%2 else M["grey"]
        # Cast-iron shoulder carriage is the visible triangular bracket behind the linkage.
def marker(name,point,parent=None):
    obj=bpy.data.objects.new("gantry attachment "+name,None)
    bpy.context.scene.collection.objects.link(obj)
    obj["x03_attachment"]=name
    obj.location=point
    if parent:
        bpy.context.view_layer.update()
        obj.parent=parent
        obj.matrix_parent_inverse=parent.matrix_world.inverted()
    return obj

def traced_architecture():
    for tag in ["L","R"]:
        lip = [Vector(x) for x in geometry["tower_"+tag+".inner"]]
        s=-1 if tag=="L" else 1
        # Extend the segmented guide casting past the crop. Its inner border follows the traced step.
        lip=[lip[0]+(lip[0]-lip[1])*2]+lip+[lip[-1]+(lip[-1]-lip[-2])*3]
        vs=[]
        for p in lip:
            vs.extend([p, p+right*s*.48-forward*.12,p+right*s*.79+forward*.50,p+forward*.49])
        fs=[]
        for i in range(len(lip)-1):
            for j in range(4):
                fs.append((i*4+j,i*4+(j+1)%4,(i+1)*4+(j+1)%4,(i+1)*4+j))
        mesh(tag+" traced column nose",vs,fs,M["pale"] if tag=="R" else M["cap"])
        base=[Vector(x) for x in geometry["tower_"+tag+".cabinet_base"]]
        rod(tag+" traced cabinet sill",*base,.085,M["cap"])
        if tag=="R":
            for n,p in zip(["tower_R.cabinet_left","tower_R.cabinet_right"],base):
                marker(n,p)
        val=(66,86) if tag=="L" else (1149,75)
        marker("tower_"+tag+".emblem", W(*val,-1.25))

def point(name,f=MID):
    if name.endswith(".lug") and f!=MID:
        # The head of the stay is pinned to the lifting tube. Past 271 the
        # optical track jumps onto the thin background cable on the left.
        side=name[0]
        p0,p1=[point("arm_"+side+"."+n) for n in ("mount","elbow")]
        s,e=[point("arm_"+side+"."+n,f) for n in ("mount","elbow")]
        local=oriented(p0,p1).inverted()@(point(name)-p0)
        local.z*=(e-s).length/(p1-p0).length
        return s+oriented(s,e)@local
    moving=reference["moving"].get(name)
    if moving is not None:
        return Vector(moving[str(f)])
    return Vector(reference["points"][name])

def oriented(q0,q1):
    axis=(q1-q0).normalized()
    side=forward-axis*axis.dot(forward)
    side.normalize()
    lift=side.cross(axis)
    return Matrix((side,lift,axis)).transposed().to_quaternion()

def track_group(tag,objects,a,b,anchor_defs=()):
    # Put the rest mesh in an actual joint-centred local frame. Animation changes its
    # orientation and longitudinal extension; followers inherit the transformation.
    bpy.context.view_layer.update()
    mesh_obj=sr.geo.join(objects,tag)
    bpy.context.view_layer.update()
    p0,p1=point(a),point(b)
    q=oriented(p0,p1)
    rest=Matrix.Translation(p0) @ q.to_matrix().to_4x4()
    mesh_obj.data.transform(rest.inverted()@mesh_obj.matrix_world)
    mesh_obj.matrix_world=rest
    for nm in anchor_defs:
        marker(nm,point(nm),mesh_obj)
    mesh_obj.rotation_mode="QUATERNION"
    old=None
    for fr in range(255,294):
        s,e=point(a,fr),point(b,fr)
        q=oriented(s,e)
        if old:
            q.make_compatible(old)
        mesh_obj.location=s
        mesh_obj.rotation_quaternion=q
        mesh_obj.scale=(1.,1.,(e-s).length/(p1-p0).length)
        for field in ("location","rotation_quaternion","scale"):
            mesh_obj.keyframe_insert(field,frame=fr)
        old=q.copy()
    return mesh_obj

def taper(name,a,b,sections,mat,sides=20):
    direction=(b-a).normalized()
    u=direction.cross(forward).normalized()
    v=direction.cross(u)
    pts=[a+(b-a)*t+radius*(u*math.cos(i*math.tau/sides)+v*math.sin(i*math.tau/sides))
         for t,radius in sections for i in range(sides)]
    faces=[list(range(sides-1,-1,-1)),list(range((len(sections)-1)*sides,len(pts)))]
    faces += [(k*sides+j,k*sides+(j+1)%sides,(k+1)*sides+(j+1)%sides,(k+1)*sides+j)
              for k in range(len(sections)-1) for j in range(sides)]
    return mesh(name,pts,faces,mat)

def bearing(parts,p,r,pin_depth):
    parts.append(rod("cast hinge cheeks",p+forward*pin_depth*.45,p-forward*pin_depth*.45,r,M["dark"],24))
    parts.append(rod("pin thrust washer",p-forward*pin_depth*.43,p-forward*pin_depth*.52,r*.77,M["grey"],24))
    parts.append(rod("pin head",p-forward*pin_depth*.50,p-forward*pin_depth*.59,r*.39,M["bolt"],12))

def arm_links(tag):
    pre="arm_"+tag+"."
    a,b,c,low=[point(n) for n in [pre+"mount",pre+"elbow",pre+"claw",tag+".brace"]]
    scale=(b-a).length/(268 if tag=="L" else 267)
    toward=1 if tag=="L" else -1
    upper=(b-a).cross(forward).normalized()
    if upper.z<0: upper.negate()
    objs=[]
    def path(t,v=0,z=0):
        return a+(b-a)*t+upper*v*scale-forward*z*scale
    # Small neck, shoulder casting, long barrel and exposed ram. Diameters from the edge trace.
    objs.append(taper(tag+" socket forge",a,b,[(0,8*scale),(.055,9*scale),(.15,5.8*scale),
                                                (.18,6*scale),(.205,4.4*scale)],M["dark"]))
    objs.append(taper(tag+" telescoping outer cylinder",a,b,
                      [(.16,6.0*scale),(.19,9.6*scale),(.235,14.4*scale),(.31,12.1*scale),
                       (.59,13.4*scale),(.70,14.3*scale),(.755,12.8*scale),(.775,10.4*scale)],M["arm"]))
    objs.append(taper(tag+" exposed piston",a,b,[(.74,8.0*scale),(.765,8.6*scale),
                                                (.935,8.4*scale),(.97,6.7*scale),(.99,6*scale)],M["piston"]))
    for t,r in [(.20,10.9),(.244,15.1),(.305,12.8),(.68,15.2),(.765,12.8),(.93,9.8)]:
        objs.append(rod(tag+" barrel packing collar",path(t),path(t+.012),r*scale,
                        M["dark"] if t<.25 or t==.765 else M["bright"],20))
    bearing(objs,a,8.3*scale,17*scale)
    bearing(objs,b,9.6*scale,20*scale)
    objs.append(rod(tag+" tension rod",path(.16,-10,4),path(.92,-10,4),1.25*scale,M["bolt"]))
    objs.append(rod(tag+" tension sleeve",path(.28,-10,4),path(.67,-10,4),3.5*scale,M["dark"]))
    route=[path(.21,8,3),path(.23,11,4),path(.43,13,4),path(.57,16,5),path(.60,16,5),
           path(.62,13,5),path(.63,7,4)]
    for p0,p1 in zip(route,route[1:]):
        objs.append(rod(tag+" hydraulic supply line",p0,p1,1.45*scale,M["hose"],8))
    # Two forged cheeks connect the stay pin to the top of the lifting barrel.
    lg=point(tag+".lug")
    poly=[path(.39,7),lg+right*1.6*scale+up*6*scale,lg+right*5*scale+up*4*scale,path(.53,10)]
    for off in [-4,4]:
        pp=[v+forward*off*scale for v in poly]
        vv=pp+[v+forward*scale for v in pp]
        objs.append(mesh(tag+" suspension lug cheek",vv,[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),
                                                        (2,6,7,3),(3,7,4,0)],M["grey"]))
    track_group(tag+" telescopic upper boom",objs,pre+"mount",pre+"elbow",[pre+"mount",pre+"elbow"])
    # The carriage slides down the flanking jamb. Side plates taper from the broad lower hinge.
    objs=[]
    u=(a-low).normalized()
    edge=right*toward
    shape=[a-edge*9*scale,a+edge*2*scale,a-u*19*scale+edge*2*scale,
           a-u*49*scale+edge*18*scale,low+edge*15*scale,low-edge*8*scale]
    vv=shape+[p+forward*8*scale for p in shape]
    n=len(shape)
    objs.append(mesh(tag+" forged traveling carriage",vv,[list(range(n-1,-1,-1)),list(range(n,2*n))]
                     +[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],M["dark"]))
    for j in range(7):
        p=a.lerp(low,(j+1)/9)
        objs.append(rod(tag+" casting stiffener",p-edge*6*scale-forward*.12,
                        p+edge*(3+j)*scale-forward*.12,1.05*scale,M["cap"],8))
    objs.append(rod(tag+" fixed gusset bar",a-u*51*scale,a+edge*43*scale-u*24*scale,3.8*scale,M["dark"]))
    track_group(tag+" traveling wall carriage",objs,pre+"mount",tag+".brace")
    objs=[]
    bearing(objs,c,10*scale,19*scale)
    for o in [-6,6]:
        objs.append(taper(tag+" toggle clevis",b+forward*o*scale,c+forward*o*scale,
                          [(0,5.8*scale),(.17,7*scale),(.53,5.1*scale),(1,7.2*scale)],M["arm"],10))
    ax=(c-b).normalized()
    sideways=right*toward
    # Forged rectangular end effector with two jaw steps, proud cheek bolts
    # and a projecting black contact shoe toward the car.
    p=b.lerp(c,.54)
    outline=[p+sideways*x*scale+ax*y*scale-forward*6.8*scale for x,y in
             [(-8,-10),(-4,-13),(10,-12),(13,-8),(12,-2),(8,0),(12,4),
              (10,13),(-2,16),(-10,11),(-8,4),(-12,-2)]]
    vv=outline+[v+forward*15*scale for v in outline]
    nv=len(outline)
    faces=[list(range(nv-1,-1,-1)),list(range(nv,2*nv))]
    faces += [(i,(i+1)%nv,(i+1)%nv+nv,i+nv) for i in range(nv)]
    objs.append(mesh(tag+" stepped end effector casting",vv,faces,M["arm"]))
    for v in [-6,6]:
        center=p+ax*v*scale+sideways*.27
        objs.append(rod("end effector cheek bolt",center-forward*6.9*scale,
                        center-forward*7.9*scale,2.3*scale,M["dark"],8))
    pad=p+sideways*11*scale+ax*4*scale
    objs.append(rod("clamp contact shoe",pad-ax*7.2*scale,pad+ax*7.2*scale,3.9*scale,M["hose"],6))
    track_group(tag+" knuckle",objs,pre+"elbow",pre+"claw",[pre+"claw"])
    # A second thinner telescopic assembly tracks from the wall to the lower toggle point.
    objs=[]
    objs.append(taper(tag+" bottom jack",low,c,[(0,7*scale),(.10,8.5*scale),(.62,8.5*scale),(.66,7.7*scale),
                                               (.68,5.8*scale)],M["arm"],12))
    objs.append(taper(tag+" bottom ram",low,c,[(.64,5*scale),(.70,5.3*scale),(.94,4.5*scale),(1,6.3*scale)],
                      M["piston"],16))
    for t,r in [(.055,9),(.63,9.1),(.77,5.5),(.87,6.2)]:
        objs.append(rod(tag+" compression fitting",low.lerp(c,t),low.lerp(c,t+.018),r*scale,M["dark"],14))
    bearing(objs,low,8.4*scale,18*scale)
    track_group(tag+" lower telescopic link",objs,tag+".brace",pre+"claw")

def arm_reeving(tag):
    a,b=[point(tag+n) for n in [".stay",".lug"]]
    ext=a+(a-b)*1.8
    k=(a-b).length/170
    cable=[rod(tag+" stay",ext,b,3.8*k,M["cable"],14),
           rod(tag+" upper sheathing",ext,a+(b-a)*.035,5.9*k,M["sheath"],14)]
    track_group(tag+" inclined upper stay",cable,tag+".stay",tag+".lug")
    # Flexible link through the successive hose trace positions. Cubic interpolation makes a continuous sag.
    nodes=[tag+".hose"+str(i) for i in range(6)]
    def spline_points(f):
        pts=[point(n,f) for n in nodes]
        joint=point("arm_"+tag+".claw",f)
        if tag=="L":
            pts.extend([pts[-1].lerp(joint,.72)-up*.12,joint])
        else:
            pts.insert(0,joint)
        out=[]
        for j in range(len(pts)-1):
            p0=pts[max(0,j-1)]; p1=pts[j]; p2=pts[j+1];p3=pts[min(len(pts)-1,j+2)]
            for i in range(5):
                t=i/5
                out.append(.5*(2*p1+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t**3))
        return out+[pts[-1]]
    ob=curve(tag+" bowed hydraulic return",spline_points(MID),2.6*k,M["hose"],2)
    spline=ob.data.splines[0]
    # Keys on curve vertices are stored on the Curve datablock and copied with the library.
    for f in range(255,294,2):
        for p,v in zip(spline.points,spline_points(f)):
            p.co=(*v,1)
            p.keyframe_insert("co",frame=f)

def sill_platform():
    # Opposite rails are visible behind/below the pod bellies at the lower crop.
    for j,(depth,y) in enumerate([(130,577),(110,608)]):
        p=unproject((190,y),depth); q=unproject((1050,y+7),depth)
        sr.kit.truss_beam(p,q,1.15,seed=21+j,name="launch cradle lattice",bays=16)
        rod("cradle lip",p+up*.68,q+up*.68,.23,M["cap"])
    pts=[unproject((x,y),z) for x,y,z in [(-65,606,110),(1340,615,110),(1320,575,130),(-54,566,130)]]
    mesh("platform deck",pts,[(3,2,1,0)],M["dark"])
    # Narrow parallel shrouds behind the principal L lifting stay.
    for i,(x0,x1,depth) in enumerate([(271,315,184),(315,356,215)]):
        a=unproject((x0,-10),depth); b=unproject((x1,170),depth)
        rod("distant stay wire",a+(a-b)*.9,b,.21,M["cable"],8)
        # The shore-side supports continue to the deck behind the apron.
        foot=b-up*19
        sr.kit.truss_beam(foot,b,.97,seed=i+42,name="background guy tower",bays=7)
        sr.geo.box("guy tower cap",(1.7,1.2,.65),loc=b-up*.22,mat=M["cap"])
        rod("distant anchorage socket",b+(a-b)*.03,b,.49,M["cap"],10)

sr.scene.reset("x03_platform",255,293)
M={
    "dark":material("structural graphite",DARK),
    "shadow":material("recess",(.052,.064,.061),.77),
    "cap":material("structural grey",(.12,.141,.137)),
    "grey":material("raised iron",GREY),
    "pale":material("worn edge silver",(.39,.39,.34)),
    "concrete":material("aged concrete",(.63,.57,.43),.91,.76),
    "concrete_gap":material("cladding reveal",(.36,.33,.26),.85),
    "left_cab":material("left enamel",(.22,.245,.227),.56,.63),
    "right_cab":material("right enamel",(.47,.49,.44),.56,.63),
    "ink":material("worn stencil",(.065,.069,.061)),
    "bright":material("rubbed steel",(.32,.32,.29),.39),
    "tube":material("conduits",(.151,.164,.154)),
    "bolt":sr.mat.metal_bright("X03 gantry fasteners",rough=.41),
    "arm":sr.mat.hull_grey("X03 hydraulic casing",value=.28,wear=.53),
    "piston":material("chromed ram",(.42,.42,.37),.32),
    "hose":material("rubber hose",(.072,.078,.071),.62),
    "cable":material("tension wires",(.185,.193,.174),.54),
    "sheath":material("sleeved suspension wires",(.37,.37,.30),.72)
}
tower_walls()
cabinets()
wall_equipment()
traced_architecture()
for tag in ["L","R"]:
    arm_links(tag)
    arm_reeving(tag)
sill_platform()
bpy.context.scene.frame_set(MID)
objects=list(bpy.context.scene.objects)
sr.asset.save(sr.geo.collection(NAME,objects),NAME)
