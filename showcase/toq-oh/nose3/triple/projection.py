"""Render the actual native mesh buffers, material assignments and animated cameras."""
from pathlib import Path
import json
import sys
import numpy as np
from PIL import Image

root=Path(__file__).resolve().parents[2]
work=root/"notes/triple"
buffers=work/"film/buffers"
sys.path.insert(0,str(work/"film/gl"))
import moderngl as gl

ctx=gl.create_standalone_context(require=330)
print("Graphics",ctx.info["GL_RENDERER"],flush=True)
data=json.loads((buffers/"scene.json").read_text(encoding="utf8"))
animation=json.loads((root.parent/"toq-oh/export/scene_triple_RGB/animation.json").read_text(encoding="utf8"))
tracks={k:np.asarray(m,np.float32).reshape(-1,4,4) for k,m in animation["tracks"].items()}
width,height=1280,720
vertex="""
#version 330
uniform mat4 world, camera, lightView;
in vec3 position, normal;
out vec3 pos, nrm;
out vec4 lightPos;
void main(){
 vec4 p=world*vec4(position,1);
 pos=p.xyz; nrm=transpose(inverse(mat3(world)))*normal;
 lightPos=lightView*p; gl_Position=camera*p;
}
"""
fragment="""
#version 330
uniform vec3 base, eye;
uniform float metal, rough, alpha;
uniform int floorPart;
uniform sampler2DShadow shadow;
in vec3 pos,nrm;
in vec4 lightPos;
out vec4 result;
const vec3 key=vec3(-0.48,-0.42,0.77);
float shade(vec3 N){
 vec3 p=lightPos.xyz/lightPos.w*.5+.5;
 float bias=.00024+.00034*(1.-clamp(dot(N,key),0.,1.));
 if(any(lessThan(p,vec3(0)))||any(greaterThan(p,vec3(1))))return 1.;
 float hit=0.; vec2 texel=vec2(1./3072.);
 for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)
    hit+=texture(shadow,vec3(p.xy+vec2(i,j)*texel*1.45,p.z-bias));
 return hit/9.;
}
vec3 filmic(vec3 x){
 vec3 y=(x*(2.51*x+.03))/(x*(2.43*x+.59)+.14);
 return pow(clamp(y,0.,1.),vec3(1./2.2));
}
float softbox(vec3 r,vec3 l,vec3 u,float wide,float narrow,float rr){
 vec3 v=normalize(cross(l,u));u=normalize(cross(v,l));float z=dot(r,l);
 if(z<=.02)return 0.;
 vec2 uv=abs(vec2(dot(r,u),dot(r,v)))/z;
 vec2 border=vec2(wide,narrow);vec2 softness=vec2(.07+rr*.63);
 vec2 b=1.-smoothstep(border-softness,border+softness,uv);
 return b.x*b.y;
}
void main(){
 vec3 N=normalize(nrm),V=normalize(eye-pos);
 if(!gl_FrontFacing)N=-N;
 vec3 R=reflect(-V,N);
 float shadowing=shade(N);
 if(floorPart==1){
   float fall=exp(-length(pos.xy-vec2(25.,0.))/730.);
   vec3 f=mix(vec3(.012,.018,.028),vec3(.065,.083,.103),fall);
   float distanceToEye=length(pos-eye);
   f*=.40+.60*shadowing;
   f=mix(f,vec3(.012,.018,.028),smoothstep(900.,2600.,distanceToEye));
   result=vec4(filmic(f),1); return;
 }
 vec3 sides=vec3(.76,.88,1.)*max(0.,dot(N,normalize(vec3(.25,.85,.72))))*.72
           +vec3(1.,.96,.9)*max(0.,dot(N,normalize(vec3(-.9,.27,.36))))*.48;
 vec3 light=vec3(.15+.11*(N.z*.5+.5))+sides+vec3(1.,.91,.79)*1.47*max(dot(N,key),0.)*(.21+.79*shadowing);
 vec3 spec=mix(vec3(.036),base,metal);
 vec3 env=vec3(.11+.13*(R.z*.5+.5));
 env+=vec3(1.,.94,.85)*softbox(R,normalize(key),vec3(1,0,0),.48,.38,rough)*2.8;
 env+=vec3(.75,.86,1.)*softbox(R,normalize(vec3(.3,1,.55)),vec3(0,0,1),.58,.18,rough)*2.;
 env+=vec3(.78,.91,1.)*softbox(R,normalize(vec3(.34,-1,.28)),vec3(0,0,1),.62,.16,rough)*1.55;
 env+=vec3(1.,.96,.91)*softbox(R,normalize(vec3(-1,.25,.45)),vec3(0,0,1),.37,.15,rough)*1.5;
 vec3 fres=spec+(1.-spec)*pow(1.-max(dot(N,V),0.),5.);
 vec3 color=base*light*(1.-metal*.80)+env*fres;
 result=vec4(filmic(color*.96),alpha);
}
"""
depth=ctx.program(vertex_shader="#version 330\nuniform mat4 world,lightView;in vec3 position;void main(){gl_Position=lightView*world*vec4(position,1);}",fragment_shader="#version 330\nvoid main(){}")
program=ctx.program(vertex_shader=vertex,fragment_shader=fragment)
def upload(p,name,a):p[name].write(np.ascontiguousarray(np.asarray(a,dtype="f4").T).tobytes())
def normalized(v):return v/np.linalg.norm(v)
d=normalized(np.array([-.48,-.42,.77]))
right=normalized(np.cross([0,0,1],d))
up=np.cross(d,right)
light=np.eye(4);light[:3,:3]=np.array([right/510,up/510,-d/650])
light[:3,3]=-light[:3,:3]@np.array([112,0,162])
for p in (depth,program):upload(p,"lightView",light)
shadow=ctx.depth_texture((3072,3072));shfb=ctx.framebuffer(depth_attachment=shadow)
shadow.filter=(gl.LINEAR,gl.LINEAR);shadow.repeat_x=shadow.repeat_y=False
program["shadow"]=0
screen=ctx.simple_framebuffer((width,height),components=3,samples=4)
resolved=ctx.simple_framebuffer((width,height),components=3)
def vaos(raw):
    buf=ctx.buffer(raw)
    return ctx.vertex_array(program,[(buf,"3f 3f","position","normal")]),ctx.vertex_array(depth,[(buf,"3f 12x","position")])
surfaces=[]
for group,mat,id_ in data["groups"]:
    a,b=vaos((buffers/(id_+".bin")).read_bytes())
    surfaces.append((group,mat,a,b))
surfaces.sort(key=lambda x:("controlled smoke lens" in x[1],x[0],x[1]))
floor_vertices=[(-5500,-5500,-.08),(5500,-5500,-.08),(5500,5500,-.08),(-5500,-5500,-.08),(5500,5500,-.08),(-5500,5500,-.08)]
floor,_=vaos(np.asarray([(*v,0,0,1) for v in floor_vertices],"f4").tobytes())
identity=np.eye(4)
dest=work/"media/release-frames";dest.mkdir(exist_ok=True)
shots=[int(s) for s in sys.argv[1].split(",")] if len(sys.argv)>1 else range(len(data["cameras"]))
for i in shots:
    cam,eye=data["cameras"][i]
    ctx.enable(gl.DEPTH_TEST)
    shfb.use();shfb.clear(depth=1);ctx.viewport=(0,0,3072,3072)
    last=None
    for group,mat,a,b in surfaces:
        if "controlled smoke lens" in mat:continue
        if group!=last:upload(depth,"world",tracks[group][i]);last=group
        b.render()
    screen.use();ctx.viewport=(0,0,width,height);screen.clear(.096,.128,.170,1,depth=1)
    shadow.use(0);upload(program,"camera",cam);program["eye"]=eye
    program["floorPart"]=1;upload(program,"world",identity);floor.render()
    program["floorPart"]=0
    last=None;lastmat=None
    ctx.enable(gl.BLEND);ctx.blend_func=(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)
    for group,mat,a,b in surfaces:
        if group!=last:upload(program,"world",tracks[group][i]);last=group
        if mat!=lastmat:
            m=data["materials"][mat];smoke="controlled smoke lens" in mat
            program["base"]=tuple([.010,.015,.019] if smoke else m["color"])
            program["metal"]=m.get("metallic",0);program["rough"]=m.get("roughness",.3);program["alpha"]=.52 if smoke else 1.
            lastmat=mat
        a.render()
    ctx.disable(gl.BLEND);ctx.copy_framebuffer(resolved,screen)
    raw=resolved.read(components=3,alignment=1)
    Image.frombytes("RGB",(width,height),raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(dest/f"{i:04}.jpg",quality=94,subsampling=0)
    if i%32==0:print("Frame",i,flush=True)
