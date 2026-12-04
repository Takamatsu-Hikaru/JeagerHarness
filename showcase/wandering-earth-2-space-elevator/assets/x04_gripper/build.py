"""Build the seated x04 hydraulic head. Origin is the wrist pin at its working stop."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import json
import math
from pathlib import Path
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
SHOT = HERE.parents[1] / "shots" / "x04_clamp"
sys.path.insert(0,str(HERE))
from castings import build_castings
from receiver import add_journal, socket_castings

MECH = json.loads((SHOT/"MECH.json").read_text())
TRACE = json.loads((SHOT/"LINES.json").read_text())["frames"]["330"]
PITCH = MECH["pitch_m"]
DEPTH = MECH["depth_m"]
F = DEPTH/PITCH
W = Vector((740,340))
PICKUP = (955,290)
TRUNNION = (1435,-55)

def pixel(u,v,d=0):
    return Vector((((u-640)*(1+d/F)-100)*PITCH,d*PITCH,
                   (58-(v-282)*(1+d/F))*PITCH))

def angle(a,b):
    return math.atan2(b[1]-a[1],b[0]-a[0])

def finish(obj, mat):
    obj.data.materials.append(mat)
    return obj

def metal(name,rgb,rough,metallic):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*rgb,1)
    m.use_nodes=True
    node=m.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value=(*rgb,1)
    node.inputs["Roughness"].default_value=rough
    node.inputs["Metallic"].default_value=metallic
    return m

class Head:
    def __init__(self):
        self.lines = TRACE["lines"]
        self.mat = {
            "paint":sr.mat.paint("Forged sage enamel",(.33,.345,.29),rough=.41,wear=.56),
            "shadow":sr.mat.paint("Guide graphite olive",(.105,.121,.102),rough=.46,wear=.52),
            "iron":sr.mat.paint("Oil black casting",(.05,.060,.049),rough=.43,wear=.49),
            "steel":metal("Fretted steel",(.32,.328,.28),.32,.8),
            "pin":metal("Gunmetal pin face",(.104,.116,.097),.39,.73),
            "brass":metal("Used brass ferrules",(.49,.32,.128),.29,.79),
            "rubber":metal("Pressure line rubber",(.015,.020,.017),.42,.07),
            "collar":metal("Rotary sleeve blued bronze",(.19,.155,.096),.28,.84),
            "chrome":metal("Hydraulic hard chrome",(.60,.64,.63),.185,.98),
        }
        self.groups={}
        self.bases={}
        self.axis_map={}
        self.joints={}
        for group,key in [("rocker","upper"),("drawbar","eye"),("heel","heel")]:
            tip=TRACE["anchors"][key]
            theta=math.radians(MECH["poses"]["330"]["angles_deg"][key])
            span=MECH["links"][key]["length_m"]
            self.joints[key]=Vector((span*math.cos(theta),0,-span*math.sin(theta)))
            factor=span/((Vector(tip)-W).length*PITCH)
            self.axis_map[group]=(Matrix.Rotation(theta-angle(W,tip),3,'Y'),factor)
        self.group("fixed",None)
        self.group("travel",None)
        for g in self.axis_map:
            self.group(g,"travel")
        self.group("guide","rocker",self.joints["upper"])
        self.group("key","travel")
        self.group("fork","key")
        self.group("shuttle","key")
        self.group("socket","fixed")
        for i in range(4):
            self.group("lock"+str(i),"socket",pixel(620,344,62),math.atan(-.13))
        self.group("chord","heel",self.joints["heel"], angle(TRACE["anchors"]["heel"],TRACE["anchors"]["eye"]))
        self.group("tie","chord",self.joints["heel"],angle(TRACE["anchors"]["heel"],PICKUP))
        self.group("pickup","tie",pixel(*PICKUP))
        self.group("yoke","drawbar",self.joints["eye"],angle(TRACE["anchors"]["eye"],PICKUP))
        self.group("barrel","rocker",pixel(*TRUNNION),angle(TRUNNION,TRACE["anchors"]["eye"]))
        self.group("rod","drawbar",self.joints["eye"],angle(TRACE["anchors"]["eye"],TRUNNION))
        self.group("return","heel",self.joints["heel"])
        self.group("feeds","guide",self.joints["upper"])

    def group(self,name,parent,origin=None,yaw=0):
        origin=Vector((0,0,0)) if origin is None else origin
        obj=bpy.data.objects.new("x04 "+name,None)
        obj["joint"]=name
        obj.empty_display_size=.04
        bpy.context.collection.objects.link(obj)
        mat=Matrix.Translation(origin) @ Matrix.Rotation(yaw,4,'Y')
        if parent:
            obj.parent=self.groups[parent]
            obj.matrix_basis=self.bases[parent].inverted() @ mat
        else:
            obj.matrix_basis=mat
        self.groups[name]=obj
        self.bases[name]=mat

    def point(self,g,u,v,d):
        p=pixel(u,v,d)
        if g in self.axis_map:
            rot,scale=self.axis_map[g]
            p=rot @ Vector((p.x*scale,p.y,p.z*scale))
        return self.bases[g].inverted() @ p

    def plate(self,g,name,points,front,back,material,bevel=2):
        points=list(points)
        if points[0]==points[-1]:
            points.pop()
        face=[self.point(g,*p,front) for p in points]
        vertices=face+[p+Vector((0,(back-front)*PITCH,0)) for p in face]
        n=len(face)
        faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        import bmesh
        me=bpy.data.meshes.new(name)
        me.from_pydata(vertices,[],faces)
        bm=bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(me)
        bm.free()
        o=bpy.data.objects.new(name,me)
        bpy.context.collection.objects.link(o)
        o.parent=self.groups[g]
        if bevel:
            m=o.modifiers.new("Foundry radius","BEVEL")
            m.width=bevel*PITCH
            m.segments=3
            m.harden_normals=True
            o.modifiers.new("Face normals","WEIGHTED_NORMAL")
        return finish(o,material)

    def cyl(self,g,name,p0,p1,r,mat,bevel=1):
        a=self.point(g,*p0); b=self.point(g,*p1)
        v=b-a
        o=sr.geo.cyl(name,r*PITCH,v.length,(a+b)*.5,(0,0,0),verts=56,bevel=bevel*PITCH,mat=mat)
        o.rotation_euler=v.to_track_quat('Z','Y').to_euler()
        o.parent=self.groups[g]
        return o

    def hose(self,g,name,path,d,r):
        cu=bpy.data.curves.new(name,'CURVE')
        cu.dimensions='3D'; cu.resolution_u=12; cu.bevel_depth=r*PITCH; cu.bevel_resolution=4
        sp=cu.splines.new('BEZIER'); sp.bezier_points.add(len(path)-1)
        for b,p in zip(sp.bezier_points,path):
            b.co=self.point(g,*p,d)
            b.handle_left_type='AUTO'; b.handle_right_type='AUTO'
        o=bpy.data.objects.new(name,cu)
        bpy.context.collection.objects.link(o)
        o.parent=self.groups[g]
        return finish(o,self.mat["rubber"])

def build_key(ctx):
    m=ctx.mat
    p=ctx.lines["key.spine"]["pts"]
    # Stationary guide on the moving palm. Its relieved lower edge straddles the receiver crosspin.
    ctx.plate("key","Keyway guide",[(694,279),(731,267),(756,277),(743,309),(713,331),(694,336)],34,92,m["iron"],3)
    ctx.plate("fork","Drop fork saddle",[(650,296),(699,284),(719,294),(707,330),(701,343),
              (699,382),(689,386),(687,353),(681,342),(667,341),(660,349),(658,370),(649,366)],
              48,74,m["steel"],3)
    ctx.plate("shuttle","Locking tongue upper land",p,39,70,m["steel"],2.8)
    add_journal(ctx)
    ctx.plate("shuttle","Bronze sliding wear land",[(640,298),(692,285),(696,287),(693,300),(644,314),(637,312)],
              37,62,m["brass"],1.4)
    ctx.plate("key","Fork guide tail",[(701,280),(730,272),(747,278),(742,290),(702,301)],33,73,m["pin"],2)

def build_socket(ctx):
    socket_castings(ctx)

def build_ram(ctx):
    m=ctx.mat
    for part,g,material in [("clevis","rod","paint"),("gland","rod","paint"),("chrome","rod","chrome"),("barrel","barrel","shadow")]:
        a,b,c,d=map(Vector,ctx.lines["ram."+part]["pts"][:4])
        start=(a+d)*.5; end=(b+c)*.5
        radius=((a-d).length+(b-c).length)/4
        axis=(end-start).normalized()
        if part=="chrome": end+=axis*40
        ctx.cyl(g,"Ram "+part,(*start,43),(*end,43),radius,m[material],2.5 if part!="chrome" else .9)
        if part in ("gland","barrel"):
            ctx.cyl(g,"Ram "+part+" seal",(*(start-axis*2),43),(*(start+axis*4),43),radius+1,m["pin"],1)
            ctx.cyl(g,"Ram "+part+" rolled lip",(*(start+axis*4),43),(*(start+axis*10),43),radius+2,m["paint"],1.2)
    # The short rear coupler completes the wrist-eye-pickup-heel loop.
    ctx.plate("yoke","Eye return clevis",[(927,294),(942,268),(968,214),(981,197),(1001,196),(1010,209),
              (1005,230),(973,284),(955,303),(939,308)],52,87,m["iron"],5)
    ctx.cyl("yoke","Buried pickup pin",(*PICKUP,38),(*PICKUP,87),12,m["pin"],1)

def build_hoses(ctx):
    m=ctx.mat
    for n,g,r,d in [("feed","feeds",4.8,63),("pilot","feeds",4.4,69),("return","return",16.5,61)]:
        p=ctx.lines["lines."+n]["pts"]
        if n=="return":
            p=[(809,495),(829,505),(845,487)]+p+[(1380,209),(1470,228)]
        else:
            p=[(p[0][0]-12,p[0][1]+19)]+p+[(p[-1][0]+45,p[-1][1]-95)]
        obj=ctx.hose(g,n+" flexible hydraulic hose",p,d,r)
        if n=="return":
            # Visible span straightens when the raised heel pays out the return line.
            # A shape key changes curvature downstream of the crimp. Its first four points stay fixed.
            obj.shape_key_add(name="Rest")
            flex=obj.shape_key_add(name="Raised head")
            for i,b in enumerate(flex.data):
                t=max(0,min(1,(p[i][0]-930)/360))
                dv=Vector((0,0,-43*PITCH*t*t*(3-2*t)))
                b.co+=dv; b.handle_left+=dv; b.handle_right+=dv
        a,b=map(Vector,ctx.lines["lines."+n+"_cuff"]["pts"])
        axis=(b-a).normalized()
        ctx.cyl(g,n+" brass crimp",(*a,d),(*b,d),r+2.6,m["brass"],1.2)
        for pos in (a,b):
            ctx.cyl(g,n+" crimp lip",(*(pos-axis*1.8),d),(*(pos+axis*1.8),d),r+3.6,m["steel"],.75)
    ctx.cyl("return","Heel swivel brass tail",(818,497,59),(858,432,60),17,m["pin"],3)
    for t in (.22,.55,.82):
        x,y=818+40*t,497-65*t
        ctx.cyl("return","Swivel flats",(x,y,59),(x+3.8,y-6.2,59),18,m["steel"],1.1)

def main():
    sr.scene.reset()
    ctx=Head()
    build_castings(ctx)
    build_key(ctx)
    build_socket(ctx)
    build_ram(ctx)
    build_hoses(ctx)
    all_objects=list(bpy.context.scene.objects)
    sr.asset.save(sr.geo.collection("x04_gripper",all_objects),"x04_gripper")

if __name__=="__main__":
    main()

