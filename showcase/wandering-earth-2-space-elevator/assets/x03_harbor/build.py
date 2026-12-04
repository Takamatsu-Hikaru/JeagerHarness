import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import math
import random
import json
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector


ASSET = "x03_harbor"
FOCAL = 27.8411641452 * 1280 / 36
HORIZON = 166.0
DECK_SCALE = 81900.0
SHIP_DEPTH = 1270
SKY_DEPTH = 4100
WATER_DEPTH = 3350
RNG = random.Random(319)


def at(u, v, d):
    return Vector(((u - 640) * d / FOCAL, d, (282 - v) * d / FOCAL))


def scale_new_members(existing, factor):
    # The static dish and hull constrain the dock scale more reliably than the
    # foreshortened boom. Preserve the elevation traced at 271 while moving
    # the complete superstructure onto the triangulated depth.
    for obj in set(bpy.context.scene.objects) - existing:
        obj.location *= factor
        obj.scale *= factor


def deck_depth(v):
    return DECK_SCALE / (v - HORIZON)


def floor_point(u, v, lift=0):
    p = at(u, v, deck_depth(v))
    p.z += lift
    return p


def mesh(name, verts, faces, mat):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.materials.append(mat)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def profile(name, outline, d, thickness, mat):
    # Orthographic extrusion in depth preserves the measured near-side contour.
    front = [at(u, v, d) for u, v in outline]
    back = [p + Vector((0, thickness, 0)) for p in front]
    n = len(front)
    faces = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
    faces.extend((i, i+n, (i+1) % n+n, (i+1) % n) for i in range(n))
    return mesh(name, front+back, faces, mat)


def rect(name, u, v, w, h, d, deep, mat):
    return profile(name, [(u,v), (u+w,v), (u+w,v+h), (u,v+h)], d, deep, mat)


def tube(name, a, b, r, mat):
    return sr.geo.tube(name, a, b, r, verts=8, mat=mat)


def stroke(name, a, b, d, r, mat):
    return tube(name, at(*a, d), at(*b,d), r*d/FOCAL, mat)


def ground_patch(name, outline, mat, lift=0):
    return mesh(name, [floor_point(x,y,lift) for x,y in outline], [tuple(range(len(outline)))], mat)


def deck_band(name,x0,x1,v0,v1,thick,mat,lift):
    return ground_patch(name,[(x0,v0),(x1,v1),(x1,v1+thick),(x0,v0+thick)],mat,lift)


def roadline(name, a, b, width, mat, lift=.15):
    p, q = floor_point(*a, lift), floor_point(*b, lift)
    n = Vector((q.y-p.y, p.x-q.x, 0)).normalized() * width * .5
    return mesh(name, [p+n,q+n,q-n,p-n], [(0,1,2,3)], mat)


def weather(name, rgb, haze, amplitude=.25, scale=.1):
    m = bpy.data.materials.new("quay_" + name)
    m.diffuse_color = (*rgb,1)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    coord = nt.nodes.new("ShaderNodeNewGeometry")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 4
    nt.links.new(coord.outputs['Position'],noise.inputs['Vector'])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    for elem,fac in zip(ramp.color_ramp.elements, [1-amplitude,1+amplitude]):
        elem.color=tuple(min(c*fac,1) for c in rgb)+(1,)
    nt.links.new(noise.outputs['Fac'],ramp.inputs[0])
    nt.links.new(ramp.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value=.82
    bs.inputs['Emission Color'].default_value=(*haze,1)
    bs.inputs['Emission Strength'].default_value=1
    return m


def matsets():
    offshore=(.032,.041,.041)
    return dict(ship=weather("naval sides",(.11,.11,.102),offshore),
                under=weather("crane undersides",(.035,.06,.05),(.022,.042,.036)),
                roof=weather("naval lighter top",(.40,.41,.36),(.112,.145,.127)),
                steel=weather("marine fittings",(.19,.21,.174),(.069,.096,.080)),
                glass=weather("bridge glazing",(.024,.048,.045),(.022,.046,.042)),
                slab=weather("sandstone concrete",(.34,.245,.10),(.034,.030,.016),.55,.065),
                alt=weather("weathered slabs",(.26,.215,.118),(.047,.042,.024),.49,.07),
                road=weather("salted asphalt",(.095,.086,.060),(.033,.023,.014),.45,.18),
                paint=weather("traffic white",(.71,.69,.55),(.12,.13,.098),.3,.6),
                lip=weather("inset curb concrete",(.58,.49,.28),(.037,.031,.020),.4,.17),
                grout=weather("deep apron joints",(.067,.055,.036),(.019,.017,.012),.48,.2),
                tread=weather("dusty parking blocks",(.265,.23,.141),(.028,.023,.015),.69,.081),
                pour=weather("sun faded concrete pours",(.37,.285,.156),(.036,.030,.020),.53,.075),
                pit=weather("unlit pit interior",(.012,.013,.012),(.005,.006,.005),.21,.3),
                jibshade=weather("jib lower shade",(.033,.045,.038),(.014,.032,.028),.3,.14),
                joint=weather("expansion cuts",(.11,.12,.097),(.060,.067,.052)),
                shed=weather("service sheds",(.32,.34,.28),(.057,.074,.060)),
                rust=weather("oxidised containers",(.28,.19,.10),(.055,.053,.033)),
                rubber=weather("tyres and hatch depths",(.037,.037,.029),(.026,.030,.022)))


def _noise_grid(h,w,sy,sx,seed):
    rng=np.random.default_rng(seed)
    rows,cols=h//sy+3,w//sx+3
    values=rng.random((rows,cols))
    y,x=np.mgrid[:h,:w]
    iy,ix=y//sy,x//sx
    ty,tx=(y%sy)/sy,(x%sx)/sx
    ty,tx=ty*ty*(3-2*ty),tx*tx*(3-2*tx)
    return ((values[iy,ix]*(1-tx)+values[iy,ix+1]*tx)*(1-ty)
            +(values[iy+1,ix]*(1-tx)+values[iy+1,ix+1]*tx)*ty)


def sky_and_sea():
    # A continuous analytic radiance profile softens the horizon. The water has
    # its own depth, a separate mesh, and finer horizontal wave noise.
    x0,x1,y0,y1=-130,1410,-95,265
    h,w=y1-y0,x1-x0
    y,x=np.mgrid[y0:y1,x0:x1]
    stops=[-95,0,95,145,161,169,181,216,245,265]
    colors=[(.32,.70,.67),(.43,.91,.83),(.53,1.02,.90),(.70,1.14,.94),
            (.68,1.10,.90),(.52,.88,.75),(.32,.65,.59),(.20,.40,.40),(.17,.33,.34),(.16,.30,.31)]
    radiance=np.stack([np.interp(y,stops,np.array(colors)[:,i]) for i in range(3)],axis=-1)
    field=sum(wt*_noise_grid(h,w,sy,sx,seed) for wt,sy,sx,seed in [
        (.52,29,76,9),(.26,13,41,3),(.13,6,20,23),(.065,3,7,43),(.025,2,4,71)])
    centres=[(1000,28,126,19),(1062,12,98,16),(225,38,124,18),(530,48,43,10),(937,69,93,14)]
    cloud=np.zeros((h,w))
    for cx,cy,rx,ry in centres:
        cloud+=np.exp(-((x-cx)/rx)**2-((y-cy)/ry)**2)*np.clip((field-.30)*3.1,0,1)**2
    radiance+=cloud[:,:,None]*np.array([.54,.49,.37])
    radiance+=np.maximum(0,1-(x+100)/750)[:,:,None]*np.array([.16,.12,.055])
    sea_mask=np.clip((y-168)/40,0,1)
    ripples=_noise_grid(h,w,2,38,14)-.5
    radiance+=sea_mask[:,:,None]*ripples[:,:,None]*np.array([.022,.036,.031])
    sky_gain=np.clip((195-y)/25,0,1)[:,:,None]
    radiance*=np.array([.77,1.07,1.15])+sky_gain*np.array([.05,.56,.62])
    # Store radiance directly in a packed float buffer to avoid external paths.
    image=bpy.data.images.new("x03_atmospheric_radiance",w,h,float_buffer=True)
    image.colorspace_settings.name="Non-Color"
    pixels=np.ones((h,w,4),np.float32)
    pixels[:,:,:3]=radiance[::-1]
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    m=bpy.data.materials.new("x03_sky_and_water")
    m.use_nodes=True
    nt=m.node_tree
    tex=nt.nodes.new("ShaderNodeTexImage")
    tex.image=image
    em=nt.nodes.new("ShaderNodeEmission")
    nt.links.new(tex.outputs['Color'],em.inputs['Color'])
    nt.links.new(em.outputs[0],nt.nodes['Material Output'].inputs['Surface'])
    for name,t,b,d in [('sky_backing',y0,183,SKY_DEPTH),('sea_surface',174,y1,WATER_DEPTH)]:
        corners=[(x0,b),(x1,b),(x1,t),(x0,t)]
        obj=mesh(name,[at(u,v,d) for u,v in corners],[(0,1,2,3)],m)
        uv=obj.data.uv_layers.new()
        for loop,(u,v) in zip(uv.data,corners):
            loop.uv=((u-x0)/w,1-(v-y0)/h)
        obj.visible_shadow=False


def marine_haze():
    material=bpy.data.materials.new("salt mist above the berth")
    material.use_nodes=True
    material.surface_render_method='BLENDED'
    nt=material.node_tree
    nt.nodes.clear()
    def node(kind): return nt.nodes.new(kind)
    def multiply(left,right):
        m=node("ShaderNodeMath")
        m.operation='MULTIPLY'
        for i,s in enumerate((left,right)):
            if isinstance(s,(float,int)): m.inputs[i].default_value=s
            else: nt.links.new(s,m.inputs[i])
        return m.outputs[0]
    coords=node("ShaderNodeTexCoord")
    dist=node("ShaderNodeVectorMath")
    dist.operation='DISTANCE'
    nt.links.new(coords.outputs['UV'],dist.inputs[0])
    dist.inputs[1].default_value=(.5,.5,0)
    falloff=node("ShaderNodeValToRGB")
    falloff.color_ramp.interpolation='EASE'
    for e,p,c in zip(falloff.color_ramp.elements,[.10,.5],[.72,0]):
        e.position=p
        e.color=(c,c,c,1)
    nt.links.new(dist.outputs['Value'],falloff.inputs[0])
    noise=node("ShaderNodeTexNoise")
    nt.links.new(coords.outputs['UV'],noise.inputs['Vector'])
    noise.inputs['Scale'].default_value=8
    noise.inputs['Detail'].default_value=3
    mix=node("ShaderNodeMixShader")
    empty=node("ShaderNodeBsdfTransparent")
    fog=node("ShaderNodeEmission")
    fog.inputs['Color'].default_value=(.22,.31,.285,1)
    nt.links.new(multiply(noise.outputs['Fac'],falloff.outputs['Color']),mix.inputs[0])
    nt.links.new(empty.outputs[0],mix.inputs[1])
    nt.links.new(fog.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],node("ShaderNodeOutputMaterial").inputs[0])
    for u,v,w,h,d in [(695,236,354,50,1180),(434,222,306,44,1390),(740,247,165,35,980)]:
        pts=[(u-w/2,v+h/2),(u+w/2,v+h/2),(u+w/2,v-h/2),(u-w/2,v-h/2)]
        ob=mesh("low marine mist",[at(x,y,d) for x,y in pts],[(0,1,2,3)],material)
        uv=ob.data.uv_layers.new()
        for item,p in zip(uv.data,[(0,0),(1,0),(1,1),(0,1)]): item.uv=p
        ob.visible_shadow=False


def quay(m):
    ground_patch("concrete quay", [(-160,229),(307,229),(397,233),(521,234),(552,236),
                 (588,238),(640,241),(666,247),(701,248),(735,245),(761,234),(802,228),
                 (1440,229),(1440,590),(-160,590)],m['slab'])
    road=[(687,245),(750,240),(756,248),(757,255),(680,357),(657,389),
          (597,389),(657,300),(675,286),(686,274),(694,258),(683,251),(658,249)]
    ground_patch("access road turning basin",road,m['road'],.06)
    ground_patch("east loading field",[(823,237),(1450,241),(1450,410),(767,391)],m['alt'],.045)
    # Individual concrete pours fill the prominent near turning field. Retain
    # one broad cast-shadow corridor descending from the ship to the road.
    for row,(a,b) in enumerate([(250,263),(265,279),(283,289),(291,304),(305,323),(325,344),(346,371)]):
        for i,u in enumerate(range(194,829,58)):
            if (i+row)%5==3: continue
            offset=(b-a)*1.08
            h=(i*5+row*7)%8
            mat=[m['tread'],m['alt'],m['slab'],m['pour'],m['tread'],m['slab'],m['alt'],m['slab']][h]
            if 665<u<765 and (row+i)%3: mat=m['tread']
            ground_patch("rectangular concrete pour",[(u,a),(u+56,a+.2),(u+56-offset,b),(u-offset,b-.2)],mat,.095)
    for u in range(-260,1650,68):
        roadline("concrete expansion cut",(680+(u-680)*.38,232),(u,395),.19,m['joint'])
    for v in (237,246,262,285,312,329,357,390):
        roadline("quay panel crosscut",(-100,v),(1380,v+3),.24,m['joint'])
    for a,b in [((613,359),(744,252)),((653,359),(750,253)),((674,356),(758,251)),
                ((518,359),(628,258)),((259,287),(672,289)),((255,293),(665,295)),
                ((254,324),(632,327)),((260,350),(605,352)),((822,251),(778,336))]:
        roadline("lane edge",a,b,1.1,m['paint'],.23)
    for x in range(273,690,16):
        roadline("maintenance parking stall",(x,284),(x+12,272),1.35,m['paint'],.20)
    for x in range(808,1160,41):
        roadline("east unloading stall",(x,274),(x+10,250),.83,m['paint'],.22)
    for y in range(261,370,12):
        x=752-(y-251)*.93
        roadline("service lane dashed line",(x,y),(x-4.2,y+4.5),.68,m['paint'],.24)
    for i in range(24):
        x=649+(i%6)*2.0
        y=281+(i//6)*18
        roadline("worn truck tyre path",(x-1.05*(y-278),y),(x-1.05*(y-275),y+3),
                 .19,m['joint'],.28)
    # Alternating poured panels, and a darker paved strip beneath each line of tractors.
    for i,(u,v,w,h) in enumerate([(452,270,186,12),(496,301,36,19),(410,305,64,18),
                                  (298,297,75,21),(735,276,52,15),(548,328,45,13)]):
        ground_patch("inset concrete paving",[(u+9,v),(u+w+9,v),(u+w,v+h),(u,v+h)],m['alt'],.085)
    for left,right,v,slant,w in [(220,742,268,.8,1.2),(329,712,282,3.4,1.55),
                                 (260,774,288,2.6,2.3),(276,744,322,6.2,2.6),
                                 (240,760,345,8.7,3.1),(574,761,298,4.0,1.5)]:
        deck_band("expansion channel",left,right,v, v+slant,w,m['grout'],.34)
        deck_band("channel concrete shoulder",left,right,v+w*.84,v+slant+w*.84,
                  .75 if v<300 else 1.15,m['lip'],.38)
    for a,b,w in [((551,347),(623,289),2.3),((658,356),(751,252),2.2),
                  ((682,355),(765,254),2.4),((693,349),(761,267),1.1)]:
        roadline("white truck lane edge",a,b,w,m['paint'],.51)
    for x,y,w in [(564,312,41),(677,336,55),(696,283,19),(587,273,14)]:
        poly=[(x-w/2+7,y-4),(x+w/2+7,y-4),(x+w/2,y+4),(x-w/2,y+4)]
        ground_patch("recessed access well",poly,m['pit'],.49)
        back=[(x-w/2+8,y-5.3),(x+w/2+9,y-5.3),(x+w/2+6,y-2.5),(x-w/2+6,y-2.5)]
        ground_patch("well dark inner wall",back,m['grout'],.5)
        deck_band("maintenance well near lip",x-w/2-2,x+w/2,y+3.8,y+4.2,.85,m['lip'],.53)
        roadline("raised service curb",(x+w/2,y+5),(x+w/2+9,y-4),2.6,m['lip'],.52)
        pts=[floor_point(u,v,.4) for u,v in poly[:3]]
        sr.kit.railing(pts,height=3.65,radius=.42,spacing=4,name="maintenance well rail")


def apron_equipment(m):
    for x,y,height in [(664,306,70),(269,268,35),(243,277,28),(543,247,28),(735,255,39),
                        (329,296,31),(586,248,18),(832,244,19),(966,275,26),(715,267,13)]:
        base=floor_point(x,y,.4)
        z=height*deck_depth(y)/FOCAL
        top=base+Vector((0,0,z))
        rad=max(.33,z*.014)
        tube("light standard shaft",base,top,rad,m['steel'])
        tube("light standard foot",base,base+Vector((0,0,.13*z)),1.8*rad,m['under'])
        w=z*.16
        for h in (0,2.1):
            beam=top+Vector((0,0,-h))
            tube("light head crossbar",beam+Vector((-w*.5,0,0)),beam+Vector((w*.5,0,0)),rad*.47,m['under'])
            for off in (-.4,0,.4):
                sr.geo.box("floodlamp",(w*.26,w*.22,w*.28),loc=beam+Vector((off*w,0,0)),mat=m['rubber'])
    for row in range(3):
        for col in range(15):
            if RNG.random()<.22: continue
            x=458+col*12.2-row*2.8+RNG.uniform(-2,2)
            y=271+row*3.7+RNG.uniform(-1,1)
            p=floor_point(x,y)
            w,l,h=RNG.uniform(3.5,6),RNG.uniform(5,11),RNG.uniform(1.4,2.6)
            if (row+col)%4==0:
                sr.kit.tank(h*.57,l,seed=col,loc=p+Vector((0,0,h*.8)),rot=(0,0,65),name="mobile fuel bowser")
            else:
                rot=(0,0,-22)
                sr.geo.box("tractor chassis",(w,l,.7),loc=p+Vector((0,0,.7)),rot=rot,mat=m['under'])
                sr.geo.box("service body",(w*.96,l*.91,h),loc=p+Vector((0,0,1+h*.5)),rot=rot,mat=m['shed'])
                sr.geo.box("vehicle cab",(w*.94,l*.23,h*.86),loc=p+Vector((-.9,-l*.38,1.6+h*.5)),rot=rot,mat=m['roof'])
    for i,(x,y,w,l,h) in enumerate([(656,323,19,8,7),(644,322,14,7,7),(693,297,13,7,11),
                                    (977,284,11,16,4),(991,286,10,14,4),(345,270,15,9,4),
                                    (425,304,19,10,8),(520,246,13,7,4)]):
        p=floor_point(x,y)
        sr.kit.cargo_cube((w,l,h),seed=i+11,loc=p+Vector((0,0,h*.5)),name="quay cargo stack")
        ground_patch("cargo foot shadow",[(x-w*.72,y),(x+w*.67,y),
                     (x+w*.67-11,y+4.1),(x-w*.72-11,y+4.1)],m['grout'],.55)
    for i in range(9):
        x,y=478+15*i,277+(i%2)*1.7
        p=floor_point(x,y)
        sr.geo.box("flatbed service trailer",(5,15,1.2),rot=(0,0,-24),
                   loc=p+Vector((0,0,1)),mat=m['roof'])
        sr.geo.box("raised tractor cab",(4.4,4.4,3.4),rot=(0,0,-24),
                   loc=p+Vector((-2.6,-4.5,2.4)),mat=m['lip'])
        ground_patch("parked tractor shadow",[(x-3,y),(x+4,y-.3),(x+.3,y+2.3),(x-5.8,y+2.8)],m['grout'],.55)


def offshore_ship(m):
    # The bow’s cutwater rounds back into the dock. The depth changes change
    # the surface normals while the silhouette stays on its traced pixels.
    sections=[(640,129,641,237,2018),(649,130,650,238,1995),(664,131,664,239,1982),
              (685,133,685,240,1981),(705,135,705,242,1991),(722,138,719,236,2010),
              (734,143,727,229,2032)]
    verts=[]
    for x,top,xb,bot,d in sections:
        verts.extend([at(x,top,d),at(x,top+18,d-1),at(xb,bot-35,d+8),at(xb,bot,d+10)])
    n=len(sections)
    faces=[(4*i+j,4*i+j+1,4*i+j+5,4*i+j+4) for i in range(n-1) for j in range(3)]
    hull=mesh("rounded command structure",verts,faces,m['ship'])
    hull.data.materials.append(m['steel'])
    for p in hull.data.polygons:
        if p.index in (0,1,2,3): p.material_index=1
    profile("high deck and command roof",[(639,129),(654,126),(683,127),(694,131),
             (704,131),(724,136),(732,141),(717,139),(689,135),(659,133),(639,132)],2018,37,m['steel'])
    profile("ship bridgehouse",[(592,144),(606,135),(613,121),(625,117),(646,119),(653,131),
             (650,239),(590,236),(589,181),(575,180),(571,174),(575,167),(585,164)],1945,65,m['ship'])
    profile("hangar lower bow",[(726,195),(742,202),(743,211),(750,213),(751,220),(759,224),
              (755,235),(728,247),(711,247)],2028,104,m['ship'])
    profile("bridge shade",[(574,164),(611,164),(627,159),(631,166),(623,169),(579,178),(573,178)],
            1937,27,m['under'])
    profile("observation bridge",[(581,154),(606,149),(613,153),(608,162),(582,167)],1933,26,m['steel'])
    for j in range(5):
        x=583+j*5
        rect("bridge glazing",x,156-.20*(x-583),3.8,5.1,1931,1,m['glass'])
    for j in range(3):
        y=175+j*17
        stroke("bow plate seam",(651,y),(725,y+2),1999,.28,m['under'])
    for x in (642,650,708,725):
        stroke("side stiffener",(x,174),(x,233),1996,.4,m['steel'])
    rect("forward lift recess",613,184,19,42,1940,3,m['under'])
    rect("forward lift doors",615,185,16,39,1939,3,m['ship'])
    for x in (618,622,626):
        stroke("lift panel grooves",(x,185),(x,224),1938,.2,m['under'])
    profile("loading ramp",[(545,194),(578,190),(589,184),(591,232),(583,236),(544,230)],
            1975,58,m['steel'])
    for i in range(5):
        stroke("ramp floor lips",(546,197+6*i),(586,194+6*i),1974,.52,m['ship'])
    for x,top,bottom,w in [(611,115,157,4),(622,116,152,4),(630,121,168,6),(636,134,162,3)]:
        profile("stepped crane rocker",[(x,top+1),(x+w,top),(x+w, bottom-5),
                (x+w*.4,bottom),(x-1,bottom-3)],1924,11,m['steel'])
    for i in range(4):
        u=580+i*6
        stroke("open deck scissor braces",(u,163),(u+3,151),1930,.90,m['under'])
        stroke("open deck scissor braces",(u+6,163),(u+3,151),1930,.9,m['under'])
    for x,y,w,s in [(687,174,37,.7),(672,200,42,.4),(647,146,19,.54),(652,212,16,.45)]:
        stroke("tower access panel joint",(x,y),(x+w,y+1.2),1964,s,m['under'])
    for x,y,w,h in [(645,127,17,8),(692,131,5,6),(680,128,7,7),(612,116,18,7)]:
        rect("upper deck equipment housing",x,y,w,h,2008,17,m['steel'])


def crane_and_dish(m):
    profile("pedestal crane bed",[(614,119),(620,111),(632,110),(637,115),(635,144),
             (630,153),(615,155),(611,149)],1978,47,m['steel'])
    profile("crane port casing",[(512,127),(525,123),(528,114),(538,111),(552,113),
             (557,103),(577,104),(581,116),(592,117),(611,121),(620,123),(617,138),
             (602,143),(550,143),(543,147),(522,147),(517,141)],1980,39,m['roof'])
    profile("boom winch underside",[(514,129),(528,128),(543,126),(549,131),(548,143),
             (541,149),(521,151),(518,143)],1976,12,m['ship'])
    stroke("lower jib chord",(525,149),(612,143),1974,1.7,m['jibshade'])
    profile("jib main girder",[(548,127),(613,128),(612,138),(548,139)],1971,4,m['roof'])
    profile("jib lower flange shade",[(542,140),(615,139),(613,144),(545,145)],
            1959,10,m['jibshade'])
    for u,v in [(551,141),(575,141),(600,140)]:
        stroke("jib underside tie",(u,v+2.5),(u+4,v),1956,1,m['jibshade'])
    stroke("jib main girder weld",(551,139),(610,138),1969,.72,m['steel'])
    for x,y in [(548,123),(589,126),(604,125)]:
        stroke("jib stiffening strap",(x,y),(x-.4,140),1970,.6,m['steel'])
    profile("jib sheave case",[(517,127),(543,124),(545,133),(542,145),(522,146),
                              (524,137)],1967,12,m['under'])
    stroke("jib left cheek",(512,127),(518,128),1963,1.7,m['under'])
    stroke("jib cheek stay",(515,129),(520,145),1963,.78,m['under'])
    for x,y,r in [(529,133,3.7),(538,130,3.4),(543,140,1.8)]:
        p=at(x,y,1962)
        sr.geo.cyl("jib sheave hub",r*1962/FOCAL,3,loc=p,rot=(90,0,0),verts=16,mat=m['steel'])
    for x in (524,535,545,554,574,596):
        stroke("lower chord connectors",(x,142),(x+1,149-(x-524)*.064),1974,.65,m['under'])
    sr.kit.truss_beam(at(544,147,1983),at(609,142,1983),4.0,seed=19,bays=8,name="underjib lattice")
    for x in (562,569,576):
        rect("winch motor cover",x,107,3,9,1976,7,m['steel'])
    stroke("hoist cable",(529,148),(530,183),1980,.38,m['under'])
    stroke("hoist return",(533,148),(533,185),1980,.33,m['steel'])
    profile("hook block",[(527,181),(531,179),(534,182),(535,192),(531,195),(528,194)],
            1980,4,m['under'])
    for x,t in ((628,88),(695,124)):
        stroke("rigging aerial",(x,135),(x+1,t),2020,.32,m['steel'])
    stroke("radar pedestal",(679,137),(679,113),2010,3.0,m['steel'])
    for x in (670,689):
        stroke("radar leg",(x,135),(681,115),2009,1.1,m['under'])
    # Parabolic radar, facing slightly left. Its crown and centre are traced.
    rings,segments=7,52
    centre=at(683.3,106.4,2010)
    right=Vector((.87,.49,.0)).normalized()
    up=Vector((0,0,1))
    normal=right.cross(up)
    verts=[centre-normal*5.5]
    faces=[]
    for ring in range(1,rings+1):
        t=ring/rings
        for i in range(segments):
            a=2*math.pi*i/segments
            verts.append(centre+(right*math.cos(a)+up*math.sin(a))*32.7*t-normal*(1-t*t)*5.5)
            cur=1+(ring-1)*segments+i
            nex=1+(ring-1)*segments+(i+1)%segments
            faces.append((0,cur,nex) if ring==1 else (cur-segments,cur,nex,nex-segments))
    dish=mesh("parabolic surveillance aerial",verts,faces,m['steel'])
    for face in dish.data.polygons: face.use_smooth=True
    for uv in [(674,93),(672,114),(693,113)]:
        stroke("feed tripod",uv,(666,108),1996,.6,m['steel'])
    for name,u,v,d in [('crane',512,127,1980),('hook',531,195,1980),
                       ('dish',683,90,2010),('shoulder',734,143,2000)]:
        sr.proj.anchor('harbor.'+name,at(u,v,d))


def animate_crane():
    shot=Path(__file__).resolve().parents[2]/"shots"/"x03_platform"
    motion=json.loads((shot/"r2_geometry.json").read_text())['moving']
    key=next(k for k in json.loads((shot/"sfm"/"keys_0.json").read_text()) if k['f']==271)
    rot=Euler([math.radians(a) for a in key['rot']]).to_matrix().to_4x4()
    origin=Matrix.Translation(Vector(key['loc'])) @ rot @ Matrix.Rotation(-math.pi/2,4,'X')
    world_to_local=origin.inverted()
    boom_depth=1980*SHIP_DEPTH/2000

    def target(name,f):
        return (world_to_local @ Vector(motion[name][str(f)]))*(boom_depth/1270)

    def rig(name,centre,parts):
        p=bpy.data.objects.new(name,None)
        bpy.context.collection.objects.link(p)
        p.location=centre
        for obj in parts:
            obj.parent=p
            obj.location-=centre
        return p

    parts=list(bpy.context.scene.objects)
    jib_names=("jib ","crane port casing","boom winch underside","lower jib chord","lower chord connectors",
               "underjib lattice","winch motor cover","anchor:harbor.crane")
    pivot=at(622,129,boom_depth)
    jib=rig("offshore crane luffing pivot",pivot,[o for o in parts if o.name.startswith(jib_names)])
    hook_rest=at(531,195,boom_depth)
    hook=rig("suspended hoist block",hook_rest,[o for o in parts if o.name.startswith(("hook block","anchor:harbor.hook"))])
    rest=at(512,127,boom_depth)-pivot
    cords=[bpy.data.objects[n] for n in ("hoist cable","hoist return")]
    lengths=[math.dist((529,148),(530,183))*1980/FOCAL, math.dist((533,148),(533,185))*1980/FOCAL]
    previous_angle=0.0
    for f in range(255,294):
        delta=target("harbor.crane",f)-pivot
        # Change apparent span and luff with the tracked jib. The mast and aft
        # bearings remain fixed while the unloaded block travels on its fall.
        jib.scale.x=math.hypot(delta.x,delta.z)/math.hypot(rest.x,rest.z)
        angle=math.atan2(rest.z,rest.x)-math.atan2(delta.z,delta.x)
        previous_angle+=math.remainder(angle-previous_angle,math.tau)
        jib.rotation_euler.y=previous_angle
        jib.keyframe_insert("scale",frame=f)
        jib.keyframe_insert("rotation_euler",frame=f)
        hook.location=target("harbor.hook",f)
        hook.keyframe_insert("location",frame=f)
        top=target("H.fall_top",f)
        for i,obj in enumerate(cords):
            a=top+Vector((4*i*boom_depth/FOCAL,0,0))
            b=hook.location+Vector(((i*3-1)*boom_depth/FOCAL,0,(12-i*2)*boom_depth/FOCAL))
            obj.location=a
            obj.rotation_mode='QUATERNION'
            obj.rotation_quaternion=(b-a).to_track_quat('Z','Y')
            obj.scale.z=(b-a).length/lengths[i]
            for prop in ('location','rotation_quaternion','scale'):
                obj.keyframe_insert(prop,frame=f)
    for curve in jib.animation_data.action.fcurves:
        for keyframe in curve.keyframe_points:
            keyframe.interpolation='LINEAR'


def west_quay(m):
    profile("supply vessel stepped hull",[(276,207),(406,205),(442,205),(455,203),(480,207),
             (515,209),(516,218),(527,224),(514,232),(461,236),(331,233),(280,227)],2035,95,m['ship'])
    for x,y,w,h in [(284,175,82,33),(377,185,48,29),(470,184,35,23),
                     (289,170,53,8),(306,161,11,14),(397,179,18,10),(433,201,39,15)]:
        rect("service vessel deckhouse",x,y,w,h,2000+((x%7)*2),45,m['steel'])
        stroke("deck edge",(x-1,y),(x+w+1,y+.5),1998,.93,m['under'])
        if w>15:
            for j in range(int(w/9)):
                rect("wheelhouse windows",x+3+j*8.5,y+3.0,5.6,3.2,1997,1,m['glass'])
    for ux,v,h in [(312,170,14),(351,171,13),(396,181,12),(441,205,50),(504,190,14)]:
        stroke("west mast",(ux,v),(ux+.3,v-h),1980,.7,m['under'])
        stroke("mast yard",(ux-3,v-h+4),(ux+4,v-h+4),1980,.45,m['steel'])
    for a,b in [((473,184),(490,175)),((406,172),(435,171)),((282,207),(260,212))]:
        stroke("workboat derrick",a,b,1985,1.0,m['under'])
    for i in range(3):
        x=820+i*59
        profile("distant harbor lighter",[(x,228),(x+3,226),(x+9,226),(x+10,224),
                (x+12,224),(x+15,227),(x+20,228),(x+18,230),(x,230)],2430+i*30,19,m['ship'])
    d=1508
    dome=at(380.3,105.9,d)
    shaft_radius=16*d/FOCAL
    foot,neck=at(380.3,236,d),at(380.3,124,d)
    tower=sr.geo.cyl("western radar tower",shaft_radius,(neck-foot).length,loc=(foot+neck)*.5,
                     verts=48,mat=m['roof'])
    for y in (121,126,132,195,209,219):
        sr.geo.cyl("radar tower flange",shaft_radius*(1.05 if y<135 else 1.012),1.3,
                   loc=at(380.3,y,d),verts=48,mat=m['steel'])
    bm=bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=3,radius=14.9*d/FOCAL)
    surf=bpy.data.meshes.new("western weather radome facets")
    bm.to_mesh(surf)
    bm.free()
    shell=bpy.data.objects.new("western weather radome",surf)
    bpy.context.scene.collection.objects.link(shell)
    shell.location=dome
    shell.scale.z=1.07
    surf.materials.append(m['roof'])


def build():
    sr.scene.reset()
    m=matsets()
    sky_and_sea()
    marine_haze()
    quay(m)
    apron_equipment(m)
    before=set(bpy.context.scene.objects)
    offshore_ship(m)
    crane_and_dish(m)
    scale_new_members(before, SHIP_DEPTH/2000)
    animate_crane()
    west_quay(m)
    collection=sr.geo.collection(ASSET, list(bpy.context.scene.objects))
    sr.asset.save(collection,ASSET)


if __name__=="__main__":
    build()
