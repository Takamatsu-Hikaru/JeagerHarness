"""Station structures surveyed in the masked rail solve and retargeted to the subject camera."""
import sys
sys.path.insert(0,r"D:\Craft\projects\shot-replica")
import sr

import json, math, random
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector,Matrix
from sr.kit import _B

SHOT=Path(__file__).resolve().parents[2]/"shots/l5_eva"
sys.path.insert(0,str(SHOT/"tools"))
from solve_space import Camera, rotation, BLENDER_TO_CV

SCALE=2.65        # Background is behind both time-varying foreground rigs.
Z=Vector((0,0,1))

def empty(name):
    ob=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(ob)
    ob.empty_display_size=.35
    return ob

def anchor(name,point,parent):
    ob=empty("anchor:"+name)
    ob.location=point
    ob.parent=parent
    return ob

def line(f,name):
    return TRACES[str(f)]["lines"][name]["pts"]

def cast_metal(name, rgb, metallic=.25, roughness=.49, specular=.5):
    """Painted castings with fine mottling and a scratched machining direction."""
    mat=bpy.data.materials.new("eva_station_"+name)
    mat.use_nodes=True
    nt=mat.node_tree;bs=nt.nodes.get("Principled BSDF")
    bs.inputs["Metallic"].default_value=metallic
    bs.inputs["Specular IOR Level"].default_value=specular
    tc=nt.nodes.new("ShaderNodeTexCoord")
    noise=nt.nodes.new("ShaderNodeTexNoise");noise.inputs['Scale'].default_value=1.6
    noise.inputs['Detail'].default_value=4.0
    nt.links.new(tc.outputs['Object'],noise.inputs['Vector'])
    ramp=nt.nodes.new("ShaderNodeValToRGB")
    for e,mult in zip(ramp.color_ramp.elements,[.62,1.26]):
        e.color=(*(v*mult for v in rgb),1)
    nt.links.new(noise.outputs['Fac'],ramp.inputs[0]);nt.links.new(ramp.outputs[0],bs.inputs['Base Color'])
    stretch=nt.nodes.new('ShaderNodeVectorMath');stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(1.3,3.5,16.)
    nt.links.new(tc.outputs['Object'],stretch.inputs[0])
    scratch=nt.nodes.new('ShaderNodeTexNoise');scratch.inputs['Scale'].default_value=2.1
    scratch.inputs['Detail'].default_value=2.5
    nt.links.new(stretch.outputs[0],scratch.inputs[0])
    bump=nt.nodes.new("ShaderNodeBump");bump.inputs['Distance'].default_value=.02;bump.inputs['Strength'].default_value=.16
    nt.links.new(scratch.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    rough=nt.nodes.new('ShaderNodeMapRange');rough.inputs['To Min'].default_value=roughness-.13;rough.inputs['To Max'].default_value=roughness+.11
    nt.links.new(noise.outputs['Fac'],rough.inputs['Value']);nt.links.new(rough.outputs[0],bs.inputs['Roughness'])
    return mat

def palettes():
    return dict(fabric=cast_metal('faded_blanket',(.092,.115,.108),.03,.83,.16),inner=cast_metal('deep_ceiling',(.003,.005,.0045),.04,.78,.08),
                inner_web=cast_metal('ceiling_web',(.010,.018,.017),.08,.72,.11),
                inner_lip=cast_metal('ceiling_lip',(.025,.035,.032),.12,.66,.16),
                painted_lip=cast_metal('lower_enamel',(.31,.32,.25),.10,.52),
                soffit=cast_metal('soffit',(.010,.016,.017),.30),
                web=cast_metal('darkweb',(.035,.045,.046),.37),
                cover=cast_metal('boltedcovers',(.052,.069,.066)),
                edge=cast_metal('rail_edges',(.11,.133,.131),.42),
                charcoal=cast_metal('recess',(.008,.014,.015)),dark=cast_metal('structure',(.032,.043,.044)),
                grey=cast_metal('panels',(.12,.14,.137)),lip=cast_metal('lip',(.24,.28,.269),.43),
                shell=cast_metal('enamel',(.28,.32,.30)),white=cast_metal('coldrolled',(.56,.61,.56),.37),
                steel=sr.mat.metal_bright("eva_station_steel",.31),bronze=cast_metal('bronze',(.31,.25,.12),.48),
                yellow=cast_metal('hazard',(.51,.36,.05),.04),lamp=sr.mat.emit("eva_station_lenses",(.8,.9,.84),1.9),
                wire=cast_metal('wire',(.035,.045,.046),.45),window=sr.mat.glass_dark("eva_station_glass"))

class Chart:
    """Survey ray intersection, either at camera depth or on an independently surveyed Y-plane."""
    def __init__(self,f,depth=95,y_plane=None):
        self.f,self.depth,self.y_plane=f,depth,y_plane
        self.c,self.q=BG.pose(f)
    def pt(self,x,y,relief=0):
        v=self.q@np.array([(x-640)/BG.focal,(y-282)/BG.focal,1.])
        d=self.depth if self.y_plane is None else (self.y_plane-self.c[1])/v[1]
        return Vector(self.c+(d-relief)*v)
    def slab(self,b,corners,thick,material,relief=0):
        front=[b.bm.verts.new(self.pt(*p,relief)) for p in corners]
        back=[b.bm.verts.new(self.pt(*p,relief-thick)) for p in corners]
        idx=b.mi(material)
        for vs in [front,back[::-1]]+[[front[i],back[i],back[i-1],front[i-1]] for i in range(len(front))]:
            b.bm.faces.new(vs).material_index=idx
    def stroke(self,b,points,w,m,relief=0,h=None):
        for a,c in zip(points,points[1:]):
            b.bar(self.pt(*a,relief),self.pt(*c,relief),w,h or w,m=m)

def bind(name,b,parent):
    ob=b.finish(name)
    ob.parent=parent
    return ob

def service_deck(parent):
    # Geometric rails, latticed sides, open underslung trays and a pair of projecting lamp sleds.
    a=Chart(2400,104)
    tip=line(2400,"service_deck.lower_lip")[-1]
    end=line(2400,"service_deck.inner_chord")[-1]
    left0=np.array([784.,198.]);right0=np.array([876.,152.])
    left1=np.array([1036.,385.]);right1=np.array([(tip[0]+end[0])*.5,(tip[1]+end[1])*.5])
    def uv(t,u):
        return (1-t)*((1-u)*left0+u*right0)+t*((1-u)*left1+u*right1)
    def pt(t,u,h=0):
        return a.pt(*uv(t,u),h)
    b=_B()
    for u in [-.03,.0,.28,.56,.78,1.]:
        b.bar(pt(0,u),pt(1,u),.19,.34,M['web'])
        b.bar(pt(0,u,-2.1),pt(1,u,-2.1),.19,.26,M['dark'])
    for i in range(13):
        t=i/12
        b.bar(pt(t,-.02),pt(t,1.02),.19,.25,M['edge'])
        for u in (0,1):
            b.bar(pt(t,u),pt(t,u,-2.1),.18,.25,M['lip'])
        if i==12:continue
        t2=(i+1)/12
        for u in (0,1):
            b.bar(pt(t,u),pt(t2,u,-2.1),.18,.16,M['lip'])
            b.bar(pt(t,u,-2.1),pt(t2,u),.15,.18,M['grey'])
            b.sphere(.23,pt(t,u),M['shell'],8,4)
        for j in range(3):
            if (i+j)%3==1:
                mid=pt(t+.024,(j+.5)/3,.33)
                b.box((.38,.33,.23),mid,m=M['shell' if i%2 else 'lip'])
                b.box((.51,.4,.32),mid+Vector((.03,.01,-.13)),m=M['grey'])
            u1=.015+j/3;u2=(j+1)/3-.02
            corners=[uv(t+.003,u1),uv(t+.003,u2),uv(t2-.004,u2),uv(t2-.004,u1)]
            a.slab(b,corners,.36,M['soffit' if (i+j)%3 else 'cover'],-.14)
            b.bar(pt(t,u1),pt(t2,u2),.09,.13,M['web'])
            if (i+j)%4==1:
                a.stroke(b,[uv(t+.012,u1+.05),uv(t+.012,u1+.14)],.15,M['white'],.08)
    # The two long sides are visible below the piled machinery, with a stepped
    # side skirt, bright gussets and a lower stringer at the foot of the web.
    rng=random.Random(81)
    for k in range(12):
        t=k/12;t2=(k+1)/12
        for u in [0,1]:
            hi=uv(t,u);hi2=uv(t2,u);drop=np.array([-5.,13.])
            a.slab(b,[hi,hi2,hi2+drop,hi+drop],.49,M['soffit'],.25)
            a.stroke(b,[hi+drop,hi2+drop],.14,M['edge'],.57)
            a.stroke(b,[hi+drop,hi2],.13,M['lip'],.63)
            a.slab(b,[hi+drop,hi+drop+[5,0],hi+drop+[0,-5]],.22,M['grey'],.71)
        for j in range(3):
            u0=.07+.3*j
            p=uv(t+.026,u0)
            delta=np.array([rng.randint(6,15),rng.randint(1,6)])
            p2=p+delta
            a.slab(b,[p,p2,p2+[2,5],p+[2,5]],.44,M['grey' if (k+j)%4==1 else 'dark'],.70)
            a.stroke(b,[p+[1,3],p2+[1,3]],.06,M['edge'],.76)
        if k%3==0:
            a.stroke(b,[uv(t+.01,.11),uv(t+.01,.91)],.21,M['charcoal'],.72)
    # Successive nested trays obscure most of the lattice when seen from below.
    # Their flanged edges catch narrow highlights around six recessed equipment bays.
    def tray(t0,t1,u0,u1,drop,relief,material):
        corners=[uv(t0,u0),uv(t1,u0),uv(t1,u1),uv(t0,u1)]
        ofs=np.array([-3.,drop])
        a.slab(b,[p+ofs for p in corners],.50,M[material],relief)
        for k in [0,1,2]:
            v,w=corners[k],corners[(k+1)%4]
            a.slab(b,[v,w,w+ofs,v+ofs],.22,M['web'],relief+.03)
        return [p+ofs for p in corners]
    tray(.025,.974,.036,.955,9,1.02,'dark')
    tray(.045,.957,.11,.87,13,1.23,'cover')
    for k in range(6):
        t=.055+k*.148
        face=tray(t,t+.134,.17,.69,16,1.44,'soffit')
        a.stroke(b,[face[2],face[3]],.19,M['grey'],1.65)
        for j in (0,1):
            p0=uv(t+.022,.25+j*.18)+[-3,16];p1=uv(t+.116,.25+j*.18)+[-3,16]
            u,v=a.pt(*p0,1.63),a.pt(*p1,1.63)
            d=(v-u).normalized()
            b.tube(u,v,.27 if k%3 else .36,M['web' if j else 'grey'],12)
            for w in (.10,.84):
                pos=u.lerp(v,w);b.tube(pos,pos+d*.13,.31 if k%3 else .41,M['lip'],10)
    for u in [.065,.76,.81,.89]:
        p0=uv(.052,u)+[-2,10];p1=uv(.934,u)+[-2,10]
        p,q=a.pt(*p0,1.75),a.pt(*p1,1.75)
        b.tube(p,q,.13 if u<.85 else .22,M['grey'],12)
        for k in range(7):
            v=p.lerp(q,(k+.5)/7);b.tube(v,v+(q-p).normalized()*.21,.18 if u<.85 else .27,M['edge'],10)
    lamp=BG.triangulate({2380:(887,240),2390:(1033,253),2400:(1177,263)})
    anchor('service_deck.lamp',lamp,parent)
    # Map the end lens bank onto the actual multiview lamp point.
    delta=Vector(lamp)-a.pt(1177,263)
    hull=line(2400,"service_deck.lamp_housing")
    ex=(np.array(hull[0])-hull[1])*.75;long=(np.array(hull[3])-hull[2])*1.27;endpix=np.array([1177.,263.])
    for endset,(shift,bracket) in enumerate([((0,0),1),((-285,83),0)]):
        base=endpix+shift
        for u in (0,.49,1):
            start=pt(.74+u*.19,bracket,-.35)
            endpt=a.pt(*(base+ex*.7+long*u),.1)+delta
            b.bar(start,endpt,.28,.34,M['lip' if u!=.49 else 'white'])
        for across in (0,1):
            for row in (0,1):
                xy=base+ex*across+np.array([0,16])*row
                p=a.pt(*xy)+delta;q=a.pt(*(xy+long),-.35)+delta
                b.tube(p,q,.50,M['grey'],12)
                b.tube(p,q.lerp(p,.90),.52,M['white'],12)
                front=Vector(-a.q[:,2])
                b.tube(p+front*.22,p+front*.29,.42,M['lamp'],16)
                for k in (1,2,3,4):
                    mid=p.lerp(q,k/5)
                    b.tube(mid,mid+(q-p).normalized()*.12,.53,M['dark'],12)
    return bind("service deck - open web and lamp outriggers",b,parent)

def guideway(parent):
    # Traced inner chord is the datum for bottom rails and the projecting clamp stations.
    a=Chart(2430,y_plane=2.5)
    lower=np.array([[238,543],[288,537],
                    *line(2430,'guideway.lower_chord'),[982,301],[1110,221],[1260,99],[1400,-54],[1510,-191]],float)
    def pt(i,dz=0,r=0):return a.pt(lower[i,0],lower[i,1]-dz,r)
    b=_B()
    for i in range(len(lower)-1):
        l,h=lower[i],lower[i+1]
        thickness=76 if i<7 else 85
        off=np.array([0,thickness]);rt=[l,h,h-off,l-off]
        a.slab(b,rt,3.2,M['soffit'],-.85)
        # Tall recessed backing and alternating clamp body, seen mostly in silhouette.
        aw=off*1.96
        b0=l-aw;b1=h-aw
        a.slab(b,[l-off*.32,h-off*.32,b1,b0],3.15,M['soffit'],-1.6)
        a.slab(b,[l-off*.90,h-off*.90,b1,b0],2.5,M['cover'],-1.35)
        a.stroke(b,[l-off*.31,h-off*.31],.16,M['web'],.04)
        for v0,v1 in ((l,l-off),(h,h-off)):
            a.stroke(b,[v0,v1],.15,M['web'],.02)
        for y,m,w in [(0,'edge',.23),(8,'charcoal',.33),(64,'web',.22),(85,'dark',.23)]:
            b.bar(pt(i,y,.09),pt(i+1,y,.09),w,w,M[m])
        n=max(1,round(np.linalg.norm(h-l)/48))
        for k in range(n):
            u=k/n;v=(k+1)/n
            lo=l*(1-u)+h*u;hi=l*(1-v)+h*v
            b.bar(a.pt(*lo,.15),a.pt(*(hi-off*.75),.15),.11,.14,M['web'])
            b.bar(a.pt(*hi,.15),a.pt(*(hi-off*.85),.15),.10,.12,M['dark'])
            if k%2==0:
                va=np.array([6,2]);vb=np.array([0,8])
                a.slab(b,[lo-va,lo+va,lo+vb],.24,M['lip'],.22)
    # Rows of slab-sided brake covers and their inset plates, seen above the rail.
    for idx,(x,y,dx,dy) in enumerate([(267,407,71,-18),(351,394,79,-27),(454,363,81,-36),
            (557,324,82,-40),(660,274,75,-40),(767,210,75,-43)]):
        p=np.array([x,y]);v=np.array([dx,dy]);w=np.array([-28,-43]);ch=v*.07
        quad=[p+ch,p+v-ch,p+v+w-ch,p+w+ch]
        sill=np.array([4.,52.])
        a.slab(b,[p,p+v,p+v+sill,p+sill],2.7,M['soffit'],-.05)
        a.stroke(b,[p+v*.17,p+v*.17+sill],.34,M['web'],.23)
        a.slab(b,quad,2.65,M['cover'],.10)
        a.slab(b,[p+v*.13+w*.21,p+v*.86+w*.21,p+v*.86+w*.82,p+v*.13+w*.82],.15,M['dark'],.26)
        a.stroke(b,[p+v*.11+w*.15,p+v*.88+w*.15],.09,M['lip'],.32)
    name='guideway.clamp_corner'
    base=BG.triangulate({2380:TRACES['2380']['anchors'][name],2430:TRACES['2430']['anchors'][name]})
    depth=float(BG.project(2430,base)[2])
    c=Chart(2430,depth)
    edge=np.array(line(2430,'guideway.clamp_lip'),float)
    tr=np.array([43.,30.])
    # Bevels follow the visible break from the painted face to the black underside.
    c.slab(b,[edge[0],edge[-1],edge[-1]+tr,edge[0]+tr+[69,0]],4.8,M['dark'])
    rim=list(edge)+list((edge-np.array([0,10]))[::-1])
    c.slab(b,rim,.29,M['white'],.05)
    for i in range(3):
        lo=edge[i];hi=edge[i+1];shift=np.array([-12.,-132.])
        c.slab(b,[lo,hi,hi+shift,lo+shift],1.9,M['grey'],.08)
        front=[lo*.83+hi*.17+shift*.15,lo*.17+hi*.83+shift*.15,
               lo*.17+hi*.83+shift*.74,lo*.83+hi*.17+shift*.74]
        c.slab(b,front,.25,M['charcoal'],.41)
    anchor(name,base,parent)
    return bind("curved twin track and projecting brake housings",b,parent)

def pressure_column(parent):
    b=_B()
    name='pressure_column.port'
    port=np.array(BG.triangulate({2440:(398,225),2446:(546,198),2452:(690,144),2460:(921,16)}))
    anchor(name,port,parent)
    toward=Vector(BG.pose(2440)[0]-port)
    toward.z=0;toward.normalize()
    side=Z.cross(toward).normalized()
    c=Vector(port)-toward*2.5
    a=Chart(2452,float(BG.project(2452,port)[2]))
    sleeve=line(2452,'pressure_column.sleeve');width=(a.pt(*sleeve[0])-a.pt(*sleeve[-1])).length
    rad=width*.4
    def at(h,r=0,s=0):return c+Z*h+toward*r+side*s
    b.cyl(rad,12,at(.1),m=M['white'],verts=64)
    for h,R,r2,L in [(-6.7,rad*.62,rad,.95),(-7.8,rad*.47,rad*.62,1.3),(7.1,rad,rad*.78,1.7)]:
        b.cyl(R,L,at(h),m=M['steel'],verts=48,r2=r2)
    for h in [-8.5,-7.6,-6.9,-6,-5.7,-5.3,-4.7,-4.45,-4.2,-3.8,-3.5,-3.35,3.2,3.5,3.85,4.9,5.25,5.8,6.2]:
        b.cyl(rad*(1.055 if abs(h)<6.9 else .68),.10 if abs(h)<5 else .18,at(h),m=M['steel' if h%0.4<.25 else 'dark'],verts=48)
    for h in (-3.75,5.55):
        for dz in (-.32,.28):
            pts=[at(h+dz,rad*1.37*math.cos(t*math.tau/36),rad*1.37*math.sin(t*math.tau/36)) for t in range(37)]
            for j in range(36):b.tube(pts[j],pts[j+1],.055,M['bronze'],8)
        for j in range(12):
            v=toward*math.cos(j*math.tau/12)+side*math.sin(j*math.tau/12)
            b.bar(at(h)+rad*.94*v,at(h)+rad*1.37*v,.085,.12,M['grey'])
            b.bar(at(h-.33)+rad*1.37*v,at(h+.33)+rad*1.37*v,.075,.10,M['bronze'])
    # Three levels give the hatch its dark annulus and bright convex centre.
    b.tube(at(0,rad*.82),at(0,rad+.28),rad*.64,M['dark'],48)
    b.tube(at(0,rad+.27),at(0,rad+.35),rad*.57,M['steel'],48)
    b.tube(at(.02,rad+.34),at(.02,rad+.43),rad*.48,M['white'],40)
    for sign in (-1,1):
        x=sign*rad*1.31
        for depth in (-1.6,1.6):
            a0=at(-13.6,depth,x);a1=at(16.1,depth,x)
            b.bar(a0,a1,.25,.34,M['shell'])
            b.bar(a0+side*.30,a1+side*.30,.13,.17,M['lip'])
            for k in range(24):
                h=-13.55+k*1.23
                u=at(h,depth,x);v=at(h+1.23,-depth,x)
                b.bar(u,v,.12,.14,M['grey'])
                b.bar(u,at(h,-depth,x),.15,.14,M['grey'])
    c0=at(-.5,-1.2,rad*1.7); c1=c0+Z*55
    b.bar(c0-Z*25,c1,1.15,.7,M['dark'])
    b.tube(c0-Z*25+side*.71,c1+side*.71,.13,M['grey'],10)
    key=sr.light.area("column gallery reflector",at(7,9,3.5),c,8,16200,(.94,1,.97))
    key.parent=parent
    key.data.use_custom_distance=True
    key.data.cutoff_distance=58
    return bind("pressure column - ribbed shell port cages and service galleries",b,parent)

def aft_deck(parent):
    """Overhead curved galleries, hanging relay boxes and the cross-arm at the tank foot."""
    b=_B();a=Chart(2452,y_plane=3.8)
    # The canopy is seen underneath. The rear span, front lip and crossing webs turn as one deck.
    edge=[(-746,317),(-447,365),(-180,354),(13,315),(170,255),(346,193),(484,136),(597,64),(683,-20),(768,-132)]
    rear=[(x-75,y-118) for x,y in edge]
    lipoffs=np.array([0,16.])
    for i in range(len(edge)-1):
        u,v=np.array(edge[i]),np.array(edge[i+1])
        w,e=np.array(rear[i]),np.array(rear[i+1])
        back=np.array([-58.,-255.])
        a.slab(b,[w,e,e+back,w+back],3.2,M['inner'],-.9)
        a.slab(b,[u,v,e,w],1.25,M['inner'],-.75)
        # Cantilever main frames beneath the continuous overhead deck.
        for j in range(3):
            mix=j/3;en=(j+1)/3
            aa=w*(1-mix)+e*mix;ab=w*(1-en)+e*en
            a.stroke(b,[aa,aa+back],.78,M['inner_web'],-.4)
            a.stroke(b,[aa+back*.12,ab+back*.68],.33,M['inner_lip'],-.4)
            a.stroke(b,[aa+back*.67,ab+back*.67],.31,M['inner_web'],-.3)
            a.slab(b,[aa+back*.29,ab+back*.29,ab+back*.60,aa+back*.60],.19,M['inner_lip'],-.46)
        a.stroke(b,[u,v],.34,M['inner_web'])
        a.stroke(b,[u-lipoffs,v-lipoffs],.17,M['inner_lip'])
        a.stroke(b,[w,e],.4,M['inner_web'],-1.4)
        for t in [0,.33,.66]:
            s=t+.32
            p,q=u*(1-t)+v*t,u*(1-s)+v*s;r=w*(1-s)+e*s
            b.bar(a.pt(*p),a.pt(*r),.22,.25,M['inner_web'])
            b.bar(a.pt(*q),a.pt(*r),.19,.23,M['inner_web'])
            b.bar(a.pt(*q),a.pt(*(q-np.array([4,30])),-1.7),.25,.26,M['inner_web'])
    bind("upper soffit and its framed recesses",b,parent)
    b=_B()
    # Flanged bearing columns and guides carry the gallery around the tank.
    for left,top,right,bottom,width,material in [
         (748,-85,727,568,16,'dark'),(774,-75,749,562,9,'web'),(804,-49,795,489,5,'edge'),
         (313,227,287,564,6,'edge'),(349,236,320,562,4,'lip'),
         (457,279,439,560,5,'grey'),(424,269,407,562,5,'edge')]:
        u=np.array([left,top]);v=np.array([right,bottom]);side=np.array([width,0])
        a.slab(b,[u,v,v+side,u+side],.6,M[material],.8)
        a.stroke(b,[u+side,v+side],.11,M['edge'],.84)
    # The broad platform sits beneath the pressure tank. Cut its lower edge
    # back into the shadow to reveal the lighter lip and open cross bracing.
    for corners,material in [
        ([(538,401),(700,365),(776,364),(769,388),(560,429)],'cover'),
        ([(560,429),(769,388),(744,411),(582,449)],'soffit'),
        ([(602,440),(739,417),(801,417),(798,431),(606,453)],'grey'),
        ([(769,392),(902,402),(960,437),(958,465),(774,447)],'web'),
        ([(722,447),(791,438),(896,470),(893,489),(728,467)],'grey'),
        ([(441,491),(500,469),(637,504),(665,522),(620,532)],'web')]:
        a.slab(b,corners,1.4,M[material],1.15)
    for u,v,w in [((445,397),(722,341),.30),((472,407),(471,485),.35),
                  ((714,452),(859,493),.33),((645,512),(809,470),.33),
                  ((587,444),(733,420),.18),((857,485),(852,562),.25)]:
        a.stroke(b,[u,v],w,M['edge'],1.32)
    for xx,y0,y1 in [(422,392,487),(499,385,473)]:
        a.stroke(b,[(xx,y0),(xx-3,y1)],.42,M['shell'],1.1)
    casing=np.array(line(2452,"aft_deck.box_rim"))
    for i,(u,v) in enumerate(zip(casing,casing[1:])):
        t=np.array([-2.,63.]);l=np.array([-13.,18.])
        a.slab(b,[u,v,v-np.array([1.,31.]),u-np.array([1.,31.])],3.4,M['soffit'],-.6)
        a.slab(b,[u,v,v+t,u+t],3.4,M['cover'],.22)
        a.slab(b,[u+t,v+t,v+t+l,u+t+l],2.6,M['charcoal'],.32)
        p=u+.16*(v-u)+t*.16;q=u+.84*(v-u)+t*.16
        a.slab(b,[p,q,q+t*.58,p+t*.58],.14,M['dark'],.53)
        a.stroke(b,[p+t*.60,q+t*.60],.12,M['lip'],.6)
        for j in range(5):
            b.bar(a.pt(*(u+(v-u)*j/5),.6),a.pt(*(u+(v-u)*(j+.5)/5-[0,11]),.6),.09,.09,M['lip'])
    # Visible shadows between the cutoff upper bearings and the projecting service shelves.
    for x,y in [(415,396),(492,384),(728,399),(892,442)]:
        a.slab(b,[(x,y),(x+12,y-3),(x+14,y+15),(x+8,y+24),(x-2,y+20)],.4,M['dark'],1.6)
    # Layered ankle platforms at the tank and a smaller return beam in the opposite quadrant.
    for f,p0,p1,w,mat in [(2452,(402,420),(778,350),9,'shell'),(2452,(43,423),(421,419),29,'painted_lip'),
                (2452,(422,493),(792,472),14,'grey'),(2452,(755,459),(957,474),20,'shell'),
                (2452,(815,420),(960,392),21,'grey')]:
        x=np.array(p0);y=np.array(p1);h=np.array([0.,w])
        a.slab(b,[x,y,y+h,x+h],2.8,M[mat],.30)
        if mat=='painted_lip':
            # Three triangular warning placards have a sunlit bevel, yellow rim,
            # dark face and a small cutout below the fork of the printed A.
            for j in (5.83,6.62,7.44):
                p=x+(y-x)*j/8
                a.slab(b,[p+[1,1],p+[15,w-1],p+[-9,w-1]],.23,M['yellow'],.86)
                a.slab(b,[p+[1,5],p+[12,w-3],p+[-6,w-3]],.15,M['charcoal'],.96)
                a.stroke(b,[p+[-2,22],p+[1,12],p+[6,22]],.085,M['yellow'],1.00)
        if mat=='shell':a.stroke(b,[x,y],.17,M['lip'],.55)
    service=bind("underslung flanged bearings and service ledges",b,parent)
    # The near sector leaves the view faster than the masked far-rail solve at the exit.
    # Match the accelerated lateral travel after the camera crosses the tank.
    for f,drift in [(2310,(0,0,0)),(2454,(0,0,0)),(2460,(2.1,0,1.4)),(2467,(12,0,7.5)),(2474,(25,0,12.5))]:
        service.location=drift;service.keyframe_insert("location",frame=f)
    return service

def lower_carriage(parent):
    a=Chart(2474,91);b=_B()
    beam=np.array(line(2474,'lower_carriage.beam'),float);rim=np.array(line(2474,'lower_carriage.chamfer_edge'),float)
    edges=list(beam)+list(rim[1:]);corners=[[-730,277],*edges,[795,777],[-700,834]]
    a.slab(b,corners,3.2,M['dark'])
    uv=np.array([[p[0],p[1]-2] for p in beam]);lip=np.array([0.,43.])
    a.slab(b,list(uv)+list((uv+lip)[::-1]),1.1,M['grey'],.42)
    a.stroke(b,beam,.28,M['lip'],.83)
    a.stroke(b,rim,.50,M['lip'],.56)
    a.stroke(b,[[x,y+40] for x,y in beam],.25,M['charcoal'],.53)
    # Reinforced flange surrounds a partly open relief bay rather than a single flat cover.
    for u,v in [((-75,467),(73,368)),((66,461),(117,365)),((518,359),(619,470))]:
        a.stroke(b,[u,v],.38,M['web'],.95)
        off=np.array([0.,6.])
        a.stroke(b,[np.array(u)+off,np.array(v)+off],.23,M['charcoal'],.94)
    for xx,yy in [(40,388),(134,371),(324,376),(435,377),(482,370)]:
        a.slab(b,[(xx-5,yy),(xx+8,yy-1),(xx+12,yy+14),(xx+3,yy+20),(xx-8,yy+15)],.28,M['charcoal'],.93)
        a.stroke(b,[(xx-10,yy-3),(xx+13,yy-4)],.12,M['lip'],1.0)
    for i,(x,y,w,h) in enumerate([(-398,340,260,230),(-143,355,244,176),(68,366,112,172),(181,384,163,161),(353,373,177,172),(371,544,203,129)]):
        panel=np.array([[x+6,y],[x+w-6,y+8],[x+w,y+17],[x+w+12,y+h-10],[x+w+4,y+h],[x+4,y+h+2],[x-5,y+h-9],[x-6,y+11]])
        a.slab(b,panel,1.05,M['cover' if i%4 else 'dark'],.40+(.32 if i%2 else 0))
        if i%2:
            c=panel.mean(0)
            a.slab(b,[c+(p-c)*.87 for p in panel],.25,M['edge'],.91)
        for j,k in enumerate((0,1,4,5)):
            p=panel[k]*.85+panel.mean(0)*.15
            pos=a.pt(*p,1.31)
            b.tube(pos,pos+Vector(a.q[:,2])*.1,.16,M['charcoal'],10)
        if i>1:
            for k in range(5):
                X=x+w*.10+k*w*.16
                a.slab(b,[(X,y+28),(X+4,y+28),(X+4,y+30),(X,y+30)],.03,M['charcoal'],1.28)
            for k in (0,1):
                X=x+w*.13+k*w*.69;Y=y+h*.21
                a.stroke(b,[(X,Y+13),(X+2,Y+2),(X+12,Y-2)],.16,M['web'],1.22)
            xx=x+.56*w;yy=y+.65*h
            eye=[(xx+17*math.cos(j*math.tau/20),yy+11*math.sin(j*math.tau/20)) for j in range(20)]
            a.slab(b,eye,.42,M['lip'],1.22)
            a.slab(b,[(xx+(u-xx)*.45,yy+(v-yy)*.52) for u,v in eye],.08,M['charcoal'],1.26)
    # Flexible harnesses follow the chamfer down into the two knee-height valve pockets.
    for points,radius in [
        ([(518,345),(533,353),(546,373),(570,389),(592,414),(619,430),(649,457)],.46),
        ([(512,371),(531,384),(547,412),(551,448),(544,489),(541,533)],.42),
        ([(15,389),(43,392),(78,403),(103,425),(120,466),(142,491)],.32),
        ([(325,385),(337,407),(345,430),(344,462),(350,492),(349,528)],.32)]:
        for start,end in zip(points,points[1:]):
            u,v=a.pt(*start,1.67),a.pt(*end,1.67);d=(v-u).normalized()
            b.tube(u,v,radius,M['charcoal'],14)
            n=max(2,int((v-u).length/.20))
            for j in range(n):
                k=u.lerp(v,(j+.25)/n)
                b.tube(k,k+d*.09,radius*1.14,M['web' if j%3 else 'edge'],12)
    # Faceted quilted covers stand proud of the underlying pockets. Their folds
    # and curled hems break both the rim silhouette and the illumination.
    for idx,(x,y,w,h) in enumerate([(169,385,183,152),(365,409,172,141),(360,356,161,64)]):
        nx=16;ny=11;verts=[]
        def fabric(u,v):
            side=math.sin(math.pi*u)*math.sin(math.pi*v)
            crease=math.cos(11*u-8*v+idx)+.55*math.cos(17*u+12*v)
            X=x+w*u+6*math.sin(math.pi*v)*(u-.3)+2.5*math.sin(v*math.pi*3+idx)
            Y=y+h*v+4.5*math.sin(1.5*math.pi*u)+3*u+1.7*math.sin(11*u+4*v)
            return a.pt(X,Y,1.22+side*(.72+(.14 if idx==0 else .26)*crease))
        for j in range(ny+1):
            verts.append([b.bm.verts.new(fabric(i/nx,j/ny)) for i in range(nx+1)])
        for j in range(ny):
            for i in range(nx):
                face=b.bm.faces.new([verts[j][i],verts[j][i+1],verts[j+1][i+1],verts[j+1][i]])
                face.material_index=b.mi(M['fabric' if idx==0 else 'grey'])
                face.smooth=True
        for edge in [verts[0],verts[-1],*[ [row[k] for row in verts] for k in (0,-1)]]:
            for u,v in zip(edge,edge[1:]):b.tube(u.co,v.co,.10,M['edge'],8)
    for x,y,rx,ry in [(276,487,19,13),(382,379,18,12),(420,549,18,12)]:
        loop=[(x+rx*math.cos(math.tau*i/24),y+ry*math.sin(math.tau*i/24)) for i in range(24)]
        a.slab(b,loop,.36,M['lip'],2.22)
        a.slab(b,[(x+(u-x)*.42,y+(v-y)*.53) for u,v in loop],.07,M['charcoal'],2.30)
    stencil(b,a,"M O S C V A",440,416,2.5,3.5,M['web'])
    for x in [-120,52,71,151,335,477]:
        a.slab(b,[(x,345),(x+17,346),(x+17,363),(x,361)],.23,M['bronze' if x<100 else 'dark'],.85)
    anchor('lower_carriage.chamfer',a.pt(*rim[0]),parent)
    return bind("near independent shield - chamfer, fasteners and plated tongue",b,parent)

def stencil(b,a,text,x,y,relief,height,material):
    # Chart x is screen right, text y is screen up, so the face normal points to the lens.
    from sr.kit import _label_mesh
    R=Matrix((Vector(a.q[:,0]),Vector(-a.q[:,1]),Vector(-a.q[:,2]))).transposed()
    mesh=_label_mesh(text,height*a.depth/BG.focal)
    b.mesh(mesh,Matrix.Translation(a.pt(x,y,relief))@R.to_4x4(),material)
    bpy.data.meshes.remove(mesh)

def exit_cases(parent):
    b=_B();a=Chart(2474,106)
    name='aft_deck.case_left';origin=TRACES['2474']['anchors'][name]
    anchor(name,a.pt(*origin),parent)
    boxrim=np.array(line(2474,'aft_deck.case_lid'));x,y=boxrim[0]
    end=boxrim[-1]; width=(end[0]-x)*1.45
    a.slab(b,[(x,y),(x+width,y+17),(x+width,y+174),(x-8,y+157)],4.1,M['grey'])
    for i in range(5):
        for j in range(2):
            u=x+10+i*width*.193;v=y+15+i*1.8+j*65
            a.slab(b,[(u,v),(u+width*.174,v+3),(u+width*.174,v+51),(u,v+49)],.27,M['dark' if (i+j)%4==0 else 'shell'],.30)
            a.stroke(b,[(u+3,v+40),(u+30,v+42)],.13,M['dark'],.33)
    a.stroke(b,boxrim,.5,M['lip'],.23)
    a.stroke(b,[(x-2,y+159),(x+width,y+177)],.46,M['lip'],.25)
    for j in range(4):
        u=x+18+j*width*.23;v=y+56+j*1.5
        a.slab(b,[(u,v),(u+43,v+2),(u+43,v+23),(u,v+22)],.21,M['web'],.64)
        for k in range(6):
            a.stroke(b,[(u+6,v+3+k*2.8),(u+38,v+4+k*2.8)],.065,M['lip'],.68)
    for dx in [0,17.,width-28.,width-11.]:
        a.stroke(b,[(x+dx,y+7),(x+dx-2,y+145)],.27,M['web'],.59)
    # A projecting cornice shades the various drawer inserts, face handles and hinges.
    crown=[(x-7,y-7),(x+width+7,y+10),(x+width+14,y+22),(x+width+9,y+28),(x-7,y+9)]
    a.slab(b,crown,2.2,M['dark'],1.08)
    a.stroke(b,[(x-8,y-3),(x+width+7,y+14)],.21,M['edge'],1.50)
    rng=random.Random(2474)
    for i,(u,v,sw,sh) in enumerate([(10,26,42,49),(59,31,61,28),(127,35,63,32),(202,32,45,41),
          (61,65,43,32),(124,75,57,29),(195,88,72,33),(15,92,30,43),(51,108,61,26),(121,111,49,29)]):
        X=x+u;Y=y+v;ch=3.5
        rim=np.array([(X+ch,Y),(X+sw-4,Y+2),(X+sw,Y+ch),(X+sw-2,Y+sh),(X+2,Y+sh-2),(X,Y+sh-6),(X,Y+ch)])
        a.slab(b,rim,.48,M['charcoal'],1.16)
        mid=rim.mean(0);panel=[mid+(P-mid)*.85 for P in rim]
        a.slab(b,panel,.32,M['grey' if i%3 else 'cover'],1.28)
        for k in [0,1]:
            a.stroke(b,[(X+sw*.18+k*sw*.53,Y+3),(X+sw*.18+k*sw*.53,Y+9)],.115,M['lip'],1.48)
        if i%3==0:
            a.slab(b,[(X+7,Y+13),(X+sw-6,Y+15),(X+sw-6,Y+22),(X+7,Y+20)],.19,M['charcoal'],1.47)
            a.stroke(b,[(X+10,Y+17),(X+sw-11,Y+19)],.12,M['lip'],1.54)
        elif i%3==1:
            for j in range(4):
                a.stroke(b,[(X+8,Y+12+j*2.6),(X+sw-8,Y+13+j*2.6)],.05,M['edge'],1.47)
        else:
            for k in range(3):
                xx=X+7+k*7;yy=Y+sh*.63
                a.slab(b,[(xx,yy),(xx+3,yy),(xx+3,yy+2.5),(xx,yy+2.5)],.04,M['bronze'],1.47)
    for lab,dx,dy,h in [('UEG',35,35,4.7),('A-17',95,47,4.1),('06',148,90,5.1),('PWR',74,126,3.8)]:
        stencil(b,a,lab,x+dx,y+dy,1.54,h,M['lip'])
    for side in [0,1]:
        X=x+side*width*.96
        a.slab(b,[(X,y+15),(X+7,y+15),(X+7,y+151),(X-3,y+151)],.58,M['edge'],1.7)
        for k in range(3):
            p=a.pt(X+4,y+29+k*47,1.82);q=a.pt(X+4,y+38+k*47,1.82)
            b.tube(p,q,.19,M['steel'],12)
    for xx in (28,54,215,267,327,399):
        a.slab(b,[(xx,-245),(xx+36,-245),(xx+36,311),(xx,307)],3.4,M['grey' if xx in (54,267) else 'dark'])
        for j in range(24):
            a.stroke(b,[(xx+7,j*8-36),(xx+24,j*8-35)],.13,M['charcoal'],.31)
    curve=line(2474,"aft_deck.left_canister");cx=(curve[0][0]+curve[2][0])/2
    p=a.pt(cx,curve[0][1]); q=a.pt(cx-11,curve[-2][1]);r=(a.pt(*curve[0])-a.pt(*curve[2])).length*.48
    b.tube(p,q,r,M['white'],48)
    for t in [.015,.12,.49,.91,.985]:
        n=(q-p).normalized();mid=p.lerp(q,t)
        b.tube(mid,mid+.17*n,r*1.03,M['steel'],48)
    for x0,y0,x1,y1 in [(219,304,312,217),(43,294,106,225),(240,272,307,270)]:
        a.stroke(b,[(x0,y0),(x1,y1)],.27,M['edge'],.85)
    for sx,sy,r1 in [(85,257,1.1),(213,285,.37),(329,248,.65)]:
        u=a.pt(sx,sy);v=a.pt(sx-3,314)
        b.tube(u,v,r1,M['grey'],20)
        for k in (0,.21,.91):
            pt=u.lerp(v,k);b.tube(pt,pt+(v-u).normalized()*.14,r1*1.09,M['lip'],20)
    cabinet_key=sr.light.area("equipment case inspection light",a.pt(x+63,y+49,7.8),a.pt(x+109,y+64,.6),7,1350,(.87,.95,.91))
    cabinet_key.parent=parent;cabinet_key.data.use_custom_distance=True;cabinet_key.data.cutoff_distance=39
    # Strip-shaped reflection on the canister's left wall, outside the cabinet's shadow.
    light_loc=a.pt(cx-90,135,8.5);target=a.pt(cx,175,0)
    key=sr.light.area("exit service strip reflector",light_loc,target,5.3,7400,(.91,.98,.95))
    key.parent=parent;key.data.shape='RECTANGLE';key.data.size=2.0;key.data.size_y=10.5
    key.data.use_custom_distance=True;key.data.cutoff_distance=43
    return bind("exit service bulkhead, ribbed relay cabinet and silver canister",b,parent)

def cable_group(parent,early):
    b=_B()
    if early:
        a=Chart(2320,130)
        rails=[(730,12,5.0),(805,10,2.4),(1213,53,3.9),(1227,55,1.2)]
        for n,(x,dx,px) in enumerate(rails):
            if n in (0,2):
                pts=line(2320,'cable_group.bright' if n==0 else 'cable_group.companion')
                x=pts[0][0];dx=(pts[-1][0]-x)*564/(pts[-1][1]-pts[0][1])
            for ofs,weight,mat in [(-2.8,1.15,'wire'),(0,1.0,'lip'),(px*.74,.37,'white'),(px*2.1,.45,'dark')]:
                p=a.pt(x-2*dx+ofs,-1128);q=a.pt(x+3*dx+ofs,1692)
                b.tube(p,q,px*weight*a.depth/BG.focal,M[mat],10)
    else:
        # Narrow guidance strands recede behind the lit service deck at 2400.
        a=Chart(2400,112)
        for i,(x,delta,r) in enumerate([(6,-116,.18),(87,-95,.18),(150,-78,.31),(695,5,.18),(722,9,.3),
                    (803,13,.27),(811,14,.14),(912,28,.3),(928,29,.18)]):
            for off,scale,mat in [(0,1,'wire'),(3,.37,'grey')]:
                p=a.pt(x+off-2*delta,-1128);q=a.pt(x+off+3*delta,1692)
                b.tube(p,q,r*scale,M[mat],10)
        a=Chart(2440,120)
        for x,delta in [(303,-42),(458,-36),(473,-37),(495,-30),(552,-21),(682,-14),(703,-14),(740,-8),(753,-8),(862,8)]:
            b.tube(a.pt(x-delta*2,-1128),a.pt(x+delta*3,1692),.13,M['wire'],10)
    return bind("entry bright guide strands" if early else "shaft wire bundles",b,parent)

def station_camera():
    cam=Camera(1)
    early=json.loads((SHOT/"rail_early_keys.json").read_text())
    cam.keys.update({k['f']:k for k in early})
    cam.frames=np.array(sorted(cam.keys))
    return cam

def pose_key(ob,f,c,Q,s,previous):
    quat=Matrix(Q.tolist()).to_quaternion()
    if previous is not None and previous.dot(quat)<0:quat.negate()
    ob.location=c
    ob.rotation_mode="QUATERNION"
    ob.rotation_quaternion=quat;ob.scale=(s,s,s)
    for pname in ('location','rotation_quaternion','scale'):ob.keyframe_insert(pname,frame=f)
    return quat

def linear_keys(ob):
    for fc in sr.util.fcurves_of(ob):
        for pt in fc.keyframe_points:
            # Match the split focus-model gauge change on the subject camera.
            pt.interpolation='CONSTANT' if int(pt.co.x)==2355 else 'LINEAR'

def animate_station(root):
    prev=None
    for f in range(2310,2475):
        co,qo=VIEW.pose(f)
        cb,qb=BG.pose(f);Q=qo@qb.T
        prev=pose_key(root,f,co-SCALE*Q@cb,Q,SCALE,prev)
    linear_keys(root)

def screen_follow(root,fref,depth,pivot,keys,scale):
    """Independent assemblies use a single rigid move per frame with observed scale/roll."""
    cb,qb=BG.pose(fref)
    base_xy=(np.array(pivot)-[640,282])*depth/BG.focal
    fixed=np.array([*base_xy,depth]);prev=None
    tab=np.array(keys,float)
    for f in range(2310,2475):
        co,qo=VIEW.pose(f)
        x,y,zoom,roll=[np.interp(f,tab[:,0],col) for col in tab[:,1:].T]
        a=math.radians(roll)
        twist=np.array([[math.cos(a),-math.sin(a),0],[math.sin(a),math.cos(a),0],[0,0,1]])
        here=np.array([(x-640)*depth/BG.focal,(y-282)*depth/BG.focal,depth])
        Q=qo@twist@qb.T
        c=co+scale*(qo@(here-zoom*twist@fixed)-zoom*Q@cb)
        prev=pose_key(root,f,c,Q,scale*zoom,prev)
    linear_keys(root)

def build_rail():
    global BG,VIEW,M,TRACES
    BG=station_camera();VIEW=Camera(0);M=palettes()
    TRACES=json.loads((SHOT/"rail_lines.json").read_text())["frames"]
    initial=set(bpy.context.scene.objects)
    root=empty("station background solve")
    service_deck(root);guideway(root);pressure_column(root);aft_deck(root);cable_group(root,False)
    animate_station(root)
    entry=empty("entry tether pair")
    cable_group(entry,True)
    screen_follow(entry,2320,130,(730,0),[(2310,587,0,1,1.9),(2320,730,0,1,0),
          (2330,908,0,1.02,-2.1),(2340,1046,0,1.05,-5.0),(2350,1206,0,1.05,-6),(2360,1396,0,1.05,-8),
          (2390,2000,0,1,-10)],2.9)
    lower=empty("independent approaching lower carriage");lower_carriage(lower)
    screen_follow(lower,2474,91,(520,325),[(2310,-950,840,1,0),(2423,-220,551,.65,19),(2430,-81,521,.7,18),
         (2440,145,434,.79,17),(2446,215,456,.84,12),(2452,301,420,.88,9),(2460,401,414,.93,5),(2466,470,374,.97,2),
         (2470,497,351,.99,1),(2474,520,325,1,0)],2.15)
    exit_root=empty("aft service case approach");exit_cases(exit_root)
    screen_follow(exit_root,2474,106,(451,119),[(2310,-1580,850,.6,0),(2445,-377,507,.78,6),
           (2452,-190,391,.84,4),(2460,24,308,.90,2),(2466,209,230,.94,1),(2470,336,171,.97,0),(2474,451,119,1,0)],2.95)
    bpy.context.view_layer.update()
    return [ob for ob in bpy.context.scene.objects if ob not in initial]
