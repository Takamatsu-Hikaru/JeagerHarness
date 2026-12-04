"""Four hand-set directions. Identical geometry and lighting for both materials."""
import math
import os
from pathlib import Path
import bpy
from mathutils import Quaternion, Vector

VIEWS={"front":(-1,.035,.77),"side":(.03,1,.055),"top":(.17,0,1),"oblique":(-.93,.105,.91)}
def render(scene,datum,mats,out):
    from tempfile import gettempdir
    scratch=Path(os.environ.get("N1C_RENDER_DIR",str(Path(gettempdir())/"n1c_render")))
    scratch.mkdir(parents=True,exist_ok=True)
    out.mkdir(parents=True,exist_ok=True)
    scene.render.engine="CYCLES";scene.cycles.samples=12;scene.cycles.use_denoising=True
    scene.render.threads_mode="FIXED";scene.render.threads=4
    scene.world=bpy.data.worlds.new("Black stage");scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value=0
    scene.view_settings.view_transform="AgX"
    scene.render.resolution_x=600;scene.render.resolution_y=600;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    centre=datum.matrix_world@Vector((.84,0,.38))
    def area(name,offset,power,size):
        lamp=bpy.data.lights.new(name,"AREA");lamp.energy=power;lamp.shape="DISK";lamp.size=size
        ob=bpy.data.objects.new(name,lamp);scene.collection.objects.link(ob)
        ob.location=centre+Vector(offset);ob.rotation_euler=(centre-ob.location).to_track_quat("-Z","Y").to_euler()
    area("Softbox • forward left",(-68,-52,98),128000,54)
    area("Softbox • across shoulder",(-26,76,51),41000,42)
    area("Strip • rear rim",(80,12,84),98000,42)
    area("Strip • visor catchlight",(24,-7,124),45000,37)
    cam=bpy.data.cameras.new("Four views");cam.type="ORTHO";cam.clip_end=1200
    ob=bpy.data.objects.new("Camera",cam);scene.collection.objects.link(ob);scene.camera=ob
    meshes=[o for o in scene.objects if o.type=="MESH"]
    coords=[o.matrix_world@v.co for o in meshes for v in o.data.vertices]
    def shot(name,direction):
        direction=Vector(direction).normalized()
        rot=(-direction).to_track_quat("-Z","Y")
        if name=="oblique":rot=rot@Quaternion((0,0,1),math.radians(9))
        right=rot@Vector((1,0,0));up=rot@Vector((0,1,0))
        us=[p.dot(right) for p in coords];vs=[p.dot(up) for p in coords]
        centre2=right*((max(us)+min(us))/2)+up*((max(vs)+min(vs))/2)+direction*centre.dot(direction)
        ob.location=centre2+direction*240;ob.rotation_euler=rot.to_euler()
        cam.ortho_scale=max(max(us)-min(us),max(vs)-min(vs))*1.12
    only=[v for v in os.environ.get("N1C_VIEWS","").split(",") if v]
    for mode in ["colour","clay"]:
        scene.view_layers[0].material_override=mats["clay"] if mode=="clay" else None
        for name,direction in VIEWS.items():
            if only and name not in only:continue
            shot(name,direction)
            scene.render.filepath=str(scratch/f"{name}_{mode}.png")
            bpy.ops.render.render(write_still=True)
    scene.view_layers[0].material_override=None
    shot("oblique",VIEWS["oblique"])
    # Keep a directly usable editable scene with coloured parts and the inspection camera.
    if os.environ.get("N1C_NOSAVE"):return
    bpy.context.preferences.filepaths.save_version=0
    for a in bpy.context.screen.areas:
        if a.type=="VIEW_3D":
            sp=a.spaces.active;sp.region_3d.view_perspective="CAMERA";sp.clip_end=1200
            sp.shading.color_type="MATERIAL"
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"F_pathC.blend"),compress=True)
