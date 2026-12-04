import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Quaternion, Vector
from tools.sfm_scaffold import _read_points

HERE = Path(__file__).resolve().parent
SHOT = HERE.parents[1] / "shots/l8_spine"
FOCAL = 98.61 * 1280 / 36
WIDTH = 1.22
EDGE_GAIN = 12.2


def jacket(name, facet):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (.009*facet,.014*facet,.013*facet,1)
    bs.inputs["Roughness"].default_value = .52
    bs.inputs["Metallic"].default_value = .31
    bs.inputs["Specular IOR Level"].default_value = .17
    info = nt.nodes.new("ShaderNodeObjectInfo")
    nt.links.new(info.outputs["Color"],bs.inputs["Emission Color"])
    coord = nt.nodes.new("ShaderNodeTexCoord")
    scale = nt.nodes.new("ShaderNodeVectorMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = (2.5,26,1.5)
    nt.links.new(coord.outputs["Generated"],scale.inputs[0])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.8
    noise.inputs["Detail"].default_value = 2.5
    nt.links.new(scale.outputs[0],noise.inputs["Vector"])
    response = nt.nodes.new("ShaderNodeMapRange")
    response.inputs["To Min"].default_value = facet*EDGE_GAIN*.63
    response.inputs["To Max"].default_value = facet*EDGE_GAIN*1.4
    nt.links.new(noise.outputs["Fac"],response.inputs["Value"])
    nt.links.new(response.outputs[0],bs.inputs["Emission Strength"])
    return mat


def rail_profile(name, rail, palette):
    if rail:
        section = [(-1,-.45),(-.97,.25),(-.75,.55),(-.59,.51),(-.57,.2),
                   (-.35,.18),(-.32,.45),(.04,.49),(.24,.34),(.32,.10),
                   (.63,.13),(.67,.30),(.85,.27),(1,-.2),(.86,-.5)]
        shades = [0,1,2,1,0,0,1,2,1,0,0,1,0,0,0]
    else:
        section = [(math.cos(i*math.tau/10), math.sin(i*math.tau/10)) for i in range(10)]
        shades = [1,2,2,1,0,0,0,0,0,1]
    n = len(section)
    verts = [(x,y,z) for y in (-1,1) for x,z in section]
    faces = [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    for m in palette:
        mesh.materials.append(m)
    for p,s in zip(mesh.polygons,shades):
        p.material_index = s
        p.use_smooth = not rail
    return mesh


def build():
    tracks = json.loads((HERE/"cable_survey.json").read_text())
    keys = json.loads((SHOT/"cam_dense.json").read_text())
    point_cloud = _read_points(SHOT/"sfm/points_0.ply")["xyz"]
    poses = {}
    for k in keys:
        loc = Vector(k["loc"])
        rot = Euler(tuple(math.radians(v) for v in k["rot"])).to_quaternion()
        view = (point_cloud - np.array(loc)) @ np.array(rot.to_matrix())
        depth = -view[:,2]
        inside = (depth>1) & (abs(view[:,0])*FOCAL<depth*690) & (abs(view[:,1])*FOCAL<depth*340)
        dist = float(np.median(depth[inside])) if inside.any() else 100
        poses[k["f"]] = loc, rot, dist
    palette = [jacket("Rail / "+name, value) for name,value in
               [("recess",.08),("anodised shoulder",.38),("polished rib",1.0)]]
    meshes = [rail_profile("Round tension strand",False,palette),
              rail_profile("Folded twin-web service extrusion",True,palette)]
    traces = json.loads((HERE/"cable_lines.json").read_text())["frames"]["2821"]["lines"]
    for idx, data in enumerate(tracks):
        rows = np.array(data)
        first,last = int(rows[0,0]),int(rows[-1,0])
        rng = np.random.default_rng(idx+147)
        median_w = np.median(rows[:,3])
        rail = median_w > 6
        obj = bpy.data.objects.new(f"{'Service rail' if rail else 'Tension cable'} {idx:03}",meshes[int(rail)])
        bpy.context.scene.collection.objects.link(obj)
        obj.rotation_mode = "QUATERNION"
        # More substantial guides run closer to the clamp decks; the fine
        # stays continue behind the decks across the intervening black lanes.
        depth_factor = rng.uniform(1.18,1.68) if rail else rng.uniform(1.44,1.98)
        depth = poses[(first+last)//2][2]*depth_factor
        peak = np.clip(np.median(rows[:,4]),8,85)
        light = .0035 + (peak/255)**2*.50
        obj.color = (.70*light,.91*light,.90*light,1)
        for f, x, slope, w, _ in rows:
            frame = int(f)
            loc, rot, _ = poses[frame]
            if frame == 2821 and f"rail{idx}.ridge" in traces:
                (x0,y0),(x1,y1) = traces[f"rail{idx}.ridge"]["pts"]
                slope = (x1-x0)/(y1-y0)
                x = x0+(282-y0)*slope
            obj.location = loc + rot @ Vector(((x-640)*depth/FOCAL,0,-depth))
            obj.rotation_quaternion = rot @ Quaternion((0,0,1), math.atan(slope))
            fade = min(1,(frame-first+1)/3 if first>2805 else 1,(last-frame+1)/3 if last<2984 else 1)
            rad = depth * w * WIDTH * .5 / FOCAL
            obj.scale = (rad*fade, depth*370/FOCAL, rad*fade)
            for prop in ("location","rotation_quaternion","scale"):
                obj.keyframe_insert(prop,frame=frame)
        # The asset preview uses frame one. Display one simultaneous set of
        # cable observations; later observations often track the same rail.
        rest = next((r for r in rows if int(r[0])==2821),None)
        if rest is None:
            obj.location = (3,-20,-25)
            obj.scale = (0,0,0)
        else:
            _,x,slope,w,_ = rest
            loc,rot,_ = poses[2821]
            obj.location = loc+rot@Vector(((x-640)*depth/FOCAL,0,-depth))
            obj.rotation_quaternion = rot@Quaternion((0,0,1),math.atan(slope))
            rad = depth*w*WIDTH*.5/FOCAL
            obj.scale = (rad,depth*370/FOCAL,rad)
        for prop in ("location","rotation_quaternion","scale"):
            obj.keyframe_insert(prop,frame=1)
        for frame,hidden in [(1,rest is None),(first-1,True),(first,False),(last,False),(last+1,True)]:
            obj.hide_render = hidden
            obj.keyframe_insert("hide_render",frame=frame)
        for fc in sr.util.fcurves_of(obj):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT" if fc.data_path=="hide_render" else "LINEAR"
    front = json.loads((HERE/"foreground_stays.json").read_text())
    for i,(depth,width) in enumerate(((73,48),(91,25),(53,38))):
        ob = bpy.data.objects.new(f"Foreground wrapped stay {i+1}",meshes[1])
        bpy.context.scene.collection.objects.link(ob)
        ob.color = (.0011,.00175,.00165,1)
        ob.rotation_mode = "QUATERNION"
        for frame,*xs in front:
            if frame>2828: break
            x=xs[i]
            slope=(620-x)*(.00034-(frame-2805)*.0000028)
            loc,rot,_ = poses[frame]
            ob.location = loc+rot@Vector(((x-640)*depth/FOCAL,0,-depth))
            ob.rotation_quaternion = rot@Quaternion((0,0,1),math.atan(slope))
            taper = min(1,(2829-frame)/8)
            ob.scale = (width*depth*.5/FOCAL*taper,370*depth/FOCAL,width*depth*.5/FOCAL*taper)
            for prop in ("location","rotation_quaternion","scale"):
                ob.keyframe_insert(prop,frame=frame)
        for frame,hidden in ((1,False),(2829,True)):
            ob.hide_render=hidden
            ob.keyframe_insert("hide_render",frame=frame)
