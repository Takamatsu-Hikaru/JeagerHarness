"""Read-back check of every sleeve/rope and jet/bell contact in the saved shot."""
import bpy
import numpy as np
from mathutils import Vector

sc = bpy.context.scene
state = {}
for name in ("Express","East","Outer"):
    car = bpy.data.objects[name+" SEV-02"]
    parts = {obj.name.split(".")[0]:obj for obj in car.children_recursive}
    state[name] = (car,parts)

# The upper lip is planar. Cache its mesh-space centre so every frame tests
# the rendered barrel independently of the asset's supplied guide marker.
lip_centres = {}
for label in state:
    for corner in "ABCD":
        barrel = bpy.data.objects[label+" swivel "+corner].children[0]
        strand = bpy.data.objects[label+" guide "+corner].matrix_world
        direction = (strand.to_3x3() @ Vector((0,0,1))).normalized()
        local = np.array([v.co[:] for v in barrel.data.vertices])
        heights = local @ np.array(barrel.matrix_world.to_3x3().transposed() @ direction)
        lip_centres[label,corner] = (barrel,Vector(local[heights > heights.max()-.05].mean(axis=0)))

worst_rail = worst_lip = worst_nozzle = 0.0
previous_z = {}
smallest_climb = float("inf")
for frame in range(sc.frame_start,sc.frame_end+1):
    sc.frame_set(frame)
    for name,(car,parts) in state.items():
        height = car.matrix_world.translation.z
        if name in previous_z:
            smallest_climb = min(smallest_climb,height-previous_z[name])
        previous_z[name] = height
        for pod in "ABCD":
            guide = parts["guide_"+pod].matrix_world.translation
            rail = bpy.data.objects[name+" guide "+pod].matrix_world
            axis = (rail.to_3x3() @ Vector((0,0,1))).normalized()
            worst_rail = max(worst_rail,(guide-rail.translation).cross(axis).length)
            barrel,lip = lip_centres[name,pod]
            worst_lip = max(worst_lip,(barrel.matrix_world@lip-rail.translation).cross(axis).length)
            jet = bpy.data.objects[name+" plume "+pod]
            bell = parts["nozzle_"+pod+"1"]
            assert jet.parent == bell
            worst_nozzle = max(worst_nozzle,(jet.matrix_world.translation-bell.matrix_world.translation).length)
print(f"[x08] 78 frames, 12 sleeve/rail pairs, 12 jet/bell pairs. "
      f"Max guide marker offset {worst_rail:.5f} m; max mesh lip offset {worst_lip:.5f} m; max jet offset {worst_nozzle:.5f} m; "
      f"minimum rise {smallest_climb:.5f} m/frame.")
assert max(worst_rail,worst_lip) < .025 and worst_nozzle < .001 and smallest_climb > 0
