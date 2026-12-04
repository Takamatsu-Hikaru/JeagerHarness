"""Airborne hand tool, two brief cold-gas vents and lens glint for L5."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion, Vector

SHOT = Path(__file__).resolve().parents[2] / "shots" / "l5_eva"
sys.path.insert(0, str(SHOT / "tools"))
from solve_space import Camera

# Nose pixel, tail pixel and maximum body diameter in reference pixels.
SPINDLE = [
    (2421,450,192,458,194,15), (2422,451,195,475,201,19),
    (2423,453,200,489,214,20), (2424,456,212,504,224,20),
    (2425,458,220,526,234,23), (2426,463,224,537,241,24),
    (2427,463,218,555,248,24), (2428,468,216,581,257,25),
    (2429,466,204,603,268,28), (2430,463,201,618,280,28),
    (2431,458,196,625,281,28), (2432,458,195,626,281,29),
    (2433,457,188,627,269,30), (2434,460,188,630,262,31),
    (2435,474,192,628,259,32), (2436,480,198,625,248,34),
    (2437,489,201,625,241,35), (2438,509,228,611,241,38),
    (2439,528,245,611,220,39), (2440,549,260,610,210,40),
    (2441,562,270,602,199,38), (2442,575,280,601,198,37),
    (2443,596,289,584,193,37), (2444,619,300,583,188,35),
    (2445,634,303,580,177,34), (2446,644,306,569,160,33),
    (2448,654,305,559,148,33), (2450,648,283,557,138,32),
    (2452,631,252,557,125,31), (2454,623,251,563,150,31),
    (2456,615,231,580,132,30), (2458,618,246,589,145,31),
    (2460,594,227,612,148,31), (2462,583,216,626,153,31),
    (2463,571,207,637,184,30), (2464,562,205,638,189,29),
    (2465,553,193,654,210,28), (2466,550,188,659,216,27),
    (2467,548,186,666,227,27), (2468,544,180,675,241,27),
    (2469,541,183,671,244,25),
]
# Frame, nozzle xy, dissipated tip xy, visible full diameter, relative brightness.
EARLY_JET = [(2316,650,-34,605,50,18,0), (2318,639,-17,605,77,23,.36),
             (2320,630,0,554,166,27,.82),(2322,600,43,528,208,29,1),
             (2324,573,59,507,253,31,1),(2326,552,73,490,249,31,.84),
             (2328,552,94,488,252,28,.35),(2330,535,104,481,242,23,0)]
LATE_JET = [(2354,476,224,452,291,15,0),(2355,470,238,438,399,31,.70),
            (2356,456,235,418,467,36,1),(2358,449,230,410,482,40,.97),
            (2360,443,244,422,494,42,.93),(2362,435,261,406,492,40,.74),
            (2364,424,281,405,448,35,.54),(2366,417,299,411,424,31,.32),
            (2368,409,305,399,394,26,0)]


def _linear(block):
    if block.animation_data and block.animation_data.action:
        for curve in block.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'


def _link(name, data):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    return o


def _visible(o, start, end):
    for f, hide in [(2310, start>2310),(start,False),(end+1,True)]:
        o.hide_render = hide
        o.keyframe_insert(data_path="hide_render",frame=f)


def spindle():
    """Return the animated free-standing tool as an editable mesh and its pivot."""
    cam = Camera()
    dark = sr.mat.paint("Spindle | graphite ceramic",(.10,.11,.105),.42,.26)
    silver = sr.mat.paint("Spindle | light alloy",(.38,.39,.36),.38,.42)
    worn = sr.mat.paint("Spindle | nickel sleeve",(.21,.23,.22),.27,.35)
    slot = sr.mat.metal_dark("Spindle | machined grooves",.28)
    # Z from tail to nose, radius and material on strip leading to the next ring.
    profile = [(-.50,.023,3),(-.49,.044,0),(-.46,.069,2),(-.43,.074,1),
        (-.36,.080,1),(-.345,.078,3),(-.330,.069,3),(-.31,.068,2),
        (-.30,.084,1),(-.23,.086,1),(-.17,.079,2),(-.155,.067,3),
        (-.12,.065,0),(-.105,.077,1),(-.022,.076,1),(-.012,.064,3),
        (.03,.058,0),(.055,.069,2),(.12,.070,2),(.134,.059,3),
        (.17,.066,0),(.195,.073,2),(.21,.072,0),(.26,.073,0),
        (.31,.067,0),(.37,.058,2),(.435,.041,2),(.47,.033,3),(.485,.023,1),(.50,.012,2)]
    n = 32
    verts, faces, mats = [], [], []
    for idx,(z,r,m) in enumerate(profile):
        for j in range(n):
            a=math.tau*j/n
            verts.append((r*math.cos(a),r*math.sin(a),z))
            if idx+1<len(profile):
                i=idx*n+j; k=idx*n+(j+1)%n
                faces.append((i,k,k+n,i+n)); mats.append(m)
    faces.extend([tuple(range(n-1,-1,-1)),tuple(range(len(verts)-n,len(verts)))])
    mats.extend([3,2])
    mesh=bpy.data.meshes.new("Tool spindle • turned and sleeved")
    mesh.from_pydata(verts,[],faces)
    for m in (dark,silver,worn,slot):
        mesh.materials.append(m)
    for p,mat in zip(mesh.polygons,mats):
        p.material_index=mat
        p.use_smooth=len(p.vertices)==4
    part=_link("Spindle • nickel cuffs and graphite grip",mesh)
    pivot=_link("Spindle • end-over-end tumble",None)
    part.parent=pivot
    _visible(part,SPINDLE[0][0],SPINDLE[-1][0])
    pivot.rotation_mode="QUATERNION"
    prev=None
    table=np.array(SPINDLE)
    for f in range(SPINDLE[0][0],SPINDLE[-1][0]+1):
        x1,y1,x2,y2,diam=[np.interp(f,table[:,0],col) for col in table.T[1:]]
        flat_length=math.hypot(x1-x2,y1-y2)
        # Use the observed diameter and projected length to recover foreshortening.
        length=max(diam/.172,flat_length)
        sign=1 if f<2430 or 2449<=f<2467 else -1
        half_depth=sign*.5*math.sqrt(max(0,length**2-flat_length**2))
        depth=19
        a=Vector(cam.unproject(f,(x1,y1),depth*(1+half_depth/cam.focal)))
        b=Vector(cam.unproject(f,(x2,y2),depth*(1-half_depth/cam.focal)))
        axis=a-b
        pivot.location=(a+b)*.5
        q=axis.to_track_quat('Z','Y') @ Quaternion((0,0,1),(f-2421)*.18)
        if prev is not None: q.make_compatible(prev)
        pivot.rotation_quaternion=q
        prev=q.copy()
        radius_scale=1.10*diam*depth/(.172*cam.focal)
        pivot.scale=(radius_scale,radius_scale,axis.length)
        for prop in ("location","rotation_quaternion","scale"):
            pivot.keyframe_insert(data_path=prop,frame=f)
    _linear(pivot)
    return [pivot,part]


def _soft_mesh(name, verts, faces, density, color):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    weights=mesh.attributes.new(name="edge transmission",type='FLOAT',domain='POINT')
    weights.data.foreach_set('value',np.asarray(density,dtype=np.float32))
    obj=_link(name,mesh)
    obj.visible_shadow=False
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    mat.surface_render_method='BLENDED'
    tree=mat.node_tree
    tree.nodes.clear()
    attr=tree.nodes.new('ShaderNodeAttribute')
    attr.attribute_name=weights.name
    emission=tree.nodes.new('ShaderNodeEmission')
    emission.inputs["Color"].default_value=(*color,1.0)
    alpha=tree.nodes.new('ShaderNodeMath')
    alpha.operation='MULTIPLY'
    tree.links.new(attr.outputs['Fac'],alpha.inputs[0])
    mix=tree.nodes.new('ShaderNodeMixShader')
    tree.links.new(alpha.outputs[0],mix.inputs[0])
    tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
    tree.links.new(emission.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],tree.nodes.new('ShaderNodeOutputMaterial').inputs['Surface'])
    mesh.materials.append(mat)
    return obj,alpha.inputs[1]


def _glint(cam,fp):
    # A slightly brighter rim is visible in the film's radial intensity profile.
    rings=[(.08,.63),(5,.65),(9,.75),(13,.96),(14,.90),(16,.48),
           (18,.145),(20,.07),(22,.028),(24,.01),(27,0)]
    verts=[(0,0,0)]; dens=[.63]; faces=[]
    for i,(radius,fac) in enumerate(rings):
        for j in range(64):
            a=math.tau*j/64
            verts.append((radius*math.cos(a),radius*math.sin(a),0)); dens.append(fac)
            k=1+i*64+j; l=1+i*64+(j+1)%64
            faces.append((0,k,l) if i==0 else (k-64,k,l,l-64))
    obj,alpha=_soft_mesh("Optics • soft circular rim",verts,faces,dens,(.86,.89,.87))
    depth=3
    obj.parent=cam
    obj.location=((1073-640)*depth/fp,(282-232)*depth/fp,-depth)
    obj.scale=(depth/fp,)*3
    for f,s in [(2310,.61),(2315,.61),(2316,.55),(2317,.38),(2318,.23),
                (2319,.138),(2320,.075),(2321,.032),(2322,0)]:
        alpha.default_value=s
        alpha.keyframe_insert(data_path='default_value',frame=f)
    _linear(alpha.id_data)
    _visible(obj,2310,2321)
    return obj


def _vent(cam,fp,name,trace):
    verts=[]; dens=[]; faces=[]
    nx,ny=25,41
    for j,t in enumerate(np.linspace(0,1,ny)):
        # Velocity profile flares below the outlet, then shears off at the tail.
        core=.27+.57*math.sin(math.pi*t)**.7
        shear=.14*math.sin(7*t)+.065*math.sin(14*t+1)
        envelope=min(1,t*14)**.65 * (1-t)**1.22
        for i,x in enumerate(np.linspace(-1,1,nx)):
            verts.append((x,t,0))
            fog=math.exp(-2.5*((x-shear)/core)**2)
            eddy=.88+.075*math.sin(8*x+17*t)+.04*math.sin(14*x-24*t)
            dens.append(float(envelope*fog*eddy))
            if i+1<nx and j+1<ny:
                k=j*nx+i; faces.append((k,k+1,k+1+nx,k+nx))
    obj,alpha=_soft_mesh(name,verts,faces,dens,(.70,.67,.68))
    obj.parent=cam
    depth=17
    for f,x,y,x2,y2,diam,strength in trace:
        dx,dy=x2-x,y-y2
        obj.location=((x-640)*depth/fp,(282-y)*depth/fp,-depth)
        obj.rotation_euler.z=math.atan2(-dx,dy)
        obj.scale=(diam*1.06*depth/fp,math.hypot(dx,dy)*depth/fp,1)
        for prop in ('location','rotation_euler','scale'):
            obj.keyframe_insert(data_path=prop,frame=f)
        alpha.default_value=.29*strength
        alpha.keyframe_insert(data_path='default_value',frame=f)
    _linear(alpha.id_data);_linear(obj)
    _visible(obj,trace[0][0],trace[-1][0])
    return obj


def build_atmosphere():
    scene=bpy.context.scene
    cam=scene.camera
    fp=cam.data.lens*1280/cam.data.sensor_width
    world=sr.fx.stars(scene,.18,215)
    # Preserve the library's pinpoint profile while dimming the starfield.
    bg=next(n for n in world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs['Color'].default_value=(.13,.16,.15,1)
    return [_glint(cam,fp),_vent(cam,fp,"Gas vent • release",EARLY_JET),
            _vent(cam,fp,"Gas vent • second correction",LATE_JET)]
