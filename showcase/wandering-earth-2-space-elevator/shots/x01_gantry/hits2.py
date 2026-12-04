import bpy, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
from mathutils import Vector
sc=bpy.context.scene; sc.frame_set(0); cam=sc.camera
dg=bpy.context.evaluated_depsgraph_get(); o0=cam.matrix_world.translation
for (px,py) in ((440,300),(470,280),(450,200),(500,250),(600,300),(430,100),(560,150)):
    p=sr.proj.unproject(cam,0,(px,py),50.0); d=(p-o0).normalized(); o=o0.copy(); names=[]
    for _ in range(8):
        hit,loc,nor,idx,obj,mat=sc.ray_cast(dg,o,d)
        if not hit: break
        names.append(f'{obj.name}@{round((loc-o0).length,1)}')
        o=loc+d*0.05
    print((px,py), names[:4])
# print brace materials + principal specular
for nm in ('pylon_xa2','pylon_fa1','pylon_fb1','boom_pylon'):
    o=bpy.data.objects.get(nm)
    if o:
        print(nm, [m.name for m in o.data.materials])
        m=o.data.materials[0]
        for n in m.node_tree.nodes:
            if n.bl_idname=='ShaderNodeBsdfPrincipled':
                print('   baseColor linked', n.inputs['Base Color'].is_linked, 'spec', n.inputs['Specular IOR Level'].default_value, 'coat', n.inputs['Coat Weight'].default_value)
                break
