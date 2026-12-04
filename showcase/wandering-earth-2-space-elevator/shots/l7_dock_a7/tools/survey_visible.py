"""Sample the modeled surfaces intersected by the camera rays used in the polish notes."""
import sys
sys.path.insert(0,r"D:\Craft\projects\shot-replica")
import sr,bpy
sc=bpy.context.scene
for f in (2610,2614,2630,2650,2660,2670,2690,2740,2790,2804):
    sc.frame_set(f)
    view,proj=sr.proj._cam_at(sc.camera,f)
    pos=view.inverted().translation
    print(f)
    for y in (80,230,390):
        hits=[]
        for x in (90,300,560,820,1100,1230):
            vec=sr.proj._unproject_with(view,proj,(x,y),1)-pos
            origin=pos.copy()
            for j in range(30):
                hit,p,n,i,o,m=sc.ray_cast(bpy.context.evaluated_depsgraph_get(),origin,vec.normalized())
                if not hit or not o.hide_render and o.visible_camera: break
                origin=p+vec*.008
            hits.append((o.name.split('.')[0],round((p-pos).length,1)) if hit else None)
        print(y,hits)
