"""Traced world-space port, water and launch wash; built after sr.look.day."""
from pathlib import Path
import json, math
import bpy
import sr
from mathutils import Vector
from mathutils import Euler

ROOT=Path(__file__).resolve().parents[2]
SURVEY=json.loads((ROOT/'assets/x07_launch_island/survey.json').read_text())
A,B,C=SURVEY['plane']
WATER=-1.7
KEY={k['f']:k for k in json.loads((Path(__file__).resolve().parent/'sfm/keys_0.json').read_text())}
FOCAL=37.02*1280/36
RING_SECTORS = (147, 169, 196, 218, 244, 272, 294, 315, 337)

def position(frame,px,py,h):
    key=KEY[frame]
    cam=Vector(key['loc'])
    d=Euler(tuple(math.radians(v) for v in key['rot'])).to_matrix()@Vector(((px-640)/FOCAL,(282-py)/FOCAL,-1))
    t=(A*cam.x+B*cam.y+C+h-cam.z)/(d.z-A*d.x-B*d.y)
    return cam+d*t,t

def water_surface():
    verts=[(x,y,A*x+B*y+C+WATER) for x,y in ((-280,-280),(280,-280),(280,280),(-280,280))]
    mesh=bpy.data.meshes.new('tidal surface');mesh.from_pydata(verts,[],[(0,1,2,3)]);mesh.update()
    ob=bpy.data.objects.new('open water',mesh);bpy.context.scene.collection.objects.link(ob)
    m=bpy.data.materials.new('x07 offshore water and sun path');mesh.materials.append(m);m.use_nodes=True
    nt=m.node_tree;nt.nodes.clear();new=nt.nodes.new;ln=nt.links.new
    def feed(sock,value):
        if isinstance(value,bpy.types.NodeSocket):ln(value,sock)
        else:sock.default_value=value
    def calc(op,x,y):
        n=new('ShaderNodeMath');n.operation=op;feed(n.inputs[0],x);feed(n.inputs[1],y);return n.outputs[0]
    def vec(op,x,y):
        n=new('ShaderNodeVectorMath');n.operation=op;feed(n.inputs[0],x);feed(n.inputs[1],y);return n.outputs[0]
    def noise(coords,scale,detail,dist=0):
        q=new('ShaderNodeTexNoise');feed(q.inputs['Vector'],coords);q.inputs['Scale'].default_value=scale
        q.inputs['Detail'].default_value=detail;q.inputs['Roughness'].default_value=.55;q.inputs['Distortion'].default_value=dist
        return q.outputs['Fac']
    def ramp(val,points):
        n=new('ShaderNodeValToRGB');feed(n.inputs[0],val);r=n.color_ramp
        for i,(pos,col) in enumerate(points):
            el=r.elements[i] if i<2 else r.elements.new(pos);el.position=pos
            el.color=(*col,1)
        return n.outputs['Color']
    coords=new('ShaderNodeTexCoord');p=coords.outputs['Object']
    base=ramp(noise(p,.095,4.2),[(.20,(.034,.080,.145)),(.76,(.056,.116,.198))])
    # Crest bands run nearly horizontally across the late reflection. Two scales split long streaks.
    wind=vec('MULTIPLY',p,(.62,4.7,.19))
    swell=noise(wind,1.65,2.7,.40); rip=noise(wind,5.2,2.3,.55)
    crest=calc('ADD',calc('MULTIPLY',swell,.55),calc('MULTIPLY',rip,.45))
    glitter=ramp(crest,[(.37,(0,0,0)),(.55,(.20,.20,.20)),(.62,(.79,.79,.79)),(.73,(1,1,1))])
    # Sun glint is directional. Window coordinates express the view cone; the moving wave normals stay fixed to the sea.
    v=vec('SUBTRACT',coords.outputs['Window'],(.746,1.13,0))
    v=vec('MULTIPLY',v,(3.52,1.88,0))
    length=new('ShaderNodeVectorMath');length.operation='LENGTH';ln(v,length.inputs[0])
    weight=ramp(length.outputs['Value'],[(.02,(1,1,1)),(.40,(.70,.70,.70)),(.76,(.12,.12,.12)),(.99,(.018,.018,.018))])
    spark=calc('MULTIPLY',glitter,weight)
    tint=new('ShaderNodeMixRGB');tint.blend_type='ADD';feed(tint.inputs[0],spark);feed(tint.inputs[1],base);tint.inputs[2].default_value=(1.82,1.86,1.98,1)
    em=new('ShaderNodeEmission');ln(tint.outputs[0],em.inputs[0]);em.inputs[1].default_value=1.15
    ln(em.outputs[0],new('ShaderNodeOutputMaterial').inputs['Surface'])
    return ob

def launch_wash():
    # Positions and full extents at the opening, with a common ground-attached annulus.
    spots=[(-90,327,380,320),(50,358,530,365),(159,402,463,335),(245,471,390,305),
           (408,535,412,280),(603,601,365,222),(804,528,388,292),(958,442,432,310),
           (1100,349,535,349),(1246,303,407,274),(809,-39,300,195)]
    for i,(px,py,w,h) in enumerate(spots):
        pos,d=position(829,px+max(0,(px-700)*.10),py+(4 if px>860 else 21),3.62+.3*math.sin(i*2))
        unit=d/FOCAL
        if px>860 and py<455:
            # The denser upper crown catches the hard sun while the skirts fall into shade.
            w*=1.11;h*=1.18
            col=(.93,.94,.88);density=1.69;scatter=.93
        elif px<420:
            col=(.70,.78,.76);density=1.75;scatter=.48
        else:
            col=(.86,.88,.83);density=1.42;scatter=.70
        obj=sr.fx.smoke_volume(f'launch wash bank {i:02d}',pos,(w*unit,h*unit*1.35,h*unit*.98),
                    density,rgb=col,noise_scale=1.14+(i%3)*.15,
                    drift=(.15,-.08,.1),ms=scatter,kind='bank',seed=6.3+i)
        # The bank continues to spread from the mouth into adjacent service bays as the car rises.
        for f,outward,scale in ((829,0,(1,1,1)),(841,.25,(1.06,1.04,1.01)),
                                (858,.74,(.88,.81,.72)),(883,1,(.78,.72,.66))):
            obj.location=pos+outward*Vector((.26*(px-640)/640,-.38,.23))
            obj.scale=scale
            obj.keyframe_insert('location',frame=f);obj.keyframe_insert('scale',frame=f)
    # A low, cool, backlit layer shows between the lit rising lobes on the cut-in.
    for i,(px,py,w,h) in enumerate([(78,545,400,165),(232,552,325,150),(365,576,255,155)]):
        p,d=position(829,px,py,4.12)
        sr.fx.smoke_volume('shadowed wash underside '+str(i),p,(w*d/FOCAL,1.2*h*d/FOCAL,h*d/FOCAL),
            2.55,rgb=(.38,.49,.50),ms=.16,noise_scale=1.22,drift=(-.10,.08,.06),kind='billow',seed=80+i)
    # The near half is below the opening crop. It comes into view around the
    # inner rim as camera height increases, with clear deck between the banks.
    cx,cy,radius = SURVEY['ring']
    for i,degrees in enumerate(RING_SECTORS):
        theta=math.radians(degrees)
        r=radius-6.8+.38*math.sin(3*theta)
        x=cx+r*math.cos(theta)
        y=cy+r*math.sin(theta)/math.sqrt(1+B*B)
        height=A*x+B*y+C+4.1
        wind=(.23*math.cos(theta),.23*math.sin(theta),.08)
        puff=sr.fx.smoke_volume(f"Inner apron ring {degrees}",(x,y,height),
            (2.7+.65*math.sin(i*1.4),1.64,1.48+.35*math.cos(i)),1.1,
            (.86,.88,.80),drift=wind,ms=.50,kind="billow",seed=101+i)
        puff.rotation_euler.z=theta+math.pi/2
        puff.keyframe_insert("location",frame=829)
        puff.location+=Vector(wind)*3.3
        puff.keyframe_insert("location",frame=930)
    # More distant sections of the exhaust bank pass the tower after the first vent ring shrinks.
    for i,(px,py,w,h) in enumerate([(-50,403,580,360),(120,481,520,316),(291,552,347,236),(1066,513,345,220)]):
        p,d=position(853,px,py,3.25)
        sr.fx.smoke_volume('secondary tower wash '+str(i),p,(w*d/FOCAL,h*d/FOCAL*1.5,h*d/FOCAL*.85),
            1.15,rgb=(.9,.91,.80),ms=.62,noise_scale=1.2,drift=(.22,.03,.1),kind='billow',seed=i+31)

def low_stratus(cam):
    spots=[(1081,445,147,99),(968,352,125,89),(1124,85,137,90),(153,470,224,115),
           (139,302,244,129),(239,190,271,195),(49,376,202,161),(315,63,199,119)]
    for i,(x,y,w,h) in enumerate(spots):
        w*=1.15; h*=1.28
        pos,d=position(930,x,y,8.2+i%3*.33)
        path=Path(__file__).resolve().parent/'tex'/f'stratus_r2_{i%5}.png'
        m=bpy.data.materials.new('low stratus feather '+str(i));m.use_nodes=True
        nt=m.node_tree;nt.nodes.clear();new=nt.nodes.new;ln=nt.links.new
        im=new('ShaderNodeTexImage');im.image=bpy.data.images.load(str(path),check_existing=True);im.extension='CLIP'
        em=new('ShaderNodeEmission');ln(im.outputs['Color'],em.inputs['Color']);em.inputs['Strength'].default_value=.90
        alpha=new('ShaderNodeMixShader');atten=new('ShaderNodeMath');atten.operation='MULTIPLY';ln(im.outputs['Alpha'],atten.inputs[0]);atten.inputs[1].default_value=.64;ln(atten.outputs[0],alpha.inputs[0]);ln(new('ShaderNodeBsdfTransparent').outputs[0],alpha.inputs[1]);ln(em.outputs[0],alpha.inputs[2]);ln(alpha.outputs[0],new('ShaderNodeOutputMaterial').inputs['Surface']);m.surface_render_method='BLENDED'
        obj=sr.proj.quad_at('low sea stratus '+str(i),cam,930,[(x-w/2,y+h/2),(x+w/2,y+h/2),(x+w/2,y-h/2),(x-w/2,y-h/2)],d,mat=m)
        obj.visible_shadow=False

def build_ground(cam,sc):
    root=sr.asset.load('x07_launch_island')
    for name,p in SURVEY['anchors'].items():
        sr.proj.anchor(name,p,parent=root)
    water_surface()
    launch_wash()
    low_stratus(cam)
    sc.eevee.use_volume_custom_range=True
    sc.eevee.volumetric_start=.35
    sc.eevee.volumetric_end=185
    return root

