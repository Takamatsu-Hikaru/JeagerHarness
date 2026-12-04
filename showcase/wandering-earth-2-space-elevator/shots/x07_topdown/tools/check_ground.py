import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene
cam=sc.camera
for f in (829,870):
    sc.frame_set(f)
    print('frame',f)
    for n in ['deck','pier_a','pier_c','pier_f','mast','sea']:
        o=bpy.data.objects.get(n)
        if not o: print(n,'missing'); continue
        bb=[o.matrix_world @ __import__('mathutils').Vector(c) for c in o.bound_box]
        xs=[v.x for v in bb]; ys=[v.y for v in bb]; zs=[v.z for v in bb]
        print(' ',n,'world bbox x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f'%(min(xs),max(xs),min(ys),max(ys),min(zs),max(zs)))
        proj=sr.proj.project(cam,f,tuple(o.matrix_world.translation))
        print('    origin proj',tuple(round(v,0) for v in proj))
        # project bbox centre
        ctr=((min(xs)+max(xs))/2,(min(ys)+max(ys))/2,max(zs))
        print('    top-centre proj',tuple(round(v,0) for v in sr.proj.project(cam,f,ctr)))
