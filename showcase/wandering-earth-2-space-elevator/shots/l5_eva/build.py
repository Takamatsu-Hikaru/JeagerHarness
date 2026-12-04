import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import bpy, math
from pathlib import Path
from mathutils import Vector
HERE=Path(__file__).resolve().parent
ASSET=HERE.parents[1]/'assets/eva_rig'
sys.path[:0]=[str(ASSET),str(HERE/'tools')]
from tools.sfm_scaffold import load
from solve_space import Camera
CHECK_FRAME=2380
KEY_STRENGTH=4.5
FILL=.08
EXPOSURE=-.18
BLOCK='--block' in sys.argv
scene=sr.scene.reset('l5_eva')
cam,cloud=load('l5_eva',model=0)
# The rig library and its local reflection lights were authored in the original
# two subject solves. Register their source poses only after loading the full set.
sr.cam.set_keys(cam,sr.cam.load_keys(str(HERE/'cam_dense.json')))
if BLOCK:
    from foreground import build_subjects
    build_subjects(block=True)
else:
    root=sr.asset.load('eva_rig')
    # The loader keeps the source collection for subsequent instances. Reserve the
    # public anchor names for the instance which actually lives in the shot scene.
    for o in list(scene.objects):
        if o.name.startswith('anchor:') and o.name[-4:-3]=='.' and o.name[-3:].isdigit():
            base=o.name[:-4];source=bpy.data.objects.get(base)
            if source and source not in scene.objects[:]:source.name='template | '+base
            o.name=base
view=Camera()
_,q=view.pose(CHECK_FRAME)
to_light=q@Vector((-.64,-.85,-.96))
rot=Vector(-to_light).to_track_quat('-Z','Y').to_euler()
sr.look.space(scene,sun_rot_deg=tuple(math.degrees(a) for a in rot),key=KEY_STRENGTH,fill=FILL,rim=.10,grade_strength=.85,exposure=EXPOSURE,glow=.14,vignette=.16,grain=.012)
if not BLOCK:
    sys.path.insert(0,str(HERE))
    from illumination import carrier_shadows
    carrier_shadows(scene,HERE)
    # During extension the finger gap and fork thickness are resolved separately.
    # Keep the terminal bearing and tip along the measured reach axis.
    for ob in scene.objects:
        if ob.name.startswith('Release manipulator |'):
            slender=(.47,.58,1) if 'gripper' in ob.name else (.61,.65,1)
            for frame,scale in [(2400,(1,1,1)),(2414,slender),(2433,slender),(2438,(1,1,1))]:
                ob.delta_scale=scale;ob.keyframe_insert('delta_scale',frame=frame)
if not BLOCK and '--structure-study' not in sys.argv:
    from atmosphere import build_atmosphere
    build_atmosphere()
# Stitch to the black tail of L4, returning to the film level as visible hardware descends.
ex=scene.node_tree.nodes.get('exposure')
if ex:
    for f,v in [(2310,-30),(2311,-3.3),(2314,EXPOSURE)]:
        ex.inputs[1].default_value=v;ex.inputs[1].keyframe_insert('default_value',frame=f)
# Low teal shadow pedestal measured on dark station-side sky; bypass it at the black cut.
nt=scene.node_tree
output=next(node for node in nt.nodes if node.type=='COMPOSITE')
previous=output.inputs[0].links[0].from_socket
pedestal=nt.nodes.new('CompositorNodeMixRGB');pedestal.name='Faint green in the space blacks'
pedestal.blend_type='ADD';pedestal.inputs[2].default_value=(.00048,.0017,.00088,1)
nt.links.new(previous,pedestal.inputs[1]);nt.links.new(pedestal.outputs[0],output.inputs[0])
for f,val in [(2310,0),(2314,1)]:
    pedestal.inputs[0].default_value=val;pedestal.inputs[0].keyframe_insert('default_value',frame=f)
black=nt.nodes.new('CompositorNodeMixRGB');black.blend_type='MULTIPLY'
black.name='Black first frame';black.inputs[2].default_value=(0,0,0,1)
nt.links.new(pedestal.outputs[0],black.inputs[1]);nt.links.new(black.outputs[0],output.inputs[0])
for f,val,dither in [(2310,1,0),(2311,0,1)]:
    black.inputs[0].default_value=val;black.inputs[0].keyframe_insert('default_value',frame=f)
    scene.render.dither_intensity=dither;scene.render.keyframe_insert('dither_intensity',frame=f)
if not BLOCK:
    from detail_r4 import apply as finish_gripper_and_entry
    finish_gripper_and_entry(scene)
    sys.path.insert(0,str(HERE.parent/'l6_cargo'))
    from stitch_set import l5_tail
    l5_tail(scene,cam)
    sr.cam.set_keys(cam,sr.cam.load_keys(str(HERE/'cam_fix.json')))
    import station_fix, subjects_fix, world_fix
    station_fix.apply(scene)
    subjects_fix.apply(scene)
    world_fix.apply(scene)
scene.frame_set(CHECK_FRAME)
sr.scene.save(HERE/'scene.blend')
