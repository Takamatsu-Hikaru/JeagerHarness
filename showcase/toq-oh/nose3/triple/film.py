"""Build the portable editable assembly, camera cuts and full-frame render."""
from pathlib import Path
import bpy
import numpy as np
import json, math, sys, os
from mathutils import Vector, Matrix

ROOT=Path(__file__).resolve().parents[2]
ARGS=sys.argv[sys.argv.index("--")+1:]
FIVE="five" in ARGS
WORK=ROOT/("notes/five" if FIVE else "notes/triple"); MEDIA=WORK/"media"; OUT=WORK/"delivery"
SCENE=ROOT.parent/"toq-oh/export"/("scene_five_ToQOh" if FIVE else "scene_triple_RGB")
FILE=OUT/("五车合体-ToQOh.blend" if FIVE else "三车合体-RGB1.blend")
def read(p):return json.loads(p.read_text(encoding="utf8"))
spec=read(SCENE/"scene.json");ani=read(SCENE/"animation.json")
track={k:np.array(v).reshape(-1,4,4) for k,v in ani["tracks"].items()}
dt=np.dtype([("norm","<f4",3),("v","<f4",(3,3)),("a","<u2")])
scene=bpy.context.scene
matlist=list(read(ROOT.parent/"toq-oh/export/scene_green_C5/scene.json")["materials"])
frames=ani["frame_count"]

def physical_heads(gid):
    short=gid[2:];k=gid[0]
    if k=="b":
        path=ROOT/"notes/nose3/Blue/build"/short[0].upper()
        parts=[(q["name"],path/q["file"]) for q in read(path/"manifest.json")["solids"]]
    else:
        path=ROOT/("notes/nose3/N3C/assembly/solids" if short=="f_nose" else "notes/nose3/N3C/chest/solids")
        parts=[(q["name"],path/(q["name"]+".npz")) for q in read(path/"parts.json")]
    for name,file in parts:
        with np.load(file) as data:
            ids,idx=np.unique(data["mat"],return_inverse=True)
            yield k+"_"+name,data["v"].astype(np.float32),data["f"].astype(np.int32),[k+"_"+matlist[i] for i in ids],idx

def geometry(g):
    key=g["id"]
    if key in ("g_f_nose","b_f_nose","g_s_nose","b_s_nose"):
        yield from physical_heads(key)
        return
    for q in g["pieces"]:
        tri=np.fromfile(SCENE/q["mesh"],dt,offset=84)["v"]
        v,idx=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
        yield q["name"],v,idx.reshape(-1,3).astype(np.int32),[q["material"]],None

def material(key,color,metal,rough):
    mat=bpy.data.materials.new(key);mat.use_nodes=True;mat.diffuse_color=(*color,1)
    bs=mat.node_tree.nodes.get("Principled BSDF");bs.inputs["Base Color"].default_value=mat.diffuse_color
    bs.inputs["Metallic"].default_value=metal;bs.inputs["Roughness"].default_value=rough
    return mat

def create_materials():
    # Load the approved native optical materials (especially the smoke visor).
    red=ROOT.parent/"red-ressha/models/red-ressha-final.blend"
    names=[k[2:] for k in spec["materials"] if k.startswith("r_")]
    with bpy.data.libraries.load(str(red),link=False) as (available,library):
        library.materials=[k for k in names if k in available.materials]
    redmats={m.name:m for m in library.materials if m}
    for key,desc in spec["materials"].items():
        if key.startswith("r_") and key[2:] in redmats:
            redmats[key[2:]].name=key
        else:material(key,desc["color"],desc.get("metallic",0),desc.get("roughness",.3))

def load_parts():
    create_materials();clouds={}
    for g in spec["parts"]:
        key=g["id"];col=bpy.data.collections.new(key);scene.collection.children.link(col)
        node=bpy.data.objects.new(key,None);col.objects.link(node);node.empty_display_size=.4
        node.rotation_mode="QUATERNION";prior=None
        for i,m in enumerate(track[key]):
            loc,q,sz=Matrix(m.tolist()).decompose()
            if prior is not None:q.make_compatible(prior)
            prior=q.copy();node.location=loc;node.rotation_quaternion=q;node.scale=sz
            for prop in ("location","rotation_quaternion","scale"):node.keyframe_insert(data_path=prop,frame=i,group=key)
        boxes=[]
        for name,v,f,keys,ids in geometry(g):
            label=name.replace(" / "," · ")
            mesh=bpy.data.meshes.new(label);mesh.vertices.add(len(v));mesh.vertices.foreach_set("co",v.ravel())
            mesh.loops.add(f.size);mesh.loops.foreach_set("vertex_index",f.ravel())
            mesh.polygons.add(len(f));mesh.polygons.foreach_set("loop_start",np.arange(0,f.size,3,dtype=np.int32))
            for k in keys:mesh.materials.append(bpy.data.materials[k])
            if ids is not None:mesh.polygons.foreach_set("material_index",ids.astype(np.int32))
            mesh.update(calc_edges=True);mesh.set_sharp_from_angle(angle=math.radians(27))
            n=np.empty((len(f),3),np.float32);mesh.polygons.foreach_get("normal",n.ravel())
            mesh.polygons.foreach_set("use_smooth",np.max(np.abs(n),axis=1)<.99997)
            obj=bpy.data.objects.new(label,mesh);col.objects.link(obj);obj.parent=node
            lo=v.min(0);hi=v.max(0)
            boxes.extend([(x,y,z) for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])])
        clouds[key]=np.array(boxes)
    return clouds

def lighting():
    ground=material("Satin graphite",(.026,.034,.048),.24,.305)
    # Extend the floor into a curved cyclorama so the horizon never cuts the face.
    radius=1050.;sweep=400.;segments=96
    profile=[(0.,-.08),(radius,-.08)]
    for theta in np.linspace(0,np.pi/2,19)[1:]:
        profile.append((radius+sweep*np.sin(theta),sweep*(1-np.cos(theta))-.08))
    profile.append((radius+sweep,2600))
    v=[(0.,0.,profile[0][1])];f=[]
    for row,(r,z) in enumerate(profile[1:]):
        first=len(v);ang=np.linspace(0,2*np.pi,segments,endpoint=False)
        v.extend([(r*np.cos(a),r*np.sin(a),z) for a in ang])
        for j in range(segments):
            k=(j+1)%segments
            f.append((0,first+j,first+k) if row==0 else (first-segments+j,first+j,first+k,first-segments+k))
    mesh=bpy.data.meshes.new("Cyclorama");mesh.from_pydata(v,[],f);mesh.materials.append(ground);mesh.update()
    mesh.polygons.foreach_set("use_smooth",np.ones(len(f),bool))
    stage=bpy.data.objects.new("Stage",mesh);scene.collection.objects.link(stage)
    world=scene.world
    if world is None:world=bpy.data.worlds.new("Studio");scene.world=world
    world.use_nodes=True;bg=world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value=(.23,.27,.35,1);bg.inputs["Strength"].default_value=.38
    lights=[
        ("Key | overhead",(-240,-230,675),(0,0,175),1760000,420,240,(1.,.90,.79)),
        ("Strip | blue shoulder",(100,350,440),(0,0,200),1150000,410,100,(.71,.84,1.)),
        ("Strip | green shoulder",(130,-340,345),(-10,0,205),1250000,315,85,(.85,.92,1.)),
        ("Front | face",(-390,95,395),(-10,0,295),930000,170,320,(1.,.97,.91)),
        ("Low fill",(-270,-160,130),(0,0,100),260000,180,200,(.69,.80,1.)),
        ("Carriage sweep",(295,85,345),(190,0,35),760000,250,65,(.89,.91,1.))]
    for name,loc,target,energy,sx,sy,col in lights:
        data=bpy.data.lights.new(name,type="AREA");data.shape="RECTANGLE";data.size=sx;data.size_y=sy
        data.energy=energy;data.color=col
        obj=bpy.data.objects.new(name,data);scene.collection.objects.link(obj);obj.location=loc
        obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
    scene.render.engine="CYCLES";scene.cycles.samples=12;scene.cycles.use_denoising=True
    scene.render.use_persistent_data=True;scene.view_settings.view_transform="AgX"
    scene.render.resolution_x=1280;scene.render.resolution_y=720;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="JPEG";scene.render.image_settings.quality=94

def blend(t):return t*t*(3-2*t)
def mix(a,b,t):return np.asarray(a)*(1-t)+np.asarray(b)*t
def make_cameras(clouds):
    # Each cut has its own real camera. Native playback and the film share them.
    allkeys=list(clouds)
    def points(i,keys):
        return np.concatenate([clouds[k]@track[k][i,:3,:3].T+track[k][i,:3,3] for k in keys])
    def target(i,mode):
        if mode in ("pink","yellow"):
            p=points(i,[("p" if mode=="pink" else "y")+"_shoulder"])
            return .5*(p.max(0)+p.min(0)) + [0,0,-15]
        if mode in ("p_body","y_body"):
            p=points(i,[k for k in allkeys if k.startswith(mode[0]+"_")])
            return .5*(p.max(0)+p.min(0))
        if mode=="formation":return np.zeros(3)
        if mode=="red":
            p=points(i,[k for k in allkeys if k.startswith("r_")]);return (p.max(0)+p.min(0))*.5
        if mode=="face":
            p=points(i,["r_HEAD_sculpture"]);return (p.max(0)+p.min(0))*.5+[0,0,-9]
        return {"start":[165,0,23],"rise":[-4,0,172],"green":[-26,-39,312],"blue":[-20,31,300],
                "chest":[-41,0,350],"headrise":[-11,0,361],"hero":[-30,0,195]}[mode]
    sections=[
        (0,42,"Approach","start",[-.68,-1,.60],[-.87,-1,.48],505,520),
        (43,122,"Crimson | fold","red",[-.34,-1,.46],[-.64,-1,.35],365,295),
        (123,161,"Rise","rise",[-1,.62,.32],[-1,.38,.23],770,690),
        (162,193,"Twin chest","chest",[-1,-.50,.38],[-1,-.27,.26],530,460),
        (194,251,"Green | slide","green",[-.83,-.54,.38],[-1,-.34,.28],215,183),
        (252,319,"Blue | slide","blue",[-.95,.66,.42],[-1,.39,.21],265,188),
        (320,400,"Head carrier","headrise",[-.62,-1,.38],[-1,-.30,.22],319,311),
        (401,431,"Face","face",[-1,.16,.15],[-1,-.09,.08],144,125),
        (432,frames-1,"Formation","hero",[-1,.42,.20],[-1,-.20,.13],815,770)]
    if FIVE:
        sections=[
            (0,44,"五车并行","start",[-.7,-.80,.89],[-.76,-.86,.72],515,495),
            (45,93,"红车折叠","red",[-.40,-1,.48],[-.67,-1,.39],390,335),
            (94,150,"两腿起立","formation",[-.88,.82,.44],[-1,.68,.34],700,650),
            (151,193,"两片胸甲翻正","chest",[-1,-.53,.43],[-1,-.29,.34],560,490),
            (194,251,"绿车入轨","green",[-.89,-.56,.41],[-1,-.40,.33],255,205),
            (252,286,"蓝车就位","formation",[-1,.63,.31],[-1,.57,.24],650,610),
            (287,315,"蓝车锁止","blue",[-1,.54,.36],[-1,.36,.27],232,205),
            (316,344,"双臂起立","formation",[-1,-.33,.31],[-1,-.23,.23],680,600),
            (345,363,"粉车就位","p_body",[-.95,-.54,.32],[-1,-.48,.22],445,420),
            (364,397,"粉臂扣绿肩","pink",[-1,-.48,.38],[-1,-.30,.27],218,180),
            (398,425,"黄车翻肩","y_body",[-.96,.56,.32],[-1,.47,.25],450,402),
            (426,463,"黄臂扣蓝肩","yellow",[-1,.52,.41],[-1,.36,.31],216,180),
            (464,544,"红车头架翻出","headrise",[-.68,-1,.40],[-1,-.29,.24],355,329),
            (545,573,"面门展开","face",[-1,.14,.14],[-1,-.07,.09],154,133),
            (574,frames-1,"特急王 · 五车合体","hero",[-1,.42,.17],[-1,.04,.09],815,770)]
    for start,end,name,mode,da,db,wa,wb in sections:
        data=bpy.data.cameras.new(name);data.type="PERSP";data.lens=34 if FIVE and name=="两腿起立" else 57
        data.clip_start=.4;data.clip_end=8000
        cam=bpy.data.objects.new("CAM "+name,data);scene.collection.objects.link(cam)
        for i in range(start,end+1):
            f=blend((i-start)/max(1,end-start));dest=np.array(target(i,mode),float)
            dire=Vector(mix(da,db,f)).normalized();w=wa*(1-f)+wb*f
            dist=data.lens/36*w
            if mode in ("start","rise","hero","formation"):
                whole=points(i,allkeys)
                basis=np.asarray((-dire).to_track_quat("-Z","Y").to_matrix())
                cloud=whole@basis
                middle=(cloud.max(0)+cloud.min(0))*.5
                dest=basis@middle
                rel=cloud-middle
                extent=np.maximum(np.abs(rel[:,0]),np.abs(rel[:,1])*16/9)
                dist=float((rel[:,2]+(2*data.lens/36)*extent*(1.07 if mode=="hero" else 1.10)).max())
            cam.location=Vector(dest)+dire*dist
            cam.rotation_euler=(-dire).to_track_quat("-Z","Y").to_euler()
            cam.keyframe_insert(data_path="location",frame=i);cam.keyframe_insert(data_path="rotation_euler",frame=i)
        marker=scene.timeline_markers.new(name,frame=start);marker.camera=cam
        if start==0:scene.camera=cam
    for e in ani["events"]:scene.timeline_markers.new(e["name"],frame=e["frame"])

def author():
    bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
    scene.timeline_markers.clear();clouds=load_parts();lighting();make_cameras(clouds)
    scene.frame_start=0;scene.frame_end=frames-1;scene.render.fps=24
    score=scene.sequence_editor_create().strips.new_sound("五车合体 · 原创配乐" if FIVE else "三车合体 · 原创配乐",str(MEDIA/"assembly-score.wav"),1,0)
    bpy.ops.file.pack_all()
    scene.render.use_sequencer=False
    scene.frame_set(frames-1);cam=scene.camera
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            sp=area.spaces.active;sp.overlay.show_overlays=False;sp.shading.color_type="MATERIAL";sp.clip_end=4000
            sp.region_3d.view_location=Vector((-25,0,198));sp.region_3d.view_distance=665
            sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(FILE),compress=True)

def use_gpu():
    if "cpu" in ARGS:
        scene.cycles.device="CPU";return
    prefs=bpy.context.preferences.addons["cycles"].preferences
    for name in ("CUDA","OPTIX"):
        try:
            prefs.compute_device_type=name;prefs.get_devices()
            enabled=False
            for d in prefs.devices:
                d.use=d.type==name;enabled|=d.use
            if enabled:
                scene.cycles.device="GPU";print("RENDER DEVICE",name,flush=True);return
        except (TypeError,RuntimeError):pass
    scene.cycles.device="CPU";print("RENDER DEVICE CPU",flush=True)
def render():
    if "portrait" in ARGS:
        scene.frame_set(frames-1)
        # The reference is a vertical, nearly frontal photo. Frame head, shoulders and feet.
        objs=[o for g in spec["parts"] for o in bpy.data.objects[g["id"]].children]
        pts=np.array([tuple(o.matrix_world@Vector(c)) for o in objs for c in o.bound_box])
        direction=Vector((-1.,0.,.052)).normalized()
        rotation=(-direction).to_track_quat("-Z","Y")
        basis=np.array(rotation.to_matrix());cloud=pts@basis
        center=basis@((cloud.max(0)+cloud.min(0))*.5)
        camera_data=bpy.data.cameras.new("五车正面");camera_data.type="ORTHO"
        camera_data.ortho_scale=max(np.ptp(cloud[:,1]),np.ptp(cloud[:,0])*1.35)*1.07
        cam=bpy.data.objects.new("五车正面",camera_data);scene.collection.objects.link(cam)
        cam.location=Vector(center)+direction*950;cam.rotation_euler=rotation.to_euler()
        cam.data.clip_start=2;cam.data.clip_end=4000;scene.camera=cam
        scene.render.resolution_x=1000;scene.render.resolution_y=1350;scene.render.resolution_percentage=100
        scene.cycles.device="CPU";scene.cycles.samples=16;scene.cycles.use_denoising=True
        scene.render.filepath=str(MEDIA/"五车终姿正面.jpg")
        bpy.ops.render.render(write_still=True)
        return
    if "eevee" not in ARGS:
        use_gpu()
    preview="preview" in ARGS
    scene.cycles.samples=7 if preview else 12
    if "eevee" in ARGS:
        scene.render.engine="BLENDER_EEVEE_NEXT"
        scene.eevee.taa_render_samples=40 if FIVE else 16
        scene.eevee.shadow_pool_size="64"
        scene.eevee.gi_irradiance_pool_size="16"
        scene.render.use_persistent_data=False
        name="r_HEAD flake silver enamel.002"
        desc=spec["materials"][name]
        flake=material("Facial silver",desc["color"],desc["metallic"],desc["roughness"])
        bpy.data.materials[name].user_remap(flake)
        if FIVE:
            for lamp in bpy.data.lights:
                lamp.use_shadow=lamp.name.startswith(("Key","Strip | blue"))
                if hasattr(lamp,"shadow_maximum_resolution"):lamp.shadow_maximum_resolution=.60
            name="r_HEAD controlled smoke lens.001"
            if name in bpy.data.materials:
                glass=material("Smoke visor · reflection",(.008,.009,.012),.12,.16)
                glass.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value=.22
                bpy.data.materials[name].user_remap(glass)
    if "lowmem" in ARGS:
        scene.render.use_persistent_data=False
        scene.cycles.samples=6
        scene.cycles.max_bounces=4
        scene.cycles.denoising_use_gpu=False
    scope=next((s[7:] for s in ARGS if s.startswith("frames=")),None)
    shots=[int(s) for s in scope.split(",")] if scope else (list(range(0,frames)) if not preview else [0,82,150,193,215,247,283,315,344,386,416,452])
    scene.render.resolution_percentage=65 if preview else 100
    dest=MEDIA/next((s[7:] for s in ARGS if s.startswith("folder=")),("proof" if preview else "frames"));dest.mkdir(exist_ok=True,parents=True)
    interval=next((s[6:] for s in ARGS if s.startswith("range=")),None)
    if interval:
        scene.frame_start,scene.frame_end=map(int,interval.split(","))
        scene.render.filepath=str(dest)+os.sep
        scene.render.use_overwrite="resume" not in ARGS
        bpy.ops.render.render(animation=True)
        return
    for i in shots:
        path=dest/f"{i:04}.jpg"
        if "resume" in ARGS and path.is_file():continue
        scene.frame_set(i);scene.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        if i%24==0:print("FILM FRAME",i,flush=True)
if "make" in ARGS:author()
if "render" in ARGS:render()
