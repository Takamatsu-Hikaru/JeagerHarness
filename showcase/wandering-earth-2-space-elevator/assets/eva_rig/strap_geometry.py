import sys;sys.path.insert(0,r"D:\Craft\projects\shot-replica");import sr
import bpy,numpy as np
from mathutils import Vector,Quaternion
from subject_marks import BENDS

def tether(name,case,mover,poses,cam):
    """Ruled flat webbing, bent back on itself. Cross-sections follow the filmed outer loop."""
    frames=range(2310,2475); count=33
    sign=-1 if case=='near' else 1
    widths=.61 if case=='near' else .50
    bends=BENDS[case];times=sorted(bends)
    def shape(f):
        cp,ap=[poses[n][f-2310] for n in ('case_'+case,'suit_near')]
        r,u=[Quaternion((p[6],*p[3:6])) for p in (cp,ap)]
        A=Vector(cp[:3])+r@Vector((sign*12*.89,4.68,-3))
        D=Vector(ap[:3])+u@Vector((sign*48*.31,2.4,5.28))
        start=cam.project(f,A);end=cam.project(f,D)
        turn=np.array([np.interp(f,times,[bends[t][j] for t in times]) for j in range(2)])
        c1=turn+(start[:2]-turn)*[.52,.65]
        c2=turn+[-sign*1.,-6.]
        c3=turn+[0,18.]
        c4=turn+(end[:2]-turn)*[.84,.2]
        def pt(t):
            if t<=.5:a,b,c,d=start[:2],c1,c2,turn;t*=2
            else:a,b,c,d=turn,c3,c4,end[:2];t=2*t-1
            return (1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d
        verts=[];c,Q=cam.pose(f)
        for t in np.linspace(0,1,count):
            uv=pt(t);duv=pt(min(1,t+.002))-pt(max(0,t-.002))
            normal=np.array([-duv[1],duv[0]])/max(.001,np.linalg.norm(duv))
            dep=start[2]*(1-t)+end[2]*t
            half=widths*cam.focal/(2*dep)
            for s in [-1,1]:
                verts.append(cam.unproject(f,uv+s*normal*half,dep))
        return verts
    me=bpy.data.meshes.new(name);me.from_pydata(shape(2310),[],[(i,i+1,i+3,i+2) for i in range(0,count*2-2,2)]);me.update()
    ob=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(ob)
    me.materials.append(sr.mat.paint('EVA webbing',(.60,.62,.55),rough=.60,wear=.1))
    ob.shape_key_add(name='Surveyed return strap');keys=me.shape_keys;keys.use_relative=False
    for f in frames:
        key=ob.shape_key_add(name=str(f),from_mix=False);key.interpolation='KEY_LINEAR'
        for vert,pos in zip(key.data,shape(f)):vert.co=pos
        keys.eval_time=key.frame;keys.keyframe_insert('eval_time',frame=f)
    for fc in keys.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='CONSTANT' if int(k.co.x)==2355 else 'LINEAR'
    return ob