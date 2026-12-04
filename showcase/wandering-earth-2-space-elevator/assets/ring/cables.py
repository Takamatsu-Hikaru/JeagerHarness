"""Shot-specific tether fan for the ring flythroughs.

Thin strands follow angular tracks through their shared vanishing point. The
carriers have a recessed central face, one sunlit lip and a darker return.
Each strand extends in depth between the station and the passing camera.
"""
import json
import math
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def _material(name, rgb, metal, rail=False):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.diffuse_color=(*rgb,1)
    surface=m.node_tree.nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value=(*rgb,1)
    if rail:
        # The projected carrier faces subtend kilometres of structure. A flat
        # film-gate face catching one specular sun reflection turns the entire
        # beam white. Use its measured broad shadow and rolled-edge values.
        nt=m.node_tree
        tex=nt.nodes.new("ShaderNodeTexCoord")
        noise=nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value=7.5
        noise.inputs["Detail"].default_value=2.
        nt.links.new(tex.outputs["Generated"],noise.inputs["Vector"])
        cloud=nt.nodes.new("ShaderNodeMath")
        cloud.operation="MULTIPLY_ADD"
        cloud.inputs[1].default_value=.95
        cloud.inputs[2].default_value=.86
        nt.links.new(noise.outputs["Fac"],cloud.inputs[0])
        emission=nt.nodes.new("ShaderNodeEmission")
        emission.inputs["Color"].default_value=(*rgb,1)
        nt.links.new(cloud.outputs[0],emission.inputs["Strength"])
        nt.links.new(emission.outputs[0],nt.nodes.get("Material Output").inputs["Surface"])
        return m
    surface.inputs["Metallic"].default_value=metal
    surface.inputs["Roughness"].default_value=.53
    surface.inputs["Emission Color"].default_value=(*rgb,1)
    surface.inputs["Emission Strength"].default_value=.77
    return m


def build_fan(cam, shot, near=35., far=1600., start=None, end=None, brightness=1., width=1.):
    """Build camera-local geometry. near/far are camera-local view depths."""
    data=json.loads((ROOT/"shots"/shot/"sfm/cable_tracks.json").read_text())
    vps={int(k):v for k,v in data["vp"].items()}
    start=min(vps) if start is None else start
    end=max(vps) if end is None else end
    fs=np.arange(start,end+1)
    traces=[t for t in data["tracks"] if t["keys"][0][0]<=end and t["keys"][-1][0]>=start]
    vp=np.array([vps[int(f)] for f in fs])
    lens=cam.data.lens*1280/cam.data.sensor_width
    cols, faces, material_ids=[],[],[]
    cursor=0
    for t in traces:
        observed=np.array(t["keys"])
        theta=np.deg2rad(np.interp(fs,observed[:,0],observed[:,1]))
        direction=np.stack([np.cos(theta),np.sin(theta)],axis=1)
        normal=np.stack([-direction[:,1],direction[:,0]],axis=1)
        # Enter and leave frame progressively as the highlight is occluded.
        rise=np.ones(len(fs)) if observed[0,0]==min(vps) else np.clip((fs-observed[0,0]+1)/3,0,1)
        drop=np.ones(len(fs)) if observed[-1,0]==max(vps) else np.clip((observed[-1,0]-fs+1)/3,0,1)
        gain=np.minimum(rise,drop)*width
        ref_dist=np.maximum(600,np.abs(vp[:,1]-282))
        # Clip against a padded film gate to keep the carrier ends outside view.
        infinity=1.e8
        tmin=np.zeros(len(fs))
        tmax=np.full(len(fs),infinity)
        for ax,low,high in ((0,-70,1350),(1,-70,634)):
            delta=direction[:,ax].copy()
            delta[np.abs(delta)<1.e-7]=1.e-7
            a,b=(low-vp[:,ax])/delta,(high-vp[:,ax])/delta
            tmin=np.maximum(tmin,np.minimum(a,b))
            tmax=np.minimum(tmax,np.maximum(a,b))
        valid=tmax>tmin
        tmax=np.where(valid,tmax,tmin+1)
        tmin=np.maximum(tmin,4.)
        gain*=valid
        rail=t["kind"]=="rail"
        offsets=[-.50,-.455,-.335,.395,.465,.50] if rail else [-.5,.5]
        count=len(offsets)
        for radii,depth in ((tmin,far),(tmax,near)):
            point=vp+direction*radii[:,None]
            halfwidth=t["width"]*radii/ref_dist*gain
            for off in offsets:
                px=point+normal*(halfwidth*off)[:,None]
                cols.append(np.column_stack(((px[:,0]-640)*depth/lens,(282-px[:,1])*depth/lens,
                                            np.full(len(fs),-depth))))
        indices=([8,6,5,7,6] if rail else [t["shade"]])
        for j in range(count-1):
            faces.append((cursor+j,cursor+count+j,cursor+count+j+1,cursor+j+1))
        material_ids.extend(indices)
        cursor+=2*count
    vertices=np.ascontiguousarray(np.stack(cols,axis=1),dtype=np.float32)
    mesh=bpy.data.meshes.new(f"{shot}_tether_sections")
    mesh.from_pydata(vertices[0].tolist(),[],faces)
    obj=bpy.data.objects.new(f"Tether fan {start}-{end}",mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent=cam
    obj.visible_shadow=False
    for k,value in enumerate([.100,.17,.235,.35,.49,.017,.009,.024,.043]):
        rgb=tuple(value*brightness*v for v in ((.83,.95,1.) if k<5 else (.60,.91,.91)))
        mesh.materials.append(_material(f"Tether {start} finish {k}",rgb,.55 if k<5 else .30,k>=5))
    for poly,idx in zip(mesh.polygons,material_ids):
        poly.material_index=idx
    obj.shape_key_add(name="Basis")
    mesh.shape_keys.use_relative=False
    for i,f in enumerate(fs):
        if i:
            key=obj.shape_key_add(name=f"Tethers {f}",from_mix=False)
            key.interpolation="KEY_LINEAR"
            key.data.foreach_set("co",vertices[i].ravel())
        mesh.shape_keys.eval_time=i*10.
        mesh.shape_keys.keyframe_insert("eval_time",frame=int(f))
    for fc in mesh.shape_keys.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation="LINEAR"
    for f,hidden in ((start-1,True),(start,False),(end,False),(end+1,True)):
        obj.hide_render=hidden
        obj.keyframe_insert("hide_render",frame=f)
    return obj
