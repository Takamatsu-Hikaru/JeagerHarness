"""Shared camera-facing details of the EVA sled and the transfer platform."""
from pathlib import Path
import math
import random
import sys
import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree
import sr

BASE=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(BASE/'assets/eva_rig'))

def enamel(name,c,ambient):
    mat=sr.mat.paint(name,c,rough=.46,wear=.32)
    bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs["Emission Color"].default_value=(*c,1)
    bs.inputs["Emission Strength"].default_value=ambient
    return mat

def fairing(carriage,late):
    # Reuse the original stepped side housing. Its mounting plane is .19 behind
    # the soles, at the rear crossmember, which is the carriage mesh's origin.
    from crew import Frame, palette, side_housing
    mats=palette()
    mats['pale']=enamel("UEG ceramic service case",(.115,.145,.14),.075)
    mats['dark']=enamel("UEG stencil and backing",(.018,.026,.027),.04)
    f=Frame(mats)
    for sign in (-1,1):
        side_housing(f,sign)
    # Replace the old jackets on this instance. Their two labels otherwise
    # show through the new lower panel when the camera crosses behind the sled.
    bpy.context.view_layer.update()
    original=Matrix.Translation(Vector((0,-.202,-.076)))@Matrix.Diagonal(Vector((1,.54,.49,1)))
    lookup=KDTree(sum(len(o.data.vertices) for o in f.parts))
    for o in f.parts:
        to_local=original@o.matrix_world
        for v in o.data.vertices:
            lookup.insert(to_local@v.co,0)
    lookup.balance()
    mesh=carriage.data.copy()
    carriage.data=mesh
    bm=bmesh.new();bm.from_mesh(mesh)
    matches=[v for v in bm.verts if lookup.find(v.co)[2]<.0002]
    if not matches: raise RuntimeError("EVA shin housing no longer matches the library")
    bmesh.ops.delete(bm,geom=matches,context='VERTS')
    bm.to_mesh(mesh);bm.free()
    print("[stitch] replaced jacket vertices",len(matches))
    for obj in list(f.parts):
        if obj.name.startswith('label_'):
            f.parts.remove(obj)
            bpy.data.objects.remove(obj,do_unlink=True)
    # The film shows a broad clear stencil field over the detachable lower door.
    for sign in (-1,1):
        f.box("Flush equipment door",(.049,.59,.51),(sign*.69,.324,.404),"pale",.019)
        for yy in (.09,.55):
            f.box("Door latch",(.010,.071,.018),(sign*.717,yy,.205),"dark",.002)
        f.parts.append(sr.geo.label('UEG',.120,(sign*.719,.325,.526),
                                    (90,0,90*sign),mats['dark'],extrude=.0004))
    part=f.finish("Sled | upper pressure-case jackets")
    base=part.matrix_world.copy()
    part.parent=carriage
    fits=[(2424,.535,.49,-.045),(2448,.58,.50,-.019),(2464,.62,.535,-.012),
          (2474,.64,.545,-.012)] if late else [(2475,.64,.545,-.012)]
    for key,sy,sz,rise in fits:
        # The jacket stands proud of the first cover and carries a readable upper stencil.
        trans=Matrix.Translation((0,-.19-.012,rise-.031))
        part.matrix_basis=trans@Matrix.Diagonal(Vector((1.035,sy,sz,1)))@base
        for prop in ('location','rotation_euler','scale'):
            part.keyframe_insert(prop,frame=key)
    if not late:
        part.hide_render=False;part.keyframe_insert('hide_render',frame=2499)
        part.hide_render=True;part.keyframe_insert('hide_render',frame=2500)
    return part

def wall_equipment(wall):
    # Chart uses the surveyed face coordinates of the 2474 bulkhead; its combined
    # mesh is authored in the L5 masked station-camera world, in BOTH shots.
    from rail import Chart, station_camera
    import rail
    rail.BG=station_camera()
    chart=Chart(2474,106)
    shell=enamel("Relay shelf | blue grey enamel",(.10,.15,.15),.105)
    lip=enamel("Relay shelf | worn edges",(.23,.29,.28),.10)
    steel=enamel("Relay shelf | aluminium",(.42,.46,.45),.13)
    dark=enamel("Relay shelf | cable wells",(.018,.027,.026),.06)
    amber=enamel("Relay shelf | safety clips",(.36,.235,.041),.08)
    b=sr.kit._B()
    def plate(x,y,w,h,m,z):
        chart.slab(b,[(x+1,y),(x+w,y+2),(x+w-1,y+h),(x,y+h-2)],.12,m,z)
    def pipe(pts,w,mat,z):
        for p,q in zip(pts,pts[1:]):
            b.tube(chart.pt(*p,z),chart.pt(*q,z),w,mat,10)
    for j,(x,y,w) in enumerate([(458,149,46),(509,149,72),(586,159,53),(645,161,69),(721,171,56)]):
        plate(x-3,y-3,w+6,75,dark,1.85)
        plate(x,y,w,64,shell,2.02)
        for xx in (x+5,x+w-7):
            plate(xx,y+8,2,6,steel,2.15)
            plate(xx,y+50,2,3,lip,2.15)
        if j in (0,3):
            c=chart.pt(x+w*.47,y+27,2.18)
            n=Vector(chart.q[:,2])
            for r,dx,m in ((.84,.23,lip),(.65,.29,dark),(.33,.34,steel)):
                b.tube(c-n*dx,c-n*(dx+.09),r,m,24)
        elif j==1:
            for jj in range(6):plate(x+10,y+13+jj*5,w-19,2,dark,2.16)
        else:
            plate(x+7,y+13,w-14,15,dark,2.18)
            plate(x+12,y+17,w-24,7,lip,2.25)
        plate(x+5,y+65,w*.56,4,amber if j==2 else lip,2.25)
    for i in range(4):
        pipe([(392,255+i*4),(433,259+i*4),(467,242+i*4),(626,250+i*4),
              (654,238+i*4),(759,245+i*4)],.095,dark if i%2 else lip,2.2)
    # A valve actuator hangs below the shelf between the blanket and the sled.
    for x,y,w,h,z,m in [(720,245,88,12,2.1,dark),(740,252,54,15,2.16,lip),
                         (746,265,40,47,2.3,shell),(753,313,29,26,2.33,dark),
                         (743,338,47,10,2.42,shell)]:
        plate(x,y,w,h,m,z)
    for x in (740,789):
        pipe([(x,256),(x-2,304),(x+4,337)],.12,steel,2.56)
    # Two thin jacket seams and a raised longitudinal highlight divide the silver tank.
    for i in (0,1):
        pipe([(127+i*14,102),(115+i*14,293)],.10,steel,3.95)
    obj=b.finish("Transfer bulkhead | sockets, breakers and cable conduits")
    obj.parent=wall
    return obj

def gallery(rig):
    """Braced transfer bridge at the open end, including its underhung valve rack."""
    b=sr.kit._B()
    frame=enamel("Transfer bridge | structural steel",(.058,.084,.091),.15)
    edge=enamel("Transfer bridge | rolled flange",(.13,.16,.16),.13)
    case=enamel("Transfer bridge | equipment casing",(.092,.115,.115),.18)
    pale=enamel("Transfer bridge | reservoir jackets",(.28,.33,.31),.11)
    ink=enamel("Transfer bridge | recesses",(.015,.024,.024),.14)
    yellow=enamel("Transfer bridge | yellow safety bands",(.36,.24,.036),.10)
    # Three members surveyed in the 2475 solve. Built-up channel sections carry
    # diagonal braces, a recessed web, cable ties and silver end fittings.
    for start,end in [((66,11.5,4),(69,12,-6)),((60,12,3),(66,11.5,4)),
                      ((58,14,-8),(68,11,2))]:
        a,d=Vector(start),Vector(end)
        for offset in (-.17,.17):
            off=Vector((offset,0,0))
            b.bar(a+off,d+off,.075,.21,m=edge)
        b.bar(a,d,.28,.07,m=frame)
        slack=(d-a).normalized()*.08
        for j in range(8):
            p=a.lerp(d,j/8)
            b.tube(p-slack,p+slack,.22,m=yellow if j==6 else case,verts=10)
    near=b.finish("EVA platform | lifting channel and stays")
    near.parent=rig
    for f,z in ((2475,0),(2482,.4),(2491,14),(2500,48)):
        near.location.z=z;near.keyframe_insert('location',frame=f)
    b=sr.kit._B()
    # Looking down the 2499 gallery, two diagonal webs meet the lower crossbar.
    for x in (42.6,46.1):
        for yy in (8.8,18.7):
            b.box((.36,.44,10.0),(x,yy,-4.9),m=frame)
        for a,d in [((x,8.8,-.32),(x,18.7,-8.35)),((x,8.8,-8.35),(x,18.7,-8.35))]:
            b.bar(a,d,.47,.56,m=frame)
            b.bar(Vector(a)+Vector((.24,0,.15)),Vector(d)+Vector((.24,0,.15)),.07,.13,m=edge)
    for j in range(5):
        y=10.0+j*1.55
        b.box((.75,1.32,1.25),(46.2,y,-8.95),m=case,bevel=.055)
        b.box((.11,1.15,.33),(46.64,y,-8.85),m=ink)
        b.box((.15,.68,.10),(46.67,y,-8.79),m=edge)
        for k in (-.49,.49):
            b.cyl(.07,.16,(46.7,y+k,-9.38),r=(0,90,0),m=pale,verts=10)
    for x,y,s in ((42,14.8,1),(38,12.1,.74),(32.4,16.8,.78),(28,14.4,.68)):
        b.cyl(s*.76,s*3.8,(x,y,-7.9+s*1.9),m=pale,verts=28)
        for k in (.18,.46,.82,.97):
            b.cyl(s*.81,.12,(x,y,-7.9+s*3.8*k),m=yellow if k==.46 else edge,verts=28)
        b.bar((x,y,-7.8),(x,y-3,-7.8),.2,m=frame)
    rr=random.Random(815)
    for j in range(8):
        x=9+j*4.4
        b.tube((x,9,-4.0),(x+4.4,9,-4.0),.25,m=case)
        b.bar((x,10,-7.6),(x+4.4,10,-7.6),.25,m=edge)
        for k in range(3):
            y=9.9+k*1.14;h=rr.uniform(1.4,3.3)
            b.box((.8,.87,h),(x,y,-7.5+h/2),m=case if k%2 else frame,bevel=.05)
            b.box((.84,.46,.16),(x,y,-7.55+h),m=pale)
    mesh=b.finish("Transfer-end gantry | flange, valve rack and reservoirs")
    mesh.parent=rig
    return mesh

def reflections(rig):
    # Long rectangular sources give narrow grazing highlights on the tank rims,
    # gantry upright, and the cable runs below the deeply shaded roof.
    for name,pos,target,length,width,watts in [
        ("End-face reflection", (66,-12,3),(52,0,-6),15,4,380),
        ("Deck-side return", (24,45,11),(24,14,-6),34,10,3100),
        ("Sill skim",(-36,49,4),(-45,20,-13),80,7,4400)]:
        obj=sr.light.area(name,pos,target,length,watts,(.70,.84,.91))
        obj.parent=rig
        obj.data.shape='RECTANGLE';obj.data.size_y=width
        obj.data.energy=0;obj.data.keyframe_insert('energy',frame=2479)
        obj.data.energy=watts;obj.data.keyframe_insert('energy',frame=2491)

def locker_doors(cube,side):
    """Recessed lift bars in the passing crate. Faces use the existing cube axes."""
    b=sr.kit._B()
    frame=enamel("Crate | rubbed door lip",(.40,.42,.40),.045)
    shell=enamel("Crate | ceramic door",(.24,.265,.25),.045)
    dark=enamel("Crate | shadow in pulls",(.016,.024,.024),.04)
    bright=enamel("Crate | machined grip",(.47,.48,.45),.075)
    for n in (Vector((1,0,0)),Vector((-1,0,0)),Vector((0,1,0)),Vector((0,-1,0))):
        v=Vector((0,0,1));u=v.cross(n)
        axes=Matrix((u,v,n)).transposed()
        def tile(w,h,d,x,y,r,mat,bev):
            b.box((w,h,d),n*(side*.5+r)+u*x+v*y,axes,m=mat,bevel=bev)
        tile(side*.85,side*.84,.08,0,0,.04,frame,.09)
        tile(side*.795,side*.795,.08,0,0,.095,dark,.08)
        tile(side*.774,side*.772,.10,0,0,.15,shell,.085)
        tile(side*.50,side*.30,.06,-.12,.14,.215,dark,.06)
        tile(side*.36,.14,.11,-.12,.33,.255,bright,.04)
        for s in (-1,1):
            tile(.43,.18,.09,s*1.30,1.05,.214,frame,.035)
            tile(.35,.12,.06,s*1.27,-1.12,.209,dark,.022)
    obj=b.finish("Passing cargo | inset locker doors")
    obj.parent=cube
    return obj

