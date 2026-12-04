"""Author, render and independently reopen the editable Studio assembly."""
import sys, json, math
from pathlib import Path
import numpy as np
import bpy
from mathutils import Matrix,Vector

ROOT=Path(__file__).resolve().parents[2]
STUDY=ROOT/"notes/nose3/Blue"
args=sys.argv[sys.argv.index("--")+1:]
pair="pair" in args
folder=ROOT.parent/"toq-oh/export"/("scene_blue_yellow_B1" if pair else "scene_blue_B1")
file=STUDY/("Blue_Yellow_B1.blend" if pair else "Blue_B1.blend")
read=lambda p:json.loads(p.read_text(encoding="utf8"))
spec=read(folder/"scene.json")
anim=read(folder/"animation.json")
dtype=np.dtype([("norm","<f4",3),("vertices","<f4",(3,3)),("attr","<u2")])
matkeys=list(spec["materials"])
scene=bpy.context.scene

def source_geometry(group):
    key=group["id"].removeprefix("b_")
    if key in ("s_nose","f_nose"):
        source=STUDY/"build"/key[0].upper()
        for q in read(source/"manifest.json")["solids"]:
            with np.load(source/q["file"]) as data:
                used,local=np.unique(data["mat"],return_inverse=True)
                yield ("b_" if pair else "")+q["name"],data["v"].astype(np.float32),data["f"].astype(np.int32),[matkeys[i] for i in used],local
    else:
        for q in group["pieces"]:
            triangles=np.fromfile(folder/q["mesh"],dtype=dtype,offset=84)["vertices"]
            v,idx=np.unique(triangles.reshape(-1,3),axis=0,return_inverse=True)
            yield q["name"],v,idx.reshape(-1,3).astype(np.int32),[q["material"]],None

def author():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for key,rec in spec["materials"].items():
        mat=bpy.data.materials.new(key);mat.diffuse_color=(*rec["color"],1);mat.use_nodes=True
        bs=mat.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value=mat.diffuse_color
        bs.inputs["Metallic"].default_value=rec.get("metallic",0)
        bs.inputs["Roughness"].default_value=rec.get("roughness",.32)
    for group in spec["parts"]:
        key=group["id"]
        col=bpy.data.collections.new(key);scene.collection.children.link(col)
        node=bpy.data.objects.new(key+" | joint",None);col.objects.link(node);node.empty_display_size=2
        node.rotation_mode="QUATERNION";last=None
        for i,row in enumerate(anim["tracks"][key]):
            position,quat,scale=Matrix(np.reshape(row,(4,4)).tolist()).decompose()
            if last is not None:quat.make_compatible(last)
            node.location=position;node.rotation_quaternion=quat;node.scale=scale
            last=quat.copy()
            for prop in ("location","rotation_quaternion","scale"):
                node.keyframe_insert(data_path=prop,frame=i,group=key)
        for name,v,f,keys,ids in source_geometry(group):
            mesh=bpy.data.meshes.new(name);mesh.vertices.add(len(v));mesh.vertices.foreach_set("co",v.ravel())
            mesh.loops.add(f.size);mesh.loops.foreach_set("vertex_index",f.ravel())
            mesh.polygons.add(len(f));mesh.polygons.foreach_set("loop_start",np.arange(0,f.size,3,dtype=np.int32))
            for k in keys:mesh.materials.append(bpy.data.materials[k])
            if ids is not None:mesh.polygons.foreach_set("material_index",ids.astype(np.int32))
            mesh.update(calc_edges=True);mesh.set_sharp_from_angle(angle=math.radians(26))
            normals=np.empty((len(f),3),np.float32);mesh.polygons.foreach_get("normal",normals.ravel())
            mesh.polygons.foreach_set("use_smooth",np.max(np.abs(normals),axis=1)<.99997)
            obj=bpy.data.objects.new(name,mesh);col.objects.link(obj);obj.parent=node
    scene.timeline_markers.clear()
    for event in anim["events"]:scene.timeline_markers.new(event["name"],frame=event["frame"])
    scene.frame_start=0;scene.frame_end=anim["frame_count"]-1;scene.render.fps=anim["fps"]
    scene.frame_set(149 if pair else 0)
    bpy.ops.object.camera_add();scene.camera=bpy.context.object;scene.camera.data.type="ORTHO";scene.camera.data.clip_end=2500
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get("Background");bg.inputs["Color"].default_value=(.32,.35,.38,1);bg.inputs["Strength"].default_value=.60
    for name in ("Broad key","Fill","Edge"):
        bpy.ops.object.light_add(type="AREA")
        obj=bpy.context.object;obj.name=name;obj.data.shape="DISK"
    scene.render.engine="CYCLES";scene.cycles.samples=12;scene.cycles.use_denoising=True
    if pair:view((-31,29,199),(-1,.73,.27),463,(840,1024))
    else:
        view((190,0,23),(-.23,1,.44),465,(1280,720))
        frame_train()
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            sp=area.spaces.active;sp.overlay.show_overlays=False;sp.shading.color_type="MATERIAL"
            sp.shading.light="STUDIO";sp.region_3d.view_rotation=scene.camera.rotation_euler.to_quaternion()
            sp.region_3d.view_location=Vector((-31,29,199) if pair else (190,0,23));sp.region_3d.view_distance=530;sp.clip_end=3000
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)

def view(target,direction,span,size):
    focus=Vector(target);direct=Vector(direction).normalized();cam=scene.camera
    cam.location=focus+direct*720;cam.rotation_euler=(-direct).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale=span;scene.render.resolution_x,scene.render.resolution_y=size
    scene.render.resolution_percentage=100
    scale=max(1.,span/155)
    for name,delta,energy,radius in [("Broad key",(-40,62,86),44000,62),("Fill",(55,18,37),18000,50),("Edge",(3,-58,79),45000,65)]:
        light=bpy.data.objects[name];light.location=focus+Vector(delta)*scale
        light.rotation_euler=(focus-light.location).to_track_quat("-Z","Y").to_euler()
        light.data.energy=energy*scale*scale;light.data.size=radius*scale

def frame_train():
    # The train becomes a tall leg. Center and fit the animated inspection
    # camera from the actual rigid objects at each recorded pose.
    cam=scene.camera
    basis=np.asarray(cam.rotation_euler.to_matrix())
    clouds={}
    for g in spec["parts"]:
        children=bpy.data.objects[g["id"]+" | joint"].children
        clouds[g["id"]]=np.asarray([tuple(c) for o in children for c in o.bound_box])
    tracks={k:np.reshape(v,(-1,4,4)) for k,v in anim["tracks"].items()}
    aspect=scene.render.resolution_x/scene.render.resolution_y
    lamps=[bpy.data.objects[k] for k in ("Broad key","Fill","Edge")]
    offsets=[np.asarray(light.location)-np.array([190.,0.,23.]) for light in lamps]
    for i in range(anim["frame_count"]):
        clouds_in_camera=[]
        for k,v in clouds.items():
            m=tracks[k][i]
            clouds_in_camera.append((v@m[:3,:3].T+m[:3,3])@basis)
        points=np.concatenate(clouds_in_camera)
        lo=points.min(0);hi=points.max(0);ext=hi-lo
        target=basis@((hi+lo)/2)
        cam.location=Vector(target+basis[:,2]*720)
        cam.data.ortho_scale=float(max(ext[0],ext[1]*aspect)*1.11)
        cam.keyframe_insert(data_path="location",frame=i)
        cam.data.keyframe_insert(data_path="ortho_scale",frame=i)
        for light,offset in zip(lamps,offsets):
            light.location=Vector(target+offset);light.keyframe_insert(data_path="location",frame=i)
    scene.frame_set(0)

def renders():
    if not pair:
        # Use an independent review camera for the static reference angles.
        cam=scene.camera.copy();cam.data=cam.data.copy()
        cam.animation_data_clear();cam.data.animation_data_clear()
        scene.collection.objects.link(cam);scene.camera=cam
        for k in ("Broad key","Fill","Edge"):bpy.data.objects[k].animation_data_clear()
    dest=STUDY/"views"/next((s[6:] for s in args if s.startswith("stage=")),"final")
    dest.mkdir(parents=True,exist_ok=True)
    def shot(name):
        scene.render.filepath=str(dest/(name+".png"));bpy.ops.render.render(write_still=True)
    scene.cycles.samples=5
    if pair:
        shot("yellow_docked")
        for label,frame in (("approach",47),("seated",149),("withdrawn",282)):
            scene.frame_set(frame);view((-31,44,331),(-.85,.18,.42),132,(720,480));shot(label)
        return
    for key,cx,sgn,span in (("f",12,-1,101),("s",382,1,84)):
        for name,eye,ortho in (("top",(0,0,1),span),("side",(0,1,.01),span),("clean",(0,-1,.055),span),
                              ("turn",(.82*sgn,1,.70),span*1.13),("face",(1.15*sgn,.035,1.02),span*1.19),
                              ("low",(4*sgn,.11,.22),span*.86)):
            view((cx,0,22),eye,ortho,(720,448))
            if name=="top":
                scene.camera.rotation_euler=(0,0,math.pi if key=="f" else 0)
            if name=="face":
                # Place the strip where the raised inner pane reflects it. The
                # adjacent outer pane then shows its own, different normal.
                light=bpy.data.objects["Fill"]
                probe=Vector((3.0 if key=="f" else 373.8,-4.9,90))
                hit,point,normal,*_=scene.ray_cast(bpy.context.evaluated_depsgraph_get(),probe,Vector((0,0,-1)))
                if hit:
                    incoming=Vector(eye).normalized()
                    bounce=(normal*(2*normal.dot(incoming))-incoming).normalized()
                    light.location=point+bounce*94
                    light.rotation_euler=(-bounce).to_track_quat("-Z","Y").to_euler()
                    light.data.shape="RECTANGLE";light.data.size=54;light.data.size_y=26
                    light.data.energy=42000
            shot(key+"_"+name)
            bpy.data.objects["Fill"].data.shape="DISK"
        if key=="f":
            view((46,0,25),(0,1,.025),87,(720,410));shot("a_bore")
    view((190,0,23),(-.17,1,.42),455,(1410,420));shot("train")
    if "clay" in args:
        clay=bpy.data.materials.new("Clay review");clay.use_nodes=True
        bs=clay.node_tree.nodes.get("Principled BSDF");bs.inputs["Base Color"].default_value=(.37,.37,.37,1);bs.inputs["Roughness"].default_value=.36
        scene.view_layers[0].material_override=clay
        for key,cx,sgn,span in (("f",12,-1,101),("s",382,1,84)):
            view((cx,0,22),(.82*sgn,1,.63),span,(720,448));shot(key+"_clay")

def check():
    discrepancy=0;objects=0;triangles=0
    for group in spec["parts"]:
        key=group["id"];joint=bpy.data.objects[key+" | joint"]
        for name,v,f,keys,ids in source_geometry(group):
            obj=bpy.data.objects[name];mesh=obj.data;assert obj.parent==joint
            xyz=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get("co",xyz)
            ix=np.empty(len(mesh.loops),np.int32);mesh.loops.foreach_get("vertex_index",ix)
            assert np.array_equal(v,xyz.reshape(-1,3)) and np.array_equal(f,ix.reshape(-1,3)),name
            assert [m.name for m in mesh.materials]==keys,name
            if ids is not None:
                material=np.empty(len(f),np.int32);mesh.polygons.foreach_get("material_index",material);assert np.array_equal(material,ids)
            objects+=1;triangles+=len(f)
    for i in range(anim["frame_count"]):
        scene.frame_set(i)
        for key,frames in anim["tracks"].items():
            delta=np.max(np.abs(np.asarray(bpy.data.objects[key+" | joint"].matrix_world)-np.reshape(frames[i],(4,4))))
            discrepancy=max(discrepancy,float(delta))
    assert discrepancy<.00012,discrepancy
    assert sorted((e.name,e.frame) for e in scene.timeline_markers)==sorted((e["name"],e["frame"]) for e in anim["events"])
    assert scene.frame_start==0 and scene.frame_end==anim["frame_count"]-1 and scene.render.fps==anim["fps"]
    result=dict(file=file.name,objects=objects,triangles=triangles,frames=anim["frame_count"],maximum_matrix_error=discrepancy)
    (STUDY/(file.stem+"_native_check.json")).write_text(json.dumps(result,indent=2));print(result)

if "make" in args:author()
if "render" in args:renders()
if "check" in args:check()
