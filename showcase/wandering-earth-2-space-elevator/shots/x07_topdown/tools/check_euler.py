import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Euler, Vector
e=Euler([math.radians(a) for a in (11.262,39.297,127.041)],'XYZ')
m=e.to_matrix()
print('blender fwd(-Z)', tuple(round(v,4) for v in (m @ Vector((0,0,-1)))))
print('blender up(+Y)', tuple(round(v,4) for v in (m @ Vector((0,1,0)))))
print('blender right(+X)', tuple(round(v,4) for v in (m @ Vector((1,0,0)))))
import numpy as np
from scipy.spatial.transform import Rotation as R
Rm=R.from_euler('xyz',[11.262,39.297,127.041],degrees=True).as_matrix()
print('scipy fwd(-Z)', tuple(np.round(Rm.T@np.array([0,0,-1]),4)))
print('scipy up', tuple(np.round(Rm.T@np.array([0,1,0]),4)))
