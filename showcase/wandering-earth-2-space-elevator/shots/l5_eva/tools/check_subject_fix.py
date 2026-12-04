"""Read back the two excluded rider controls and the physical connections at subframes."""
import sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
here=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(here),str(here/'tools'),str(here.parents[1]),str(here.parents[1]/'assets/eva_rig')]
from subjects_fix import find
from subject_marks import SUITS
scene=bpy.context.scene
results={}
for tag,frame in [('near',2390),('follow',2468)]:
    scene.frame_set(frame)
    for index,name in enumerate(('sole','crown')):
        o=scene.objects['anchor:suit_'+tag+'.'+name]
        xy=world_to_camera_view(scene,scene.camera,o.matrix_world.translation)
        px=np.array([1280*xy.x,564*(1-xy.y)])
        mark=SUITS[tag][frame][index]
        if 0<=mark[0]<1280 and 0<=mark[1]<564:
            results[f'{tag}.{name} at {frame}']=round(float(np.linalg.norm(px-mark)),2)
print('HELD OUT (px)',results)
gaps=[]
for f in range(2350,2439):
    scene.frame_set(f,subframe=.5)
    for link,next_pin in [('turntable links','elbow pin'),('hydraulic wrist','wrist pin'),('cupped gripper','finger tips')]:
        link=find(scene,'Release manipulator | '+link)
        pin=find(scene,'EVA arm | '+next_pin)
        gaps.append(((link.matrix_world@Vector((0,0,1)))-pin.matrix_world.translation).length)
print('MAX PIN GAP',max(gaps))
end_error=[]
for f in (2321,2348,2355,2356,2377,2398):
    scene.frame_set(f,subframe=.5)
    dg=bpy.context.evaluated_depsgraph_get()
    for tag,sign in [('near',-1),('far',1)]:
        ribbon=find(scene,'Return loop | '+tag).evaluated_get(dg)
        verts=ribbon.data.vertices
        start=ribbon.matrix_world@((verts[0].co+verts[1].co)*.5)
        tail=ribbon.matrix_world@((verts[-1].co+verts[-2].co)*.5)
        case=find(scene,'Cargo trajectory | '+tag)
        sled=find(scene,'Sled path | near')
        end_error.extend([(start-case.matrix_world@Vector((sign*12*.89,4.68,-3))).length,
                          (tail-sled.matrix_world@Vector((sign*48*.31,2.4,5.28))).length])
print('MAX WEBBING MOUNT GAP',max(end_error))
for tag in SUITS:
    b=find(scene,'Operator '+tag+' | operator')
    keys=b.data.shape_keys.key_blocks
    fixed=[(v.co-keys[1].data[i].co).length for i,v in enumerate(keys[0].data) if v.co.z<.4]
    print(tag,'parent',b.parent.name,'boot displacement',max(fixed),'material face counts',np.bincount([p.material_index for p in b.data.polygons]))
