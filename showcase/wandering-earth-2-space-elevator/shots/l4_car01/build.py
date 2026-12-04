"""Rebuild the l4 collar approach, carrier crossing, roof coupling and underside exit."""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import bpy
from mathutils import Matrix, Vector
from tools import sfm_scaffold

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hero_r2
import keel_r2
import lighting_r2
import shaft_r2
import wisps_r2

SHOT = "l4_car01"
FIRST, LAST = 2130, 2309
NEAR_CAR_ENTRY = 2184
INSPECTION_FRAME = 2245
# Camera measurements, local part dimensions and light cues live in their respective modules.

def read(name):
    return json.loads((HERE/name).read_text(encoding='utf-8-sig'))

def solved_camera():
    # Retain both source point clouds for inspection in the same metres as the shot.
    fit = read('align/fit_plane.json')
    back = Matrix(fit['R']).transposed()
    scalc = 1 / fit['scale']
    cam, cloud = sfm_scaffold.load(SHOT,model=0,scale=scalc,
          loc=-(back@Vector(fit['t']))*scalc,rot_deg=tuple(map(math.degrees,back.to_euler())))
    cam.parent = None
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.name = "Solved orbit and collar approach"
    sr.cam.set_keys(cam,read('cameras_r2.json'))
    cam.data.clip_start = .1
    cam.data.clip_end = 12000
    pose = read('align/model1_to_car_r2.json')
    source, collar_cloud = sfm_scaffold.load(SHOT,model=1,scale=pose['s'],loc=pose['t'],
              rot_deg=tuple(map(math.degrees,Matrix(pose['R']).to_euler())))
    guide = collar_cloud.parent
    guide.rotation_mode = 'QUATERNION'
    for k in read('align/model1_motion_r2.json'):
        guide.rotation_quaternion = Matrix(k['R']).to_quaternion()
        guide.location = k['t']
        for field in ('location','rotation_quaternion'):
            guide.keyframe_insert(field,frame=k['f'])
    source.hide_set(True)
    cloud.hide_set(True)
    collar_cloud.hide_set(True)
    bpy.context.scene.camera = cam
    return cam


def hide_before_arrival(root):
    for ob in root.children_recursive:
        if ob.type != 'MESH' or ob.hide_render:
            continue
        ob.hide_render=True
        ob.keyframe_insert("hide_render",frame=NEAR_CAR_ENTRY-1)
        ob.hide_render=False
        ob.keyframe_insert("hide_render",frame=NEAR_CAR_ENTRY)


scene = sr.scene.reset(SHOT)
camera = solved_camera()
lighting_r2.lighting(scene)
car = hero_r2.build(scene,camera)
keel_r2.build(scene,camera,car)
lighting_r2.mask_belly(car)
wisps_r2.build(car)
hide_before_arrival(car)
shaft_r2.build(scene,camera)
lighting_r2.soft_point(scene,camera)
scene.frame_set(INSPECTION_FRAME)
sr.scene.save(HERE/'scene.blend')
