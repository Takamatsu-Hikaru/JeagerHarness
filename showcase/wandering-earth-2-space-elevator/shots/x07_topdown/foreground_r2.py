"""Moving guides, launch mast and corner exhaust for the x07 solved camera."""
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
import sr

SHOT = Path(__file__).resolve().parent
TRACE = json.loads((SHOT / "fx_lines.json").read_text(encoding="utf-8"))
KEYS = {int(f): v for f,v in TRACE["frames"].items()}
F0 = min(KEYS)
FOCAL = 1280 * 37.02 / 36
FLOW_FRAME = 870
# Lip span, downstream endpoint, depth, end-depth offset, ribbon width and opacity.
# Only the inner C port carries a long, dense wake. Its outer fan sheds along the rolled rim.
SHED_EDGES = (
    ("C port", (752,367), (804,382), (499,551), 7.57, .56, .18, .55),
    ("C fan edge", (942,353), (938,365), (742,458), 7.72, .47, .12, .34),
    ("B lower lip", (588,506), (572,515), (503,604), 7.12, .32, .14, .45),
    ("Port chine", (394,453), (410,474), (314,571), 8.72, .48, .11, .18),
)


def local(px, depth):
    return Vector(((px[0]-640)*depth/FOCAL, (282-px[1])*depth/FOCAL, -depth))


def spawn_mesh(name, verts, faces, mats, parent=None, face_mats=None, uv=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for mat in mats:
        mesh.materials.append(mat)
    if face_mats:
        for face, index in zip(mesh.polygons, face_mats):
            face.material_index = index
    if uv:
        layer = mesh.uv_layers.new(name="Flow")
        for loop in mesh.loops:
            layer.data[loop.index].uv = uv[loop.vertex_index]
    ob = bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    return ob


def follow(name, cam, pt, depth, frame_points):
    """Rigid mount which follows a measured aperture; its origin is the visible lip."""
    ob = bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = cam
    for f,p in frame_points.items():
        ob.location=local(p,depth)-local(pt,depth)
        ob.keyframe_insert("location",frame=f)
    return ob


def anchor(name, parent, pt):
    empty=bpy.data.objects.new("anchor:"+name,None)
    bpy.context.scene.collection.objects.link(empty)
    empty.parent=parent
    empty.location=pt
    empty.empty_display_size=.035
    return empty


def guide_material(name, low, high, rough, metallic):
    """Axially brushed strip, including moving scuffs in the longitudinal UV."""
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    g=m.node_tree
    b=g.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value=rough
    b.inputs["Metallic"].default_value=metallic
    uv=g.nodes.new("ShaderNodeTexCoord")
    mapping=g.nodes.new("ShaderNodeMapping")
    g.links.new(uv.outputs["UV"],mapping.inputs["Vector"])
    mapping.inputs["Scale"].default_value=(17,2,1)
    mapping.inputs["Location"].driver_add("default_value",1).driver.expression="frame * .27"
    n=g.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value=5
    n.inputs["Detail"].default_value=2
    g.links.new(mapping.outputs[0],n.inputs[0])
    ramp=g.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color=(*low,1)
    ramp.color_ramp.elements[1].color=(*high,1)
    g.links.new(n.outputs[0],ramp.inputs[0])
    g.links.new(ramp.outputs[0],b.inputs["Base Color"])
    g.links.new(ramp.outputs[0],b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value=.85 if name.startswith("Guide red") else .53
    split=g.nodes.new("ShaderNodeSeparateXYZ")
    g.links.new(uv.outputs["UV"],split.inputs[0])
    edge=g.nodes.new("ShaderNodeValToRGB")
    edge.color_ramp.elements[0].position=0
    edge.color_ramp.elements[0].color=(.35,.35,.35,1)
    edge.color_ramp.elements[1].position=.045
    edge.color_ramp.elements[1].color=(1,1,1,1)
    edge.color_ramp.elements.new(.9).color=(1,1,1,1)
    edge.color_ramp.elements.new(.99).color=(.15,.15,.15,1)
    g.links.new(split.outputs["X"],edge.inputs[0]); g.links.new(edge.outputs[0],b.inputs["Alpha"])
    m.surface_render_method='DITHERED' 
    return m


def guide(cam, name, line, mats, depth_pair, widths, part=None, overshoot=0):
    p0,p1=[Vector(p) for p in KEYS[F0]["lines"][line]["pts"]]
    along=(p1-p0).normalized()
    # Positive transverse axis points away from the oxidised lip, into the structural metal.
    across=Vector((along.y,-along.x))
    if line == "guideC.red_lip":
        across=-across
    if line == "guideA.red_lip":
        across=-across
    if line.startswith("guideLeft"):
        across=-across
    tip=p0-along*55
    end=p1+along*overshoot
    d0,d1=depth_pair
    root=follow(name+".slide",cam,p1,d1,
                {f:v["lines"][line]["pts"][1] for f,v in KEYS.items()})
    if part:
        anchor(part,root,local(p1,d1))
    # Cross-section: painted lip bevel, narrow worn crown, deep teal conduit, shadow groove,
    # edge catchlight. The ridge under the virtual aperture is physically raised.
    profile=[(-.12,0),(-.02,.0015),(.135,.0023),(.19,.0015),(.63,.0036),(.77,.0027),(.87,.0006),(.99,0)]
    vertices=[]; uv=[]; face_mats=[0,0,1,2,2,3,1]
    for t,px,d,w in ((0,tip,d0,widths[0]),(1,end,d1,widths[1])):
        for s,raise_z in profile:
            vertices.append(local(px+across*s*w,d-raise_z))
            uv.append(((s+.12)/1.11,t))
    k=len(profile)
    faces=[(i,i+1,i+1+k,i+k) for i in range(k-1)]
    obj=spawn_mesh(name,vertices,faces,mats,root,face_mats,uv)
    obj.visible_shadow=False
    if line == 'guideC.red_lip':
        # Steel splice highlights travel through the aperture. Their geometric
        # movement supplies EEVEE with the actual longitudinal shutter vectors.
        glint=sr.mat.paint('Guide passing steel flecks',(.23,.28,.24),rough=.51,wear=.16)
        for j in range(13):
            birth=824+j*8
            duration=12.0 - 3.5*j/12
            mid=sr.geo.box(f'C guide sliding bright seam {j}',(.0018,.0057,.0006),mat=glint)
            mid.parent=root
            mid.visible_shadow=False
            for dt,t,visibility in ((-.2,0,0),(0,0,1),(duration*.35,.35,1),
                                    (duration*.7,.7,1),(duration,1,1),(duration+.2,1,0)):
                # Along the finite guide depth is harmonic in projected distance.
                fraction=(t*d0)/(d1*(1-t)+t*d0)
                z=d0*(1-fraction)+d1*fraction
                px=tip.lerp(end,t)+across*(widths[0]*(1-t)+widths[1]*t)*.65
                mid.location=local(px,z-.006)
                mid.rotation_euler.z=math.atan2(-along.y,along.x)-math.pi/2
                mid.scale=(visibility,visibility,visibility)
                mid.keyframe_insert('location',frame=birth+dt)
                mid.keyframe_insert('scale',frame=birth+dt)
            for fc in mid.animation_data.action.fcurves:
                for key in fc.keyframe_points: key.interpolation='LINEAR'
    return obj


def sill_track(cam,warm,lip,teal,dark):
    line="guideC.sill_track"
    pts=[Vector(v) for v in KEYS[F0]["lines"][line]["pts"]]
    depths=(7.56,7.40,7.00,6.72,6.51,6.29,6.17)
    widths=(17,22,24,26,26,24,23)
    root=follow("C guide sill continuation",cam,pts[0],depths[0],
                {f:k["lines"][line]["pts"][0] for f,k in KEYS.items()})
    weather=guide_material("Guide dirty stone-grey upper shoulder",(.125,.125,.090),(.44,.43,.315),.54,.28)
    shadow=guide_material("Guide patinated sill edge",(.029,.032,.025),(.125,.14,.115),.55,.24)
    # At the sleeve the red-clad main guide disappears inside a deep roller bed.
    # Two shoulders of the bed, a brushed top strip and a narrower running wire
    # continue across the entire dark front face to the next sleeve.
    profile=[(-.54,0),(-.50,.003),(-.36,.011),(-.20,.015),(-.14,.009),
             (-.04,.003),(.04,.002),(.13,.007),(.25,.010),(.57,.010),
             (.63,.008),(.72,.004),(.89,0)]
    indices=[3,3,1,0,3,2,1,0,4,0,1,3]
    verts=[];uv=[];faces=[];material_indices=[]
    lengths=[0]
    for a,b in zip(pts,pts[1:]): lengths.append(lengths[-1]+(b-a).length)
    for i,(p,w,dep) in enumerate(zip(pts,widths,depths)):
        along=(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized()
        normal=Vector((-along.y,along.x))
        for s,z in profile:
            verts.append(local(p+normal*w*s,dep-z));uv.append(((s+.54)/1.43,lengths[i]/150))
        if i:
            for j,index in enumerate(indices):
                o=(i-1)*len(profile)+j
                faces.append((o,o+len(profile),o+len(profile)+1,o+1));material_indices.append(index)
    ob=spawn_mesh("Guide through insulated front sill",verts,faces,[lip,teal,warm,dark,weather],root,material_indices,uv)
    # Recessed industrial fittings break the silhouette under the window and
    # preserve the two fine dark leads visibly separate from the larger bed.
    for j,(offset,r,material) in enumerate([(-16,.0055,shadow),(-21,.0030,dark),(19,.0039,lip)]):
        rail=[]
        for i,(p,dep) in enumerate(zip(pts,depths)):
            side=(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized()
            n=Vector((-side.y,side.x))
            rail.append(local(p+n*(offset+2*math.sin(i*1.7)),dep-.009))
        for i,(a,b) in enumerate(zip(rail,rail[1:])):
            part=sr.geo.tube(f"Sill edge lead {j}.{i}",a,b,r,8,mat=material)
            part.parent=root
    unit=(pts[-1]-pts[0]).normalized()
    upper=Vector((-unit.y,unit.x))
    for j,(i,t) in enumerate([(0,.51),(1,.33),(1,.83),(2,.49),(3,.24),(3,.78),(4,.57),(5,.57)]):
        p=pts[i].lerp(pts[i+1],t)
        dep=depths[i]*(1-t)+depths[i+1]*t-.029
        near=p+upper*widths[i]*.34
        size=6.4+(j%3)*1.6
        coords=[near-unit*size-upper*1.8,near+unit*size-upper*1.8,
                near+unit*size+upper*2.5,near-unit*size+upper*2.5]
        spawn_mesh(f"Sill bed shoe {j}",[local(c,dep) for c in coords],[(0,1,2,3)],[shadow if j%2 else lip],
                   root,uv=[(0,0),(1,0),(1,1),(0,1)])
    return ob


def world_ray(cam,sc,f,px):
    sc.frame_set(f)
    matrix=cam.matrix_world.copy()
    return matrix.translation, (matrix.to_quaternion() @ local(px,1)).normalized()


def triangulate(cam,sc,observations):
    total=Matrix(((0,0,0),(0,0,0),(0,0,0)))
    target=Vector((0,0,0))
    for f,p in observations.items():
        c,d=world_ray(cam,sc,int(f),p)
        plane=Matrix.Identity(3)-Matrix([[s*t for t in d] for s in d])
        total+=plane
        target+=plane@c
    return total.inverted()@target


def tower(cam,sc,palette):
    # The two visible corners of the broad terminal cap move 52 px in two frames.
    # Their common physical cap is the stop for all vertical mast paths.
    cap=triangulate(cam,sc,TRACE["tower_cap_observations"])
    def ray_at_x(f,px,x):
        c,d=world_ray(cam,sc,f,px)
        return c+d*((x-c.x)/d.x)
    center_slices=[]
    for f,k in KEYS.items():
        if "tower.recess" in k["lines"]:
            px,_=k["lines"]["tower.recess"]["pts"]
            center_slices.append(ray_at_x(f,px,cap.x))
    # The finish is a solid capping plate. The implied far and near faces are
    # approximately 1.5 scaffold metres apart, as seen at frames 887-889.
    center_slices.insert(0,center_slices[0]-Vector((0,0,30)))
    center_slices.append(Vector((cap.x,center_slices[-1].y,cap.z-.9)))
    span=[.4,.48,.62,.88,1.12,1.28,1.28]
    if len(center_slices)!=len(span):
        raise ValueError("Mast section count differs from traced sections")
    def rail_point(p, v, s, width):
        return Vector((p.x+v,p.y+s*width,p.z))
    # Face order places the off-white fascia above a much darker cooling grille.
    strips=[(-1.18,-1.04,3),(-1.04,-.91,2),(-.91,-.71,0),(-.71,-.65,1),(-.65,-.45,3),
            (-.45,-.32,2),(-.32,-.22,1),(-.22,.01,0),(.01,.11,3),(.11,.89,2),(.89,1.04,1)]
    vv=[]; ff=[]; mm=[]
    for i,(p,q) in enumerate(zip(center_slices,center_slices[1:])):
        for s,t,idx in strips:
            v = 1.0 if idx==3 else 1.06 if idx==1 else 1.12
            first=len(vv)
            vv.extend([rail_point(p,v,s,span[i]),rail_point(p,v,t,span[i]),
                       rail_point(q,v,t,span[i+1]),rail_point(q,v,s,span[i+1])])
            ff.append(tuple(range(first,first+4))); mm.append(idx)
        for s in (-1.18,1.04):
            first=len(vv)
            vv.extend([rail_point(p,-.15,s,span[i]),rail_point(p,1.14,s,span[i]),
                       rail_point(q,1.14,s,span[i+1]),rail_point(q,-.15,s,span[i+1])])
            ff.append(tuple(range(first,first+4))); mm.append(2)
    spawn_mesh("Mast cladding and recessed service channels",vv,ff,palette,face_mats=mm)
    # Individual slats streak along their true structural axis during the climb.
    for j in range(8):
        path=[rail_point(p,1.13,-.18+j*.025,w) for p,w in zip(center_slices,span)]
        for i,(p,q) in enumerate(zip(path,path[1:])):
            sr.geo.tube(f"Mast cooling fin {j}.{i}",p,q,.008,6,mat=palette[0])
    for f,(p,q) in enumerate(zip(center_slices,center_slices[1:])):
        a=p+Vector((.26,-span[f]*1.21,0)); b=q+Vector((.26,-span[f+1]*1.21,0))
        sr.kit.truss_beam(a,b,.46,bays=max(1,round((b-a).length/2.6)),seed=23+f,name=f"Mast open back {f}")
    # The blunt light-coloured plate is the feature that can be tracked when the tower leaves.
    ob=sr.geo.box("Mast terminal plate",(1.63,2.9,.58),
                  loc=(cap.x+.815,cap.y+1.45,cap.z-.29),bevel=.06,mat=palette[2])
    sr.proj.anchor("tower.cap",cap,parent=ob)
    return ob


def wake_material(name, seed, coverage=.37, tint=(.54,.62,.60), smooth=False):
    """Lacy, advecting translucent vortex sheet, attenuated in its oldest part."""
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    tree=m.node_tree; tree.nodes.clear()
    node=tree.nodes.new; link=tree.links.new
    out=node("ShaderNodeOutputMaterial")
    uv=node("ShaderNodeTexCoord")
    split=node("ShaderNodeSeparateXYZ")
    link(uv.outputs["UV"],split.inputs[0])
    def calc(op,a,b):
        n=node("ShaderNodeMath"); n.operation=op
        for j,value in enumerate([a,b]):
            if isinstance(value,(int,float)): n.inputs[j].default_value=value
            else: link(value,n.inputs[j])
        return n.outputs[0]
    d=calc("ABSOLUTE",calc("SUBTRACT",split.outputs["Y"],.5),0)
    edge=calc("MAXIMUM",0,calc("SUBTRACT",1,calc("MULTIPLY",d,2)))
    n=node("ShaderNodeTexNoise"); n.noise_dimensions='4D'
    n.inputs["Scale"].default_value=3.5; n.inputs["Detail"].default_value=3.2
    n.inputs['W'].driver_add("default_value").driver.expression=f"{seed} + frame*.035"
    mapping=node("ShaderNodeMapping"); link(uv.outputs["UV"],mapping.inputs[0])
    mapping.inputs["Scale"].default_value=(2.7,.62,1)
    mapping.inputs["Location"].driver_add("default_value",0).driver.expression="-.095*frame"
    link(mapping.outputs[0],n.inputs["Vector"])
    texture=calc("MAXIMUM",0,calc("SUBTRACT",calc("MULTIPLY",n.outputs[0],2.25),.58))
    if smooth:
        texture=calc("ADD",.74,calc("MULTIPLY",texture,.24))
    fade=calc("SUBTRACT",1,calc("POWER",split.outputs["X"],2.0))
    envelope=calc("MULTIPLY",fade,coverage)
    if smooth or name == "C mixed fan film":
        intensity=envelope.node.inputs[1]
        for f,k in ((829,.87),(852,1),(876,1),(897,.83),(917,.48),(930,.30)):
            intensity.default_value=coverage*k
            intensity.keyframe_insert('default_value',frame=f)
    opacity=calc("MULTIPLY",calc("MULTIPLY",edge,texture),envelope)
    em=node("ShaderNodeEmission"); em.inputs[0].default_value=(*tint,1); em.inputs[1].default_value=1.75
    mix=node("ShaderNodeMixShader"); link(opacity,mix.inputs[0])
    link(node("ShaderNodeBsdfTransparent").outputs[0],mix.inputs[1]); link(em.outputs[0],mix.inputs[2])
    link(mix.outputs[0],out.inputs["Surface"])
    m.surface_render_method='BLENDED'
    return m


def hot_port():
    # Two lit openings feed a single fanning stream. Vary radiance and
    # opacity separately: the root remains hot through the denser middle.
    m=bpy.data.materials.new("Amber incandescent port to cool expanding vapour")
    m.use_nodes=True
    tree=m.node_tree; tree.nodes.clear(); node=tree.nodes.new; link=tree.links.new
    def calc(op,a,b):
        n=node("ShaderNodeMath"); n.operation=op
        for jj,val in enumerate((a,b)):
            if isinstance(val,(float,int)): n.inputs[jj].default_value=val
            else: link(val,n.inputs[jj])
        return n.outputs[0]
    def ramp(sock,stops):
        n=node("ShaderNodeValToRGB"); r=n.color_ramp
        for i,(x,color) in enumerate(stops):
            el=r.elements[i] if i<2 else r.elements.new(x)
            el.position=x; el.color=(*color,1)
        link(sock,n.inputs[0]);return n.outputs[0]
    uv=node("ShaderNodeTexCoord"); sp=node("ShaderNodeSeparateXYZ"); link(uv.outputs['UV'],sp.inputs[0])
    x,y=sp.outputs['X'],sp.outputs['Y']
    side=calc('ABSOLUTE',calc('SUBTRACT',y,.5),0)
    cross=calc('POWER',calc('MAXIMUM',0,calc('SUBTRACT',1,calc('MULTIPLY',side,2))),.85)
    color=ramp(x,[(0,(1,.58,.28)),(.19,(1,.70,.37)),(.38,(.94,.79,.56)),(.64,(.75,.81,.73)),(1,(.50,.61,.60))])
    atten=ramp(x,[(0,(.86,)*3),(.23,(.87,)*3),(.45,(.52,)*3),(.74,(.17,)*3),(1,(0,)*3)])
    time=node("ShaderNodeTexNoise");time.noise_dimensions='4D'; time.inputs['Scale'].default_value=4.3
    link(uv.outputs['UV'],time.inputs['Vector']); time.inputs['W'].driver_add('default_value').driver.expression='.09*frame'
    breakup=calc('ADD',.74,calc('MULTIPLY',.51,time.outputs['Fac']))
    strength=ramp(x,[(0,(.92,)*3),(.28,(.81,)*3),(.63,(.38,)*3),(1,(.21,)*3)])
    em=node('ShaderNodeEmission');link(color,em.inputs[0]);link(calc('MULTIPLY',strength,3.75),em.inputs[1])
    mix=node('ShaderNodeMixShader');link(calc('MULTIPLY',atten,calc('MULTIPLY',cross,breakup)),mix.inputs[0])
    link(node('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1]);link(em.outputs[0],mix.inputs[2])
    link(mix.outputs[0],node('ShaderNodeOutputMaterial').inputs['Surface'])
    m.surface_render_method='BLENDED'
    return m


def wake_vertices(pts, thickness, depth):
    verts=[]
    for i,p in enumerate(pts):
        # A gently curved ribbon with an explicit width at each traced bend.
        a=Vector(pts[max(0,i-1)]); b=Vector(pts[min(len(pts)-1,i+1)])
        d=(b-a).normalized(); normal=Vector((-d.y,d.x))
        for sign in (-1,1):
            verts.append(local(Vector(p)+normal*thickness[i]*sign,depth+i*.045))
    return verts


def edge_vapour(cam, car):
    sc = bpy.context.scene
    sc.frame_set(FLOW_FRAME)
    eye = cam.matrix_world.translation.copy()
    inverse = car.matrix_world.inverted()
    for i, (name, left, right, end, depth, recession, width, opacity) in enumerate(SHED_EDGES):
        # Rays through an edge and the distant ground have different hit distances.
        # Intersect each sightline with the car's release plane and its downstream plane.
        origin, direction, length = sr.fx.screen_path(cam, FLOW_FRAME, left, end)
        def on_plane(point, z):
            ray = Vector(point) - eye
            axial = -(cam.matrix_world.to_quaternion().inverted() @ ray).z
            return inverse @ (eye + ray * (z / axial))
        p = on_plane(origin, depth)
        q = inverse @ sr.proj.unproject(cam, FLOW_FRAME, right, depth)
        tip = on_plane(Vector(origin) + Vector(direction)*length, depth + recession)
        axis = tip - (p+q)*.5
        pts = sr.fx.edge_points(p, q, 3 if i == 0 else 2, jitter=.006, seed=81+i)
        sr.fx.streaks(name+" shedding condensate", pts, axis, axis.length, width,
                      kind="vapour", speed=6, density=opacity, vary=.21, spread=1.15,
                      parent=car, seed=4+i*5)
        if i == 0:
            sr.fx.streaks("C trailing wisps", pts[::2], axis, axis.length*1.16, width*.76,
                          kind="wisp", speed=8.5, density=.38, parent=car, seed=16)


def vapor(cam,sc,car):
    line="ventC.outer_shear"
    pts=KEYS[F0]["lines"][line]["pts"]
    d=7.82
    def samples(points,widths):
        sequence=[Vector((*p,w)) for p,w in zip(points,widths)]
        path=[]
        for i in range(len(sequence)-1):
            a,b,c,e=[sequence[min(len(sequence)-1,max(0,i+o))] for o in (-1,0,1,2)]
            for j in range(5):
                t=j/5
                path.append(.5*(2*b+(-a+c)*t+(2*a-5*b+4*c-e)*t*t+(-a+3*b-3*c+e)*t*t*t))
        path.append(sequence[-1])
        return [v.xy for v in path],[v.z for v in path]
    def veil(name,path_at,widths,depth,mat):
        def vertices(f):
            path,w=samples(path_at(f),widths)
            return wake_vertices(path,w,depth)
        verts=vertices(F0); n=len(verts)//2
        uv=[(i/(n-1),k) for i in range(n) for k in (0,1)]
        faces=[(i,i+1,i+3,i+2) for i in range(0,len(verts)-2,2)]
        ob=spawn_mesh(name,verts,faces,[mat],cam,uv=uv)
        ob.visible_shadow=False
        ob.shape_key_add(name="Basis")
        allf=list(KEYS)
        for i,f in enumerate(allf):
            key=ob.shape_key_add(name=f"Flow at {f}")
            for v,co in zip(key.data,vertices(f)): v.co=co
            for t in allf[max(0,i-1):i+2]:
                key.value=float(f==t); key.keyframe_insert(data_path="value",frame=t)
        return ob
    outer=lambda f:KEYS[f]["lines"][line]["pts"]
    def inward(f):
        return [(p[0]-x,p[1]-y) for p,x,y in zip(outer(f),(3,6,12,12,10,4),(0,4,10,17,21,20))]
    ob=veil("C fan rolled shear layer",outer,[3.3,8,11,16,20,25],d,
            wake_material("C fan condensate",21,.33,smooth=True))
    veil("C fan entrained spray",inward,[4,12,24,36,45,46],d+.04,
         wake_material("C spray broad translucent skirt",49,.18,smooth=True))
    veil("C continuous condensed outer rim",outer,[2.4,4.6,6.6,9.8,10.2,10.2],d-.035,
         wake_material("Smooth fan outer filament",93,.58,(.62,.71,.69),smooth=True))
    def inboard(f):
        root=KEYS[f]["lines"]["ventC.hot_axis"]["pts"]
        return [(x+dx,y+dy) for (x,y),dx,dy in zip(root,(7,3,-13,-29),(-4,2,9,18))]
    # A shallow, translucent fan inside the rolled rim catches skylight.
    # Its outer edge follows the curling condensation front through the climb.
    def fan(f):
        return [(p[0]-dx,p[1]-dy) for p,dx,dy in zip(outer(f),
                (49,48,47,45,40,30),(-12,-1,7,11,13,11))]
    veil("C mixed air inside fan",fan,[16,28,33,31,26,15],7.97,
         wake_material("C mixed fan film",121,.62,(.37,.44,.42)))
    veil("C nozzle cooling envelope",inboard,[7,16,27,46],8.0,
         wake_material("Cooling steam over orange throat",71,.20,(.61,.67,.63)))
    def core_flow(f):
        return [(815,365),(791,373),(761,389),(716,411),(671,443)]
    veil("C dense angled steam fan",core_flow,[10,17,22,24,32],7.88,
         wake_material("Floodlit steam under C",44,.26,(.86,.71,.54)))
    def core_wash(f):
        return [(825,376),(785,386),(747,407),(706,426),(656,448)]
    veil("C white expansion below throat",core_wash,[8,21,30,35,42],8.01,
         wake_material("C light scattering plume",68,.23,(.62,.70,.66)))
    # This opening sits beneath the sill in screen space. Its depth places
    # it in front of the hull shadow and behind the projecting bed.
    port=lambda f:[(830,381),(814,382),(789,392),(753,406),(706,432),(667,451)]
    veil("Exposed hot port below C roller",port,[4,13,16,22,29,32],7.35,hot_port())
    # Anchor is the actual leading edge of the fan wake.
    a=bpy.data.objects.new("anchor:ventC.lip",None)
    bpy.context.scene.collection.objects.link(a)
    a.parent=ob; a.parent_type='VERTEX'; a.parent_vertices=(0,0,0)
    a.empty_display_size=.035
    sc.frame_set(F0)
    mat=cam.matrix_world.copy()
    core=KEYS[F0]["lines"]["ventC.hot_axis"]["pts"]
    def position(px,dist):return mat@local(px,dist)
    start=position((core[0][0]-3,core[0][1]+4),7.78)
    direction=position((core[2][0]+4,core[2][1]+8),7.96)-start
    # Leave an amber throat behind the pod, partly obscured by the mixed steam.
    jet=sr.fx.plume("Inboard vent incandescent throat",start,direction,direction.length*.83,.078,
                    rgb=(1,.45,.21),strength=2.38,seed=12)
    def bind(ob):
        bpy.context.view_layer.update()
        matrix=ob.matrix_world.copy(); ob.parent=cam; ob.matrix_world=matrix
    bind(jet)
    # Only the feathered, angled mouth is exposed under the projecting pod.
    # The edge-on planar cap otherwise leaves a bright straight lip across the wake.
    next(child for child in jet.children if child.name.endswith("_throat")).hide_render = True
    for name,a,b,depth,width,density,seed in [
            ("C inboard white condensate",core[1],core[3],8.21,.48,3.6,37),
            ("C turbulent lee",[888,364],[815,403],8.10,.32,2.1,63),
            ("B vent lower crop",[600,516],[555,594],7.12,.21,2.8,81)]:
        p=position(a,depth); q=position(b,depth+.10); axis=q-p
        steam=sr.fx.smoke_volume(name,(p+q)/2,(axis.length,width,width*.83),density,
                                  (.91,.95,.90),1.18,(.6,0,.07),.79,kind="steam",seed=seed)
        steam.rotation_euler=axis.to_track_quat('X','Z').to_euler()
        bind(steam)
    edge_vapour(cam,car)


def upper_feed_channel(cam,sc,cladding,steel,side):
    # Broad casing below the A guide, fixed to the tower. Its upper end
    # slides towards the sleeve in the solved view as the car clears it.
    sc.frame_set(841); matrix=cam.matrix_world.copy()
    centre=Vector((-61,-76)); n=Vector((-.596,.803))
    def tip(offset,depth):
        return matrix@local(centre+n*offset,depth)
    section=[(-48,12.24),(-44,12.20),(-36,12.23),(-32,12.28),
             (6,12.30),(13,12.24),(20,12.20),(48,12.52),(55,12.57),(59,12.55)]
    colors=(1,2,1,0,0,1,2,2,1)
    rail=[tip(o,d) for o,d in section]
    zz=Vector((0,0,-74)); vv=rail+[p+zz for p in rail]; count=len(rail)
    ff=[(i,i+1,i+1+count,i+count) for i in range(count-1)]
    spawn_mesh("A guide broad tower casing",vv,ff,[cladding,steel,side],face_mats=colors)
    for j,s in enumerate((-39,-31,7,15,50,57)):
        p=tip(s,12.18 if s<30 else 12.49)
        sr.geo.tube(f"A guide casing raised ridge {j}",p,p+zz,.011 if j%2 else .018,8,mat=steel if j%3 else side)


def passing_fringe(cam,sc,paint,shadow):
    # A nearer sheaf of pale steelwork and wash crosses the left edge at 853.
    # It stays fixed to the launch structure; the SfM rise brings it in and
    # slips it under the car in the second half of the shot.
    sc.frame_set(853)
    matrix=cam.matrix_world.copy()
    wp=lambda p,d:matrix@local(p,d)
    outlines=[
        ([(-260,158),(18,138),(113,171),(319,302),(243,331),(-119,212)],12.8),
        ([(-180,216),(24,222),(132,275),(399,477),(355,510),(35,334),(-162,352)],12.1),
        ([(-205,404),(20,358),(153,394),(427,582),(402,621),(104,463),(-153,489)],12.4)]
    for j,(outline,depth) in enumerate(outlines):
        front=[wp(p,depth) for p in outline]
        rear=[v-Vector((0,0,.31)) for v in front]
        n=len(outline)
        faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        spawn_mesh(f'Tower passing beam {j}',front+rear,faces,[paint,shadow],face_mats=[0,1]+[1]*n)
    spots=[(-50,240,12.0,400,274),(72,367,12.7,491,370),(71,515,11.2,396,271),
           (192,553,13.6,452,244),(-126,479,10.8,396,322)]
    for i,(x,y,d,w,h) in enumerate(spots):
        s=d/FOCAL
        sr.fx.smoke_volume(f'Shear past left tower {i}',wp((x,y),d),(w*s,h*s*1.18,h*s*.95),
                           2.53,(.95,.96,.88),1.02,
                           (.29,.09,.22),1.41,kind="bank",seed=37.8+i*3.7)


def build_foreground(cam,sc,car):
    before=sc.frame_current
    warm=guide_material("Guide red oxide",(.061,.032,.027),(.18,.069,.049),.46,.25)
    lip=guide_material("Guide worn steel lip",(.058,.079,.075),(.31,.39,.38),.33,.46)
    teal=guide_material("Guide steel facing",(.012,.047,.053),(.095,.20,.206),.39,.30)
    dark=guide_material("Guide dark relief",(.008,.014,.012),(.054,.076,.069),.43,.32)
    sc.frame_set(F0)
    guide(cam,"C red guide","guideC.red_lip",[warm,lip,teal,dark],(3.90,7.61),(39.0,15.4),"guideC.lip_at_sleeve",27)
    guide(cam,"A red guide","guideA.red_lip",[warm,lip,teal,dark],(5.3,8.67),(19.5,9.0),"guideA.lip_at_sleeve",3)
    sill_track(cam,warm,lip,teal,dark)
    guide(cam,"B lower guide","guideB.red_lip",[warm,lip,teal,dark],(4.9,6.90),(23,11),overshoot=15)
    for index,(line,d0,d1,w) in enumerate([("guideLeft.upper_chord",5.4,8.78,18),
                                            ("guideLeft.web",5.7,8.63,21),
                                            ("guideLeft.lower_chord",6.6,8.50,7)]):
        guide(cam,"Left guide chord "+str(index),line,[dark,lip,dark,teal],(d0,d1),(w,w*.36))
    for j,(a,b,r) in enumerate([((0,267),(303,352),.0034),((0,292),(306,356),.0020),
                                  ((40,-30),(245,143),.0038),((20,-35),(246,145),.0025)]):
        p=local(a,6.92); q=local(b,8.76)
        obj=sr.geo.tube(f"Fine lift wire {j}",p,q,r,6,mat=dark)
        obj.parent=cam
    cladding=sr.mat.paint("Tower weathered cladding",(.40,.43,.40),rough=.68,wear=.39)
    mast_dark=sr.mat.paint('Mast service recess',(.075,.087,.081),rough=.63,wear=.37)
    mast_lip=sr.mat.paint('Mast broken silver edge',(.31,.34,.31),rough=.46,wear=.46)
    mast_shadow=sr.mat.paint('Mast grey-green web',(.14,.17,.15),rough=.59,wear=.42)
    tower(cam,sc,[mast_dark,mast_lip,cladding,mast_shadow])
    upper_feed_channel(cam,sc,cladding,mast_lip,mast_dark)
    passing_fringe(cam,sc,cladding,mast_shadow)
    vapor(cam,sc,car)
    sc.frame_set(before)
