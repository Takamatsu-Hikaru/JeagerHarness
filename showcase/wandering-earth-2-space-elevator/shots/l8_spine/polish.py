"""Shot-specific material, machinery and continuity corrections for the spine pass."""
import math
from pathlib import Path
import random

import bpy
from mathutils import Euler, Matrix, Vector
import sr

HERE=Path(__file__).resolve().parent
CABLE_PREFIXES=("Service rail","Tension cable","Foreground wrapped")
CABLE_TINT=(.88,.94,1.0)


def cables(scene):
    # The surveyed tracks already encode peak brightness. Restrict that response to one facet.
    for mat in bpy.data.materials:
        if not mat.name.startswith("Rail / "): continue
        bs=mat.node_tree.nodes["Principled BSDF"]
        bs.inputs["Base Color"].default_value=(.005,.008,.009,1)
        bs.inputs["Specular IOR Level"].default_value=.095
        mult=.50 if "polished" in mat.name else .145
        remap=next(n for n in mat.node_tree.nodes if n.type=="MAP_RANGE")
        for k in ("To Min","To Max"): remap.inputs[k].default_value *=mult
    for ob in scene.objects:
        if not ob.name.startswith(CABLE_PREFIXES): continue
        # The Y-axis is longitudinal. Read the transverse scale at the first full visible sample.
        scales=next((c for c in sr.util.fcurves_of(ob) if c.data_path=="scale" and c.array_index==1),None)
        if not scales: continue
        depth=max((k.co.y for k in scales.keyframe_points if k.co.x>=2805),default=20)*3506/370
        attenuation=max(.40,min(1.04,1.18-depth/1150))
        col=ob.color[:]
        base=(col[0]+col[1]+col[2])/3
        ob.color=tuple(base*attenuation*c for c in CABLE_TINT)+(1,)
        width=.99 if depth<210 else max(.74,.98-depth/2400)
        ob.delta_scale=(width,1,width)


def live(scene,prefix):
    return next(o for o in scene.objects if o.name.startswith(prefix))


def finish(name,rgb,rough,bounce=0,metal=.3):
    mat=sr.mat.paint(name,rgb,rough=rough,wear=.46)
    bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs["Emission Color"].default_value=(*rgb,1)
    bs.inputs["Emission Strength"].default_value=bounce
    return mat


def gated(ob,start,end):
    for f,hidden in ((start-1,True),(start,False),(end,False),(end+1,True)):
        ob.hide_render=hidden
        ob.keyframe_insert("hide_render",frame=f)


def ring_hardware(scene):
    ivory=finish("Rim | warm ceramic",(.78,.79,.71),.38,1.05)
    zinc=finish("Rim | oxidised fitting",(.25,.29,.28),.44,.32)
    dark=finish("Rim | recess",(.021,.027,.028),.45,.06)
    silver=finish("Rim | bare turned edge",(.83,.90,.88),.25,2.9)
    window=sr.mat.emit("Rim | reflected window",(.49,.61,.58),1.42)
    rng=random.Random(2841)
    def at(r,a,z): return Vector((r*math.cos(a),r*math.sin(a),z))
    for name,start,end,near in (("Outer segmented",2827,2860,False),("Inner transfer",2847,2876,True)):
        mesh=live(scene,name)
        b=sr.kit._B()
        for i in range(46):
            # Aft starboard and near port pick up reflections; other angles have short dark maintenance covers.
            a=(i+rng.uniform(-.18,.18))*math.tau/46
            deg=math.degrees(a)
            lit=(102<deg<239 or deg<24 or deg>335)
            thickness=rng.uniform(1.8,4.8)
            length=rng.uniform(13,59)
            r=rng.uniform(561,598); z=rng.uniform(3,7)
            facing=rng.choice((ivory,zinc,silver)) if lit else zinc
            b.box((rng.uniform(7,23),length,thickness),at(r,a,z),(0,rng.uniform(-7,7),deg),facing)
            if lit and i%4:
                b.bar(at(r+8,a-.038,z+2),at(r+8,a+.039,z+2),3.5,2.8,silver if i%3==0 else ivory)
            if i%3==0 or lit and i%5==1:
                h=rng.uniform(7,23)
                b.box((23,30,h),at(579,a,z+h/2),(0,0,deg),facing,bevel=2.2)
                b.box((25,32,2.7),at(579,a,z+h+1.5),(0,0,deg),ivory if lit else zinc)
                for sign in (-1,1):
                    b.box((1.6,20,h*.42),at(579+sign*12.3,a,z+h*.54),(0,0,deg),dark)
                    b.box((1.8,12,h*.17),at(579+sign*13.2,a,z+h*.66),(0,0,deg),window if lit else zinc)
            if near and (130<deg<268):
                b.box((19,length*1.5,4),at(632,a,-126),(0,-4,deg),ivory if i%3 else silver)
            if lit:
                for k in range(rng.randint(2,5)):
                    aa=a+rng.uniform(-.045,.045)
                    b.box((3.5,rng.uniform(2,9),3.3),at(612,aa,-10-rng.uniform(1,22)),(0,0,deg),window if k==0 else zinc)
        # Nested return on the lower port quadrant of the second gallery.
        if near:
            for j in range(25):
                a=math.radians(142+4*j)
                b.bar(at(680,a,-181),at(680,a+.066,-181),12,6,silver if j%7 in (0,1,2) else zinc)
                if j%3==0:b.bar(at(635,a,-121),at(680,a,-181),7,5,zinc)
        ob=b.finish(name+" | sunward window banks and sill returns")
        ob.parent=mesh
        gated(ob,start,end)


def slab_surfaces(scene):
    """Put new service skins and reflections on the existing tracked faces."""
    import sys
    sys.path.insert(0,str(HERE.parents[1]/"assets"/"spine"))
    import slabs
    graphite=finish("Structural cavity",(.014,.019,.022),.67,.09)
    mid=finish("Grey bulkhead enamel",(.082,.103,.103),.57,.13)
    pale=finish("Service panel shoulder",(.22,.25,.24),.41,.20)
    flash=finish("Folded aluminium reflector",(.64,.70,.68),.26,0.64)
    mats=dict(slabs.palette(),graphite=graphite,middle=mid,pale=pale,flash=flash)
    rng=random.Random(2919)
    for prefix,f,center,depth,vertical,faces in (
            ("Twin lower sleeve",2919,(677,205),80,False,[(501,109,124,185),(722,110,126,181)]),
            ("Port column, lit",2949,(229,505),77.95,True,[(212,-36,112,410),(213,480,112,480)]),
            ("Starboard column",2949,(655,316),70.38,True,[(655,99,83,790)]),
            ("Port grated",2919,(326,538),98.5,True,[(272,-342,59,775)])):
        parent=live(scene,prefix)
        sect=slabs.Section(prefix+" | access skins and return edges",f,center,depth,vertical)
        for x,y,w,h in faces:
            divisions=max(2,round(h/111))
            for j in range(divisions):
                yy=y+h*j/divisions
                ht=h/divisions-2
                sect.box(x+2,yy+1,w-6,ht,7,5,"middle",ch=3)
                sect.bar((x+w-6,yy+4),(x+w-6,yy+ht-5),2.4,8,7,"pale")
                # Punched access plate with a short reflected edge at part of its travel.
                if j%2==0:
                    xx=x+rng.uniform(.12,.37)*w
                    sect.box(xx,yy+ht*.23,w*.26,ht*.15,7.8,7,"panel2",ch=2)
                    sect.box(xx+2,yy+ht*.29,w*.25,2.5,8,7.8,"iron")
                for k in range(3):
                    xx=x+rng.uniform(7,w-11)
                    sect.box(xx,yy+ht*.86,rng.uniform(1.3,4.2),2.2,8.2,7.8,"bright")
        ob=sect.finish(mats)
        ob.parent=parent
        ob.location=(0,0,0)
        gated(ob,2894 if f==2919 else 2935,2945 if f==2919 else 2984)
    # Behind the carriages, lights glint off the ribs, valve bodies and ladder rungs between the leaves.
    sect=slabs.Section("Mid-distance valve skid and cooling banks",2949,(528,268),65.5,True)
    for idx,(x,y,w,h) in enumerate(((481,-42,48,88),(531,73,44,89),(476,173,53,65),(550,202,37,53))):
        sect.box(x,y,w,h,3,-24,"graphite",ch=5)
        sect.box(x+2,y+3,w*.62,h*.67,5,1,"middle",ch=3)
        for j in range(7):
            sect.bar((x+4,y+7+j*5),(x+w*.58,y+6+j*5),1.5,6.3,5.1,"pale" if j%4 else "flash")
        for j in range(3):
            xx=x+w*.7+3*j
            sect.bar((xx,y+5),(xx,y+h-8),1.8,5,3,"pale")
    ob=sect.finish(mats)
    ob.parent=live(scene,"Inner pipework, maintenance")
    ob.location=(0,0,0)
    gated(ob,2916,2984)
    deck=live(scene,"Underdeck beams, cable trays")
    s=slabs.Section("Dock undercroft | pipe bends, actuators and service cages",2969,(640,153),87)
    for j,(x,y,w,h) in enumerate([(22,175,106,155),(113,251,86,93),(192,89,71,125),
                                  (368,105,57,110),(542,321,70,113),(682,158,103,75)]):
        s.box(x,y,w,h,-24,-74,"graphite",ch=6)
        s.box(x+4,y+4,w*.45,h*.86,-20,-33,"panel2",ch=4)
        for k in range(6):
            s.bar((x+6,y+14+k*8),(x+w*.42,y+11+k*8),3,-17,-22,"middle" if k%4 else "pale")
        for k in (0,1):
            xx=x+w*.59+k*10
            s.bar((xx,y+8),(xx+8,y+h*.36),4,-13,-23,"pale" if j==2 and k==1 else "middle")
            s.bar((xx+8,y+h*.36),(xx+8,y+h*.86),5,-13,-22,"middle")
            s.box(xx+3,y+h*.63,10,4,-11,-16,"pale")
        s.box(x+3,y+h-6,w-8,4,-13,-30,"middle")
        s.bar((x+w*.4,y),(x+w*.3,y-62),4,-24,-30,"panel2")
    extra=s.finish(mats);extra.parent=deck;extra.location=(0,0,0)
    gated(extra,2949,2984)
    # At 2969 the large V is behind the gallery. Narrow its two sloping blades about their
    # own centre lines. Section.bar builds each prism from a four-corner face and its return.
    for prefix in ("Deck undercroft","Starboard column and flared","Port column, lit"):
        obj=live(scene,prefix)
        me=obj.data.copy()
        obj.data=me
        vertex=me.vertices
        from numpy import array,linalg
        for p in me.polygons:
            ids=list(p.vertices)
            if len(ids)!=4 or ids!=list(range(ids[0],ids[0]-4,-1)): continue
            first=ids[-1]
            local=array([vertex[i].co[:] for i in range(first,first+4)])
            middle=local.mean(0); _,sv,axes=linalg.svd(local-middle,full_matrices=False)
            if sv[0]<1.50 or sv[1]<.09 or sv[0]/max(sv[1],.001)<3.5:continue
            if scene.frame_current!=2969:
                scene.frame_set(2969)
            axis=scene.camera.matrix_world.to_3x3().inverted()@obj.matrix_world.to_3x3()@Vector(axes[0])
            if abs(axis.x)<.32 or abs(axis.y)<.27:continue
            for layer in (0,4):
                pts=array([vertex[i].co[:] for i in range(first+layer,first+layer+4)])
                c=pts.mean(0)
                pts-=.65*((pts-c)@axes[1])[:,None]*axes[1]
                for i,pt in enumerate(pts):vertex[first+layer+i].co=pt
        me.update()


def rim_returns(scene,cam):
    """The surveyed front and rear folds determine the curvature and missing lower port apron."""
    import json
    import numpy as np
    traces=json.loads((HERE/"rings_lines.json").read_text())["frames"]
    metal=finish("Sill | steel",(.21,.245,.235),.34,.38)
    light=finish("Sill | aluminium",(.68,.74,.69),.28,.75)
    white=finish("Sill | highlight",(.92,.94,.85),.27,1.70)
    shadow=finish("Sill | shadow",(.038,.055,.052),.55,.14)
    rng=random.Random(2861)
    for f,name,key,back,lo,hi,d in (
        (2841,"Outer segmented","far.front_cap","far.rear_cap",2827,2860,300),
        (2861,"Inner transfer","near.outer_lip","near.rear_cap",2847,2876,65)):
        scene.frame_set(f)
        parent=live(scene,name)
        local=parent.matrix_world.inverted()
        v,p=sr.proj._cam_at(cam,f)
        b=sr.kit._B()
        def point(x,y,depth):
            return local@sr.proj._unproject_with(v,p,(x,y),depth)
        for edge,is_rear in ((key,False),(back,True)):
            pts=np.array(traces[str(f)]["lines"][edge]["pts"])
            curve=np.polyfit((pts[:,0]-640)/640,pts[:,1],2)
            step=42 if f==2861 else 48
            xmin,xmax=int(pts[:,0].min()),int(pts[:,0].max())
            for j,x in enumerate(range(xmin,xmax,step)):
                xx=min(x+int(step*rng.choice((.57,.74,.91,.96))),xmax)
                ta,tb=(x-640)/640,(xx-640)/640
                ya,yb=np.polyval(curve,ta),np.polyval(curve,tb)
                depth=d*(.81 if not is_rear else 1.17)+(abs(ta)*.04*d)
                # Bright returns travel round the port half. The right rear houses short white inspection rooms.
                sun=(x<475 if not is_rear else (x<233 or x>1000))
                if f==2841 and not is_rear: sun=x<215 or 681<x<845
                if f==2861 and not is_rear: ya-=3;yb-=3
                a=point(x,ya,depth);c=point(xx,yb,depth)
                b.bar(a,c,3 if is_rear else 5,2 if is_rear else 4,
                      rng.choice((light,white,light)) if sun else metal)
                if not is_rear and f==2861 and sun and j%3!=1:
                    b.bar(point(x+3,ya-9,depth+1),point(xx-2,yb-9,depth+1),5,2,light)
                if j%3==0 and not is_rear:
                    b.bar(point(x,ya+7,depth),point(x+10,ya+20,depth+.4),3,3,shadow)
        # These broad sloping skins sit below the highlights. Each bay returns into a
        # shadowed underside, so the illumination breaks at joints and control rooms.
        for key2,isrear in ((("near.leading_gallery" if f==2861 else "far.front_cap"),False),(back,True)):
            pts=np.array(traces[str(f)]["lines"][key2]["pts"])
            coeff=np.polyfit((pts[:,0]-640)/640,pts[:,1],2)
            xmin,xmax=int(pts[:,0].min()),int(pts[:,0].max())
            for j,x in enumerate(range(xmin,xmax,65)):
                xx=min(x+rng.choice((39,46,55,58)),xmax)
                if (isrear and 500<x<800 and f==2861) or xx-x<8:continue
                ya,yb=(np.polyval(coeff,(u-640)/640) for u in (x,xx))
                dep=d*(1.16 if isrear else .79)
                lit=(x<361 or x>995) if isrear else (x<365 if f==2861 else 70<x<710)
                h=rng.choice((3,4,6,7)) if f==2861 else rng.choice((3,5,6))
                mat=light if lit and j%6!=4 else metal
                if lit and j%7==1:mat=white
                b.bar(point(x,ya+4,dep),point(xx,yb+4,dep),4,h,mat)
                # Isolated returns (the near control room blocks the middle of the port lip).
                if f==2861 and x<490 and not isrear:
                    y0=513-36*((x-640)/640)**2
                    b.bar(point(x,y0-9,dep),point(xx,y0-6,dep),6,4,light if j%3 else white)
                if j%4==0 and isrear:
                    b.bar(point(x+7,ya-8,dep),point(xx-9,yb-8,dep),4,3,light if lit else metal)
        if f==2841:
            # The projecting control gallery lies between two separately surveyed edges.
            front, sill = (np.array(traces[str(f)]["lines"][k]["pts"])
                           for k in ("far.front_cap","far.gallery_sill"))
            roof, base = (np.polyfit((pts[:,0]-640)/640,pts[:,1],2) for pts in (front,sill))
            def panel(left,right,upper,lower,depth,material):
                corners=[point(x,top+(bottom-top)*t,depth)
                         for x,t in ((left,upper),(right,upper),(right,lower),(left,lower))
                         for u in [(x-640)/640]
                         for top,bottom in [(np.polyval(roof,u)+5,np.polyval(base,u)-2)]]
                face=b.bm.faces.new([b.bm.verts.new(q) for q in corners])
                face.material_index=b.mi(material)
            left=int(sill[:,0].min())
            limit=int(sill[:,0].max())
            while left < limit-5:
                right=min(limit,left+rng.choice((33,42,53,61)))
                panel(left,right,0,1,d*.80,metal)
                panel(left+2,right-2,.13,.83,d*.797,shadow)
                panel(left+3,right-3,.57,.60,d*.795,metal)
                left=right
        # Relight existing plating on the film's lit arcs, retaining its panel seams and wear.
        mesh=parent.data
        original=list(mesh.materials)
        variants={}
        for face in mesh.polygons:
            idx=face.material_index
            source=original[idx]
            if not source or any(s in source.name for s in ("glass","well","marker")): continue
            c=v@(parent.matrix_world@face.center)
            if c.z>=0: continue
            sx=640+3506*c.x/-c.z
            sy=282-3506*c.y/-c.z
            if f==2841:
                lit=(sx<300 and sy>144) or (sx>1020 and sy<276) or (215<sx<681 and 300<sy<437)
            else:
                lit=(sx<540 and sy>205) or (sx>965 and sy<292) or (535<sx<765 and 330<sy<508)
            if not lit:continue
            if idx not in variants:
                mat=source.copy()
                tree=mat.node_tree
                bs=next((n for n in tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
                if not bs: continue
                col=bs.inputs["Base Color"]
                if col.links:tree.links.new(col.links[0].from_socket,bs.inputs["Emission Color"])
                else:bs.inputs["Emission Color"].default_value=col.default_value
                bs.inputs["Emission Strength"].default_value= .48 if f==2841 else .78
                variants[idx]=len(mesh.materials)
                mesh.materials.append(mat)
            face.material_index=variants[idx]
        ob=b.finish(name+" | surveyed coaming returns")
        ob.parent=parent
        gated(ob,lo,hi)


def empty(name,parent=None):
    ob=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(ob);ob.parent=parent
    return ob


def read_set(shot,frame,test):
    """Bake the selected physical pieces at the adjoining pose. The saved L8 is independent of that file."""
    with bpy.data.libraries.load(str(HERE.parent/shot/"scene.blend"),link=False) as (src,dst):
        dst.scenes=src.scenes[:1]
    import json
    target=bpy.context.scene
    source=dst.scenes[0]
    file="cam_dense.json" if shot=="l7_dock_a7" else "camera_keys.json"
    key=next(k for k in json.loads((HERE.parent/shot/file).read_text()) if k["f"]==frame)
    camera_rot=Euler(tuple(math.radians(v) for v in key["rot"])).to_matrix()
    view=(Matrix.Translation(Vector(key["loc"]))@camera_rot.to_4x4()).inverted()
    lens=key["lens"]
    direction=view.to_3x3()@Euler(tuple(map(math.radians,(55,0,-75)))).to_matrix()@Vector((0,0,-1)) if shot=="l7_dock_a7" else None
    def source_transform(obj):
        # Appended, unlinked scenes do not evaluate matrix_world. Their static components
        # retain the authored transform channels; the three passing stays key translation.
        loc=obj.location.copy()
        for c in sr.util.fcurves_of(obj):
            if c.data_path=='location':loc[c.array_index]=c.evaluate(frame)
        rot=obj.rotation_quaternion if obj.rotation_mode=='QUATERNION' else obj.rotation_euler.to_quaternion()
        mat=Matrix.LocRotScale(loc,rot,obj.scale)
        return source_transform(obj.parent)@obj.matrix_parent_inverse@mat if obj.parent else mat
    items=[]
    for ob in source.objects:
        if ob.type=="MESH" and test(ob.name):
            mat=source_transform(ob)
            copy=ob.copy()
            copy.animation_data_clear()
            copy.parent=None;copy.matrix_parent_inverse.identity()
            copy.matrix_basis=mat
            copy.hide_render=False
            target.collection.objects.link(copy)
            copy.name="Shared "+ob.name
            items.append(copy)
    bpy.data.scenes.remove(source)
    return view,lens,direction,items


def opacity(objects,keys):
    """Animate one transparent surface mix per shared material across the cable transition."""
    used={}
    for ob in objects:
        for slot in ob.material_slots:
            orig=slot.material
            if orig is None or not orig.use_nodes:continue
            if orig not in used:
                mat=orig.copy()
                nt=mat.node_tree
                out=next(n for n in nt.nodes if n.type=="OUTPUT_MATERIAL")
                surf=out.inputs["Surface"]
                mix=nt.nodes.new("ShaderNodeMixShader")
                trans=nt.nodes.new("ShaderNodeBsdfTransparent")
                nt.links.new(surf.links[0].from_socket,mix.inputs[2])
                nt.links.new(trans.outputs[0],mix.inputs[1])
                nt.links.new(mix.outputs[0],surf)
                for f,val in keys:
                    mix.inputs[0].default_value=val
                    mix.inputs[0].keyframe_insert("default_value",frame=f)
                used[orig]=mat
            slot.link="OBJECT";slot.material=used[orig]


def handoffs(scene,cam):
    import json
    scene.frame_set(2805)
    anchor=live(scene,"Opening bearing")
    groups=("top.","arms.","outer_ring.","A7 fork","Dock service cassettes","Radial transfer ribs",
            "cable_forest","Near transit stay")
    view,lens,direction,items=read_set("l7_dock_a7",2804,lambda n:n.startswith(groups) or n in ("top","arms","outer_ring"))
    # Native bearing track supplies the measured downward passage of the transplanted quay, from y436 to y888.
    shift=empty("A7 bearing registration",anchor)
    shift.matrix_parent_inverse=anchor.matrix_world.inverted()
    ratio=lens/cam.data.lens
    bore=Vector((19.5,3.3,100.6));pc=view@bore
    zfactor=182/-pc.z
    sensor=cam.matrix_world.copy()
    px=640+lens*1280/36*pc.x/-pc.z
    py=282-lens*1280/36*pc.y/-pc.z
    offset=Vector(((649-px)*182/3506,(py-436)*182/3506,0))
    scale=Matrix.Diagonal((zfactor*ratio,zfactor*ratio,zfactor,1))
    shift.matrix_basis=sensor @ Matrix.Translation(offset) @ scale
    local=empty("A7 dock solve",shift)
    local.matrix_basis=view
    cables=[]
    forest_track=json.loads((HERE.parents[1]/"assets"/"spine"/"foreground_stays.json").read_text())
    for ob in items:
        if ob.name.startswith(("Shared cable_forest","Shared Near transit stay")):
            # The foreground stays have a different angular velocity from the stationary quay.
            rig=empty(ob.name+" | transit",cam)
            rig.scale=(zfactor*ratio,zfactor*ratio,zfactor)
            rig2=empty(ob.name+" | last A7 camera",rig)
            rig2.matrix_basis=view
            ob.parent=rig2
            projected_axis=view@ob.location
            major=ob.name.startswith("Shared Near transit")
            index=(2 if projected_axis.x< -16 else 0 if projected_axis.x<10 else 1)
            for f,*xs in forest_track:
                if f>2828:break
                delta=xs[index]-forest_track[0][1+index] if major else -(f-2805)*3.4
                rig.location.x=(delta-7)*zfactor*117/3506
                rig.keyframe_insert("location",frame=f)
            cables.append(ob)
            gated(ob,2805,2827)
        else:
            ob.parent=local
            gated(ob,2805,2823)
    opacity(cables,[(2805,1),(2809,1),(2816,.56),(2827,0)])
    native=[o for o in scene.objects if o.name.startswith(CABLE_PREFIXES)]
    opacity(native,[(2805,.04),(2809,.12),(2816,.62),(2827,1)])
    # Move both physical survey datums with the replacement crown and starboard tank.
    for name,point in (("chain.bore",bore),("chain.tank_cap",Vector((17+92*math.cos(math.radians(28)),3+92*math.sin(math.radians(28)),90.5)))):
        datum=scene.objects.get("anchor:"+name)
        if datum:
            datum.parent=local;datum.matrix_parent_inverse.identity();datum.location=point
    anchor.hide_render=True
    for f in (2804,2805,2824):anchor.keyframe_insert("hide_render",frame=f)
    sun=scene.objects.get("look_sun")
    if sun and direction:
        old=sun.rotation_quaternion.copy()
        aligned=(sensor.to_3x3()@scale.to_3x3()@direction).to_track_quat('-Z','Y')
        aligned.make_compatible(old)
        for f,q in ((2805,aligned),(2815,aligned),(2834,old)):
            sun.rotation_quaternion=q;sun.keyframe_insert("rotation_quaternion",frame=f)
        for f,val in ((2805,7.6),(2810,7.6),(2821,3.05)):
            sun.data.energy=val;sun.data.keyframe_insert("energy",frame=f)
    # Carry the sweep's pylon skirts, channels and underdeck maintenance machinery under the near L8 fascia.
    scene.frame_set(2984)
    parts=("undercroft deep pylon","pylon stepped skirt","pylon vertical channel","bulkhead stay",
           "shadowed underdeck plant","maintenance doors","service gallery lip","gallery posts","gallery rail")
    outgoing,lens9,_,items=read_set("l9_sweep",2985,lambda n:n.startswith(parts))
    exit_rig=empty("Sweep undercroft registration",cam)
    exit_rig.scale=(.097*lens9/cam.data.lens,.097*lens9/cam.data.lens,.097)
    for f,x,y in ((2973,-.76,3.4),(2977,-.55,2.15),(2980,-.30,.90),(2983,-.12,.21),(2984,-.06,.10)):
        exit_rig.location=(x,y,0)
        exit_rig.keyframe_insert("location",frame=f)
    inv=empty("Sweep undercroft source camera",exit_rig);inv.matrix_basis=outgoing
    for ob in items:
        ob.parent=inv;gated(ob,2973,2984)
    opacity(items,[(2973,0),(2977,.17),(2981,.67),(2984,1)])
