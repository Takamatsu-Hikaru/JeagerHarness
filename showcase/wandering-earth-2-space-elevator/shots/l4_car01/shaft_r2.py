"""Opening collar registered in SfM model 1; moving station and cable groups for the car pass."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import bpy
import json
import math
import random
from pathlib import Path
import numpy as np
from mathutils import Euler, Matrix, Vector

HERE = Path(__file__).resolve().parent
FOCAL = 52.45 * 1280 / 36
G = sr.geo

def read(path):
    return json.loads((HERE/path).read_text(encoding="utf-8-sig"))

def triangulate(name, traces, keys):
    """Intersect rays to one identified guide shoe at the four solved poses."""
    mat, rhs = [], []
    for frame,record in traces.items():
        x,y=record["anchors"][name]
        key=keys[int(frame)]
        rotation=Euler(tuple(map(math.radians,key["rot"]))).to_matrix()
        ray=rotation @ Vector(((x-640)/FOCAL,(282-y)/FOCAL,-1))
        ray=np.asarray(ray.normalized())
        a=np.eye(3)-np.outer(ray,ray)
        mat.append(a);rhs.append(a@np.asarray(key["loc"]))
    return Vector(np.linalg.lstsq(np.vstack(mat),np.hstack(rhs),rcond=None)[0])

def disappear(objects, frame):
    for ob in objects:
        ob.hide_render=False; ob.keyframe_insert("hide_render",frame=frame-1)
        ob.hide_render=True; ob.keyframe_insert("hide_render",frame=frame)

def linear(ob):
    if ob.animation_data:
        for fc in ob.animation_data.action.fcurves:
            if fc.data_path!="hide_render":
                for k in fc.keyframe_points: k.interpolation="LINEAR"

def grazing_lights(root,name,key_power,fill_power):
    """Two linked lights represent the opening and the opposite side of the shaft."""
    surfaces=bpy.data.collections.new(name+" receivers")
    for ob in root.children_recursive:
        if ob.type=="MESH": surfaces.objects.link(ob)
    for label,direction,power,color,angle in [
        ("key",(-1,-.38,.25),key_power,(.83,.94,.91),3.0),
        ("bounce",(.35,-1,-.15),fill_power,(.55,.75,.74),18.0)]:
        light=bpy.data.lights.new(name+" "+label,'SUN')
        light.energy=power; light.angle=math.radians(angle); light.color=color
        light.use_shadow=label=="key"
        obj=bpy.data.objects.new(name+" "+label,light)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent=root
        obj.rotation_euler=Vector(direction).to_track_quat("Z","Y").to_euler()
        obj.light_linking.receiver_collection=surfaces


def collar():
    traces=read("shaft_lines.json")["frames"]
    keys={k["f"]:k for k in read("sfm/keys_1.json")}
    left=triangulate("collar.left_shoe",traces,keys)
    right=triangulate("collar.right_shoe",traces,keys)
    x=(right-left).normalized()
    z=Vector((0,0,1)); y=z.cross(x).normalized(); z=x.cross(y)
    axes=Matrix((x,y,z)).transposed(); raw_mid=(left+right)*.5
    conversion=(right-left).length/36
    root=sr.asset.load("l4_shaft")
    root.rotation_mode='QUATERNION'
    extension=[]
    for px,py,r in [(-18,0,.55),(18,0,.55),(-18,29,.55),(18,29,.55),(-3.3,13.5,.115),(3.3,13.5,.115)]:
        extension.append(G.tube("continuous shaft guides",(px,py,44.8),(px,py,1200),r,verts=12,mat=bpy.data.materials["shaft_guide_steel"]))
    guides=G.join(extension,"continuous shaft guides"); guides.parent=root
    for label, local in (("collar.left_shoe",(-18,0,0)),("collar.right_shoe",(18,0,0))):
        ob=sr.proj.anchor(label,(0,0,0)); ob.parent=root; ob.location=local
    motion=HERE/"align/model1_motion_r2.json"
    poses=read("align/model1_motion_r2.json") if motion.is_file() else [read("align/model1_to_car_r2.json")]
    prev=None
    for pose in poses:
        s=pose["s"]; r=Matrix(pose["R"])
        root.location=r@raw_mid*s + Vector(pose["t"])
        q=(r@axes).to_quaternion()
        if prev is not None: q.make_compatible(prev)
        root.rotation_quaternion=q; prev=q
        root.scale=[s*conversion]*3
        if "f" in pose:
            for field in ["location","rotation_quaternion","scale"]: root.keyframe_insert(field,frame=pose["f"])
    # Fine secondary runners below the collar pick up long broken highlights. The central
    # jacket stays dark between the runners even while the two outer edges catch light.
    strip=sr.mat.paint("shaft polished runners",(.16,.22,.21),rough=.24,wear=.26)
    steel=next(n for n in strip.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    steel.inputs["Emission Color"].default_value=(.036,.053,.046,1)
    steel.inputs["Emission Strength"].default_value=1.05
    parts=[]
    for i,(x,y,w) in enumerate([(-24,6,.45),(-23.6,7.3,.22),(-21.4,-.7,.57),(-18.2,-2.6,.26),(20.7,-1.4,.42),(23.6,5.8,.59)]):
        parts.append(G.tube("runner reflection",(x,y,-175),(x,y,-8.7),w,verts=10,mat=strip))
    rail=G.join(parts,"reflective jacket runners");rail.parent=root
    grazing_lights(root,"opening guides",3.4,.64)
    linear(root)
    disappear([o for o in root.children_recursive if o.type=="MESH"],2199)
    return root

# camera-space tracks are used for the passing station. This body has independent motion
# relative to both the near car and the distant collar which underlies the partial SfM solution.
# Each station key measures centre x, lower lip y and diameter at the drum's mid plane.
CARRIER = [
 (2183,375,-700,405),(2186,392,-70,445),(2188,405,145,455),(2190,426,265,464),
 (2192,447,398,478),(2194,460,505,488),(2196,472,609,510),(2198,492,705,540),
 (2202,564,1050,625),(2205,641,1430,695),(2210,711,1500,650),(2216,851,1620,665),
 (2222,1015,1720,670),(2230,1290,1810,700),(2239,2570,2260,700),(2245,3400,2550,720),
]

def carrier(sc,cam):
    root=bpy.data.objects.new("carrier assembly",None);sc.collection.objects.link(root)
    root.parent=cam; root.rotation_euler=(-math.pi/2,0,0)
    hull=sr.mat.hull_grey("carrier_weathered_shell",value=.081,wear=.83)
    pale=sr.mat.hull_grey("carrier_pale_plate",value=.16,wear=.78)
    graphite=sr.mat.paint("carrier_iron",(.027,.035,.036),rough=.56,wear=.45)
    glass=sr.mat.paint("carrier_dark_slots",(.009,.015,.014),rough=.4,wear=.25)
    m=sr.kit.mats()
    def dock(ob):
        # Keep the kit's seams/markings on a station that receives very little direct sun.
        for slot in ob.material_slots:
            if slot.material in [m["hull"],m["hull_dirty"]]: slot.material=hull
            elif slot.material==m["lit"]: slot.material=glass
            elif slot.material==m["truss"]: slot.material=pale
        ob.parent=root
        return ob
    dock(sr.kit.drum(13.6,52,seed=208,name="carrier upper spine",loc=(0,0,22)))
    dock(G.cyl("lower carrier shell",14.0,25,(0,0,12.5),verts=72,mat=hull))
    for i in range(20):
        a=math.tau*i/20
        for z in (7.3,18.3):
            dock(G.box("radial access cover",(.15,.88,2.2),(14*math.cos(a),14*math.sin(a),z),rot=(0,0,math.degrees(a)),mat=graphite))
    for z in (.5,22.7,24.4,28.6,52,63):
        dock(G.cyl("carrier sill",14.4,.55,(0,0,z),verts=80,mat=graphite))
    for z in (21.8,43,67):
        dock(sr.kit.deck_stack(13.2,2,175,seed=int(z),loc=(0,0,z),rot=(0,0,-85),level_h=1.7,depth=1.6,name="service gallery"))
    # Horizontal gantry traverses the view between the two cars.
    ochre=sr.mat.paint("carrier worn ochre sill",(.28,.185,.064),rough=.61,wear=.83)
    for z in (27.2,):
        dock(sr.kit.truss_beam((-55,-10,z),(55,-10,z),3.6,bays=30,seed=432,name="bridge superstructure"))
        dock(G.box("bridge track",(110,3.4,.58),(0,-12.7,z-1.9),mat=ochre))
    for i in range(7):
        x=(i-3)*4.5
        dock(sr.kit.hull_block((4.4,3.1,10+(i%3)),seed=86+i,markings=False,dirty=True,
                name="layered carrier equipment",loc=(x,-7,38+i%2*2)))
    # Recessed maintenance gallery behind the crossing bridge. Unequal bay widths,
    # stepped edge brackets and dark gaps break up the gantry silhouette in the
    # several frames when its face passes directly behind the two car roofs.
    centreline=[-38,-31,-23,-17,-11,0,12,19,25,32,38]
    for i,(x0,x1) in enumerate(zip(centreline,centreline[1:])):
        x=(x0+x1)/2; w=x1-x0
        z=30+(i%3)*.6
        dock(sr.kit.hull_block((w-.25,3,7+(i%2)*2),seed=560+i,
            plating=True,markings=False,dirty=True,name="rear service bay",loc=(x,-2,z+1.8)))
        dock(G.box("dark recessed opening",(w*.78,.32,2.8),(x,-4.0,z+1),mat=glass))
        dock(G.box("panel recess sill",(w*.86,.78,.32),(x,-4.23,z-.45),mat=pale))
        dock(G.tube("stepped side strut",(x0,-5,26.5),(x0+.9,-4,z+5),.38,verts=5,mat=pale))
    for x, side in [(-13.1,-1),(12.2,1)]:
        for z in (45,50,55,60,65):
            dock(sr.kit.hull_block((5.7,5.5,4.6),seed=660+int(z+x),
                dirty=True,markings=False,name="stacked side machinery",loc=(x+side*(int(z)%3)*.65,-8.7,z)))
        dock(G.tube("side equipment pipe",(x,-11.4,42),(x,-11.4,68),.62,verts=10,mat=pale))
    for x in [-10,-8,10]:
        dock(sr.kit.truss_beam((x,-10,49),(x,-10,92),1.25,seed=int(x+18),bays=15,name="upper gantry girder"))
    grazing_lights(root,"carrier opening",1.65,.82)
    depth=1450
    for f,x,y,width in CARRIER:
        root.location=((x-640)*depth/FOCAL,(282-y)*depth/FOCAL,-depth)
        root.scale=[width*depth/FOCAL/28]*3
        root.keyframe_insert("location",frame=f);root.keyframe_insert("scale",frame=f)
    linear(root)
    return root

# Screen positions describe the centre of a cable bundle at mid-height. The banks at
# different depths sweep past with different rates. Blank intervals are outside the gate.
GROUP_PATHS = [
 # Two broad, charcoal foreground pipes vanish over the left edge during the approach.
 ([(2130,619),(2140,196),(2150,-236),(2160,-645),(2309,-800)],[(0,84,"sleeve"),(95,2,"dim"),(-109,3,"dim")]),
 ([(2130,865),(2140,990),(2148,849),(2154,570),(2158,415),(2164,250),(2170,-49),(2175,-260),(2309,-700)],[(0,133,"sleeve"),(-192,160,"sleeve"),(71,3,"rim"),(-285,4,"dim")]),
 # Narrow, close guide groups bracket the collar; the left glint crosses mid-height at x=207 at 2170.
 ([(2130,126),(2140,55),(2150,81),(2158,64),(2164,-20),(2171,-200),(2309,-800)],[(0,4,"rim"),(23,2,"dim"),(-75,9,"shade")]),
 ([(2130,1190),(2140,1400),(2150,1150),(2158,578),(2164,351),(2170,207),(2176,51),(2182,-130),(2309,-800)],[(0,6,"rim"),(4,2,"dim")]),
 ([(2130,1330),(2150,1400),(2160,1300),(2170,1125),(2176,960),(2182,772),(2188,590),(2194,425),(2200,150),(2205,-120),(2309,-900)],[(0,25,"braid"),(-32,3,"dim"),(12,4,"rim")]),
 ([(2130,717),(2140,764),(2150,919),(2160,953),(2170,942),(2176,785),(2182,641),(2188,505),(2194,418),(2198,300),(2205,3),(2215,-190),(2309,-800)],[(0,8,"rim"),(-15,4,"warm"),(25,2,"dim")]),
 ([(2130,938),(2140,1042),(2150,1080),(2160,1098),(2170,1024),(2178,1260),(2186,1150),(2192,1080),(2199,1090),(2208,1272),(2218,1365),(2309,1800)],[(0,3,"rim"),(-37,2,"dim"),(49,4,"dim"),(117,2,"warm"),(200,5,"dim")]),
]
def cables(cam):
    palette={}
    # Tiny broad reflected rims maintain visibility in the black vault with one directional key.
    for name,base,glow in [('sleeve',(.006,.012,.012),.08),('dim',(.04,.059,.057),.16),
                    ('rim',(.24,.29,.27),1.12),('warm',(.20,.093,.10),.25),
                    ('braid',(.14,.15,.14),.26),('shade',(.014,.02,.021),.10)]:
        mat=sr.mat.paint("shaft strand "+name,base,rough=.28,wear=.11)
        bs=next(n for n in mat.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
        bs.inputs["Emission Color"].default_value=(*base,1);bs.inputs["Emission Strength"].default_value=glow
        palette[name]=mat
    edge_mat=sr.mat.emit("shaft cable sun glint",(.67,.82,.77),3.5)
    strength=next(n for n in edge_mat.node_tree.nodes if n.type=="EMISSION").inputs["Strength"]
    for frame,v in [(2130,.10),(2154,.12),(2162,1.0),(2170,3.3),(2183,1.8),(2193,.35),(2208,.14)]:
        strength.default_value=v;strength.keyframe_insert("default_value",frame=frame)
    for i,(path,profile) in enumerate(GROUP_PATHS):
        depth=90+i*5
        unit=depth/FOCAL
        group=bpy.data.objects.new("cable bank %d"%i,None); bpy.context.scene.collection.objects.link(group);group.parent=cam
        for offset,width,kind in profile:
            ob=G.cyl("traversing strand", .5*width*unit,1600*unit,loc=(offset*unit,0,0),
                     rot=(90,0,0),verts=20,mat=palette[kind])
            ob.parent=group
            # Narrow strip of grazing reflection along the lit edge, chromatically neutral.
            if kind in ("rim","braid"):
                line=G.cyl("strand edge",max(.47,width*.08)*unit,1600*unit,
                    loc=((offset-.38*width)*unit,0,.44*width*unit),rot=(90,0,0),verts=8,
                    mat=edge_mat)
                line.parent=group
            if kind=="braid":
                for k in range(12):
                    yy=(k-5.5)*109*unit
                    sleeve=G.cyl("splice clamp",width*.58*unit,5*unit,loc=(offset*unit,yy,0),rot=(90,0,0),verts=12,mat=palette["shade"])
                    sleeve.parent=group
        for f,x in path:
            opening=max(0,min(1,(2177-f)/47))
            slope=(640-x)/(1650+4700*(1-opening)**2) * opening
            # The left tracing at 2170 runs 48 px rightwards toward the top of the image.
            if i==3 and f==2170: slope=48/564
            # The close splice behind the arriving car falls out of the direct sun.
            if i==4:
                t=max(0,min(1,(f-2182)/11))
                group.scale.x=1-.72*t
                group.keyframe_insert("scale",frame=f)
            group.location=((x-640)*unit,0,-depth)
            group.rotation_euler.z=-math.atan(slope)
            group.keyframe_insert("location",frame=f);group.keyframe_insert("rotation_euler",frame=f)
        linear(group)

def far_guides(cam):
    """Far shaft strands turn through the frame behind the bright pad and dark underside."""
    m=bpy.data.materials["shaft strand dim"]
    glint=bpy.data.materials["shaft strand rim"]
    unit=600/FOCAL
    group=bpy.data.objects.new("far guide fence", None)
    bpy.context.scene.collection.objects.link(group); group.parent=cam
    rng=random.Random(310)
    for x in [-740,-635,-601,-448,-423,-311,-194,-155,-60,24,123,193,260,294,367,496,531,612,716,780,899,1016]:
        width=rng.choice([2.8,4.1,6.2,8.6]) 
        ob=G.cyl("far shaft guide",.5*width*unit,1400*unit,(x*unit,0,0),
                 rot=(90,0,0),verts=14,mat=(glint if x in [-423,123,531] else m))
        ob.parent=group
    for f,x,angle in [(2198,2250,0),(2206,1370,0),(2216,450,1),(2230,220,3),
                      (2245,10,6),(2260,-90,-1),(2275,90,-2),(2290,230,-2),(2309,285,-4)]:
        group.location=(x*unit,0,-600); group.rotation_euler.z=math.radians(angle)
        group.keyframe_insert("location",frame=f); group.keyframe_insert("rotation_euler",frame=f)
    linear(group)

def build(sc,cam):
    collar()
    carrier(sc,cam)
    cables(cam)
    far_guides(cam)

