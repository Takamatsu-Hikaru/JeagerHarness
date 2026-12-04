"""SEV-02 in the ground scaffold. The camera mount carries the separately measured roof motion."""
import json
import math
import random
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
import sr

HERE = Path(__file__).resolve().parent
PAD_DEPTH = 8.0
GLASS_COLOR = (0.020, 0.048, 0.050)
RUBBER = (0.065, 0.073, 0.063)
IVORY = (0.62, 0.60, 0.49)


def painted(name, rgb, roughness=.67, metal=0., contrast=.22, scale=92.):
    mat = bpy.data.materials.new('x07_' + name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    b = nodes.get('Principled BSDF')
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = roughness
    coord = nodes.new('ShaderNodeTexCoord')
    dirt = nodes.new('ShaderNodeTexNoise')
    dirt.inputs['Scale'].default_value = scale
    dirt.inputs['Detail'].default_value = 3.0
    links.new(coord.outputs['Object'], dirt.inputs['Vector'])
    ramp = nodes.new('ShaderNodeValToRGB')
    for e, t, weight in zip(ramp.color_ramp.elements, (.2,.78), (1-contrast,1+contrast)):
        e.position=t
        e.color=(*[min(.98,c*weight) for c in rgb],1)
    links.new(dirt.outputs['Fac'],ramp.inputs[0])
    links.new(ramp.outputs[0],b.inputs['Base Color'])
    links.new(ramp.outputs[0],b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value=.11
    return mat


def build_car(cam, sc):
    data=json.loads((HERE/'car_pose.json').read_text())
    trace=data['geometry']; focal=cam.data.lens*1280/cam.data.sensor_width
    rig=bpy.data.objects.new('SEV-02 roof tracking mount',None)
    sc.collection.objects.link(rig); rig.parent=cam
    def pt(p,d):
        x,y=p
        return Vector(((x-640)*d/focal,(282-y)*d/focal,-d))
    # Intersect the four measured rays with the projective pad plane. The two
    # in-plane directions then supply a single affine transform for the asset.
    corners=trace['roof.pad']
    rays=np.array([pt(p,1.) for p in corners]).T
    _,_,vt=np.linalg.svd(rays * [1,-1,1,-1])
    depths=vt[-1]*PAD_DEPTH/vt[-1].mean()
    a,b,c,d=[pt(p,v) for p,v in zip(corners,depths)]
    normal=(d-a).cross(b-a).normalized()
    if normal.z < 0: normal=-normal
    def roof_d(p):
        ray=pt(p,1.)
        return normal.dot(a)/normal.dot(ray)
    def sheet(name, p, depth, mat):
        if isinstance(p,str): p=trace[p]
        dep=[depth(v) for v in p] if callable(depth) else [depth]*len(p) if isinstance(depth,(float,int)) else depth
        vs=[pt(q,z) for q,z in zip(p,dep)]
        indices=list(range(len(vs)))
        # Consistent normals across adjacent facets. Camera looks down -Z.
        if sum((p[i][0]-p[i-1][0])*(p[i][1]+p[i-1][1]) for i in range(len(p)))<0: indices.reverse()
        me=bpy.data.meshes.new(name); me.from_pydata(vs,[],[indices]); me.update()
        ob=bpy.data.objects.new(name,me); sc.collection.objects.link(ob); ob.parent=rig
        ob.data.materials.append(mat)
        return ob
    def rim(name,p,depth,r,mat):
        for i,(u,v) in enumerate(zip(p,p[1:])):
            z0=depth(u) if callable(depth) else depth
            z1=depth(v) if callable(depth) else depth
            ob=sr.geo.tube(name+str(i),pt(u,z0),pt(v,z1),r,8,mat)
            ob.parent=rig
    def level(z):
        return lambda p: roof_d(p)+z
    def oval(name,mid,ax,ay,depth,mat,steps=40):
        u,v=np.array(ax),np.array(ay)
        p=[tuple(mid+u*math.cos(i*2*math.pi/steps)+v*math.sin(i*2*math.pi/steps)) for i in range(steps)]
        return sheet(name,p,depth,mat)
    def interp(u,v,t): return tuple((1-t)*np.array(u)+t*np.array(v))
    def band(name,u,v,half_width,depth,mat):
        axis=np.array(v)-u
        n=np.array((-axis[1],axis[0]))/np.linalg.norm(axis)*half_width
        sheet(name,[u+n,v+n,v-n,u-n],depth,mat)
    main=painted('ivory shell',IVORY,contrast=.22,scale=18)
    lip=painted('rim end chamfers',(.40,.405,.34),contrast=.22)
    side=painted('port sidewall',(.072,.128,.142),contrast=.16,scale=24)
    inset=painted('bronzed stencil',(.11,.12,.103))
    glass=painted('reflective glazing',GLASS_COLOR,.19,.32,.57,5)
    glass2=painted('glazed panes variation',(.025,.055,.054),.26,.32,.22,7)
    light=painted('brushed sill',(.43,.46,.409),.37,.42)
    dark=painted('dark graphite',(.021,.035,.033),.52,.21)
    rubber=painted('pad cut edge',(.042,.055,.052),contrast=.45)
    bronze=painted('oxidised guide brass',(.44,.294,.115),.30,.42,.24)
    ochre=painted('warning ochre',(.57,.43,.134),.67)
    black=painted('dark seal',(.009,.015,.015),.59,.08)
    # The shared SEV-02 tread has a bevelled lip and sidewall. Reuse the original
    # mesh and its construction orientation, and adapt the tread in this view.
    asset=sr.asset.load('car',name='SEV-02 source')
    pad=next(ob for ob in asset.children_recursive if ob.name.startswith('roof_pad.') or ob.name=='roof_pad')
    pad_mesh=pad.data.copy()
    base=pad.matrix_basis.copy()
    tread=painted('aggregate non-slip',RUBBER,.9,0,.85,215)
    nd,lk=tread.node_tree.nodes,tread.node_tree.links
    bsdf=nd.get('Principled BSDF'); color=bsdf.inputs['Base Color'].links[0].from_socket
    fine=nd.new('ShaderNodeTexVoronoi'); fine.inputs['Scale'].default_value=290
    coords=nd.new('ShaderNodeTexCoord'); lk.new(coords.outputs['Object'],fine.inputs['Vector'])
    fine.inputs['Randomness'].default_value=.89
    grit=nd.new('ShaderNodeValToRGB'); grit.color_ramp.elements[0].position=.16
    grit.color_ramp.elements[0].color=(.22,.20,.155,1)
    grit.color_ramp.elements[1].position=.35; grit.color_ramp.elements[1].color=(.019,.028,.024,1)
    lk.new(fine.outputs['Distance'],grit.inputs[0])
    layer=nd.new('ShaderNodeMixRGB'); layer.inputs[0].default_value=.28; lk.new(color,layer.inputs[1]); lk.new(grit.outputs[0],layer.inputs[2])
    stencil=nd.new('ShaderNodeTexImage'); stencil.image=bpy.data.images.load(str(HERE/'tex'/'roof_stencil_r2.png'),check_existing=True); stencil.image.colorspace_settings.name='Non-Color'
    lk.new(coords.outputs['UV'],stencil.inputs['Vector'])
    paint=nd.new('ShaderNodeMixRGB'); lk.new(stencil.outputs['Color'],paint.inputs[0]); lk.new(layer.outputs[0],paint.inputs[1]); paint.inputs[2].default_value=(.23,.255,.192,1)
    grain=nd.new('ShaderNodeTexImage')
    grain.image=bpy.data.images.load(str(HERE/'tex'/'roof_aggregate_r2.png'),check_existing=True)
    grain.image.colorspace_settings.name='Non-Color'
    lk.new(coords.outputs['UV'],grain.inputs['Vector'])
    grit_rgb=nd.new('ShaderNodeValToRGB')
    for e,t,col in zip(grit_rgb.color_ramp.elements,(.10,.84),[(.013,.023,.022,1),(.116,.135,.140,1)]):
        e.position=t;e.color=col
    lk.new(grain.outputs['Color'],grit_rgb.inputs[0])
    lk.new(grit_rgb.outputs[0],paint.inputs[1])
    worn_ink=nd.new('ShaderNodeValToRGB')
    for e,t,col in zip(worn_ink.color_ramp.elements,(.20,.75),[(.215,.240,.230,1),(.310,.342,.296,1)]):
        e.position=t;e.color=col
    lk.new(grain.outputs['Color'],worn_ink.inputs[0])
    lk.new(worn_ink.outputs[0],paint.inputs[2])
    lk.new(paint.outputs[0],bsdf.inputs['Base Color']);lk.new(paint.outputs[0],bsdf.inputs['Emission Color'])
    nm=nd.new('ShaderNodeBump'); nm.inputs['Strength'].default_value=.21;nm.inputs['Distance'].default_value=.001
    lk.new(grain.outputs['Color'],nm.inputs['Height']);lk.new(nm.outputs[0],bsdf.inputs['Normal'])
    pad.data=pad_mesh; pad.parent=rig; pad.matrix_parent_inverse.identity();pad.matrix_basis=Matrix.Identity(4)
    for ob in list(asset.children_recursive):
        if ob!=pad: bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.objects.remove(asset,do_unlink=True)
    pad_mesh.materials.clear(); pad_mesh.materials.append(tread);pad_mesh.materials.append(rubber)
    uv=pad_mesh.uv_layers.new(name='tread_unwrapped'); pos={}
    for vert in pad_mesh.vertices:
        v=base@vert.co
        x=1-(v.x+11.4)/22.8;y=1-(v.y+12.8)/25.6
        pos[vert.index]=((1-x),1-y)
        # Sidewall drops toward the port chine and away from the optical centre.
        vert.co=a+(d-a)*x+(b-a)*y + Vector((.039,-.008,.056))*(v.z-13.95)
    for p in pad_mesh.polygons:
        for j in p.loop_indices: uv.data[j].uv=pos[pad_mesh.loops[j].vertex_index]
        if len({tuple(round(k,4) for k in pos[pad_mesh.loops[j].vertex_index]) for j in p.loop_indices})<3: p.material_index=1
    pad_mesh.update()
    sheet('port chine', 'roof.port', level(.40),side)
    sheet('lower bumper','roof.skirt',level(.46),dark)
    sheet('pad port return','roof.pad_foot',level(.035),rubber)
    sheet('aft and starboard shoulders','roof.crown',level(.20),main)
    sheet('forward shoulder stamping','roof.brow',level(.105),main)
    # Broad pressed return running up the starboard edge. The narrow inboard
    # bevel turns away from the sun and the crown beyond it faces the key.
    ivory_high=painted('sun-facing crown',(.84,.86,.67),.50,contrast=.10,scale=19)
    shoulder_recess=painted('shoulder latch floor',(.29,.315,.235),.64,contrast=.21,scale=29)
    crown=[(590,-15),(622,-24),(750,142),(731,159)]
    sheet('sunlit return crown',crown,[roof_d(crown[0])+.04,roof_d(crown[1])+.12,
                                      roof_d(crown[2])+.12,roof_d(crown[3])+.04],ivory_high)
    bevel=[(578,-4),(590,-15),(731,159),(718,175)]
    sheet('inboard crown rolled bevel',bevel,[roof_d(bevel[0])+.15,roof_d(bevel[1])+.04,
         roof_d(bevel[2])+.04,roof_d(bevel[3])+.15],lip)
    for k,t in enumerate([.41,.56]):
        p=np.array(interp((586,-7),(726,164),t))
        sheet('crown hinge mortise',[p,p+[4,-3],p+[17,13],p+[13,16]],level(.03),side)
    latch=[(727,186),(745,175),(772,202),(753,217)]
    sheet('stamped latch shadow',latch,level(.063),shoulder_recess)
    for thick,m,i in [(.027,lip,0),(.042,main,1),(.022,lip,2)]:
        j=(i+1)%4; p=np.array(latch[i]);q=np.array(latch[j])
        inner0=.85*p+.15*np.array((750,196));inner1=.85*q+.15*np.array((750,196))
        sheet('latch chamfer',[p,q,inner1,inner0],
              [roof_d(p)+thick,roof_d(q)+thick,roof_d(inner1)+.06,roof_d(inner0)+.06],m)
    sheet('port end bevel','roof.port_end',level(.095),lip)
    sheet('front impact pad',[(410,408),(435,392),(457,432),(434,448)],level(.076),side)
    sheet('right front chamfer',[(744,255),(776,238),(791,270),(750,310)],level(.065),lip)
    sheet('forward shoulder return',[(493,497),(535,460),(747,311),(793,265),(806,253),
         (801,278),(766,320),(749,337),(563,475),(512,502),(485,509)],level(.27),side)
    sheet('skirt forward alloy edge',[(496,497),(546,461),(567,448),(570,456),
         (546,479),(510,502)],level(.156),lip)
    # Recessed keel and corner yokes are a continuous casting below the windscreen.
    # The uneven lower contour remains just visible behind the guide and steam.
    sheet('continuous underbody backbone',[(443,532),(462,502),(508,475),(544,451),
         (743,307),(790,262),(821,252),(851,273),(857,312),(842,345),(813,361),
         (790,369),(776,365),(756,382),(730,393),(710,416),(689,424),(675,445),
         (647,456),(624,474),(603,492),(582,511),(566,523),(551,540),
         (529,562),(451,567)],level(.53),dark)
    sheet('recessed casting face',[(483,513),(541,461),(742,315),(791,270),
         (810,270),(795,306),(759,339),(745,361),(712,380),(683,405),
         (653,433),(604,471),(569,508),(523,538)],level(.46),side)
    for i,t in enumerate(np.linspace(.04,.94,12)):
        p=np.array(interp((497,502),(786,290),t))
        sheet('backbone flange lug',[p,p+[8,-7],p+[13,-1],p+[8,7],p+[1,10]],
              level(.397),lip if i%3==0 else dark)
    for k,(dy,dx,material,radius) in enumerate([(0,0,lip,.024),(5,2,black,.019),(10,4,light,.009)]):
        rim('keel stepped rail',[(487+dx,509+dy),(542+dx,464+dy),(740+dx,320+dy),
                 (799+dx,267+dy)],level(.354+.007*k),radius,material)
    for i,t in enumerate([.09,.36,.63,.82]):
        p=np.array(interp((498,500),(763,311),t))
        band('keel worn access seam',p,p+[6,10],1.05,level(.345),inset)
    sheet('rim diagonal vent','roof.shoulder_vent',level(.063),lip)
    sheet('aft maintenance channel','roof.aft_gutter',level(.136),dark)
    rim('aft gutter outer bronze edge',trace['roof.aft_gutter'][1:4],level(.12),.008,bronze)
    for off in [0,1,2]:
        u=(319+off*2,105+off*5);v=(508+off*2,-6+off*5)
        rim('gutter rail',[u,v],level(.113-.004*off),.007 if off==1 else .004,
            bronze if off==1 else light)
    for t in np.linspace(0.,1.,12):
        p=interp((322,103),(521,-13),t)
        band('gutter spacer',np.array(p)-[2.,-1.],np.array(p)+[3.,5.],1.1,level(.085),side)
    # Actual engraved tread marks (long slots and eight fastening points).
    def tread_uv(u,v): return a+(d-a)*(1-u/480)+(b-a)*(v/530)
    def engrave(pts,mat):
        verts=[tread_uv(x,y)+normal*.002 for x,y in pts]
        me=bpy.data.meshes.new('engraving');me.from_pydata(verts,[],[list(range(len(verts)))]);me.update()
        ob=bpy.data.objects.new('non-slip plate engraving',me);sc.collection.objects.link(ob);ob.parent=rig;ob.data.materials.append(mat)
    for x in (88,374):
        engrave([(x-1.6,161),(x+1.6,161),(x+1.8,376),(x-1.8,376)],black)
    for x in (39,168,420):
        for y in (181,357):
            r=5.5 if x!=168 else 2.5
            engrave([(x+r*math.cos(math.pi*i/8),y+.87*r*math.sin(math.pi*i/8)) for i in range(16)],black)
    # Rectified glazing design coordinates (350 x 125). The four guide points sit on
    # the outer ivory surround. Every section below has a separate optical depth.
    chart=[(488,383),(714,216),(763,310),(543,473)]
    ab=[]; rhs=[]
    for (u,v),(x,y) in zip([(0,0),(350,0),(350,125),(0,125)],chart):
        ab.extend(([u,v,1,0,0,0,-u*x,-v*x],[0,0,0,u,v,1,-u*y,-v*y]))
        rhs.extend((x,y))
    h=np.append(np.linalg.solve(ab,rhs),1).reshape(3,3)
    def window_px(uv):
        xy=h@[*uv,1]
        return tuple(xy[:2]/xy[2])
    def pane_shape(name,wcoords,offset,material):
        xy=[window_px(p) for p in wcoords]
        offsets=offset if isinstance(offset,(list,tuple)) else [offset]*len(xy)
        depths=[roof_d(p)+off for p,off in zip(xy,offsets)]
        ob=sheet(name,xy,depths,material)
        uv=ob.data.uv_layers.new(name='window_chart')
        for j,loop in enumerate(ob.data.loops):
            u,v=wcoords[loop.vertex_index];uv.data[j].uv=(u/350.,1-v/125.)
        return ob
    def window_strip(name,x0,x1,y0,y1,z,mat):
        return pane_shape(name,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)],z,mat)
    glass_depth=.035
    def gl_d(p):return roof_d(p)+glass_depth
    # Measured glass edge and traced sill remain the substrate for this reveal.
    sheet('glazing lead-in','roof.glass_outer',level(.069),lip)
    sheet('glass pocket back','roof.glass',level(.064),black)
    rim('cast header support',trace['roof.glass_header'],level(.064),.006,dark)
    rim('back of sill flange',trace['roof.sill'],level(.063),.015,lip)
    pane_shape('window socket bottom',[(3,7),(340,5),(342,112),(7,117)],.062,dark)
    top_al=painted('window top milled ivory',(.56,.57,.46),.51,contrast=.13)
    inner_lip=painted('window return cast shadow',(.18,.21,.18),.62,contrast=.27,scale=42)
    window_strip('upper reveal stepped lip',1,339,2,11,[-.042,-.042,-.060,-.060],top_al)
    window_strip('upper reveal shadow face',5,336,11,18,[-.060,-.060,.038,.038],inner_lip)
    pane_shape('port reveal curved cheek',[(0,2),(7,9),(14,98),(19,110),(8,116)],
               [-.042,-.060,.008,.022,-.046],top_al)
    pane_shape('starboard reveal',[(330,13),(340,4),(350,113),(342,117),(327,91)],
               [.035,-.052,-.047,-.049,.037],inner_lip)
    window_strip('glazing recessed header',8,332,15,38,.041,black)
    window_strip('upper tinted glass',12,329,17,32,.029,glass2)
    pane=window_strip('smoked glass and moving launch reflection',12,330,39,90,glass_depth,glass)
    ndg,lkg=glass.node_tree.nodes,glass.node_tree.links
    gb=ndg.get('Principled BSDF')
    tex=ndg.new('ShaderNodeTexCoord');sep=ndg.new('ShaderNodeSeparateXYZ');lkg.new(tex.outputs['UV'],sep.inputs[0])
    cx=ndg.new('ShaderNodeValue');cx.name='reflected vapor centre'
    opacity=ndg.new('ShaderNodeValue');opacity.name='reflected vapor amount'
    for f,x,alpha in [(829,.10,.26),(841,.16,.44),(853,.29,.86),(865,.62,.66),(881,.81,.51),(899,.87,.25),(930,.84,.21)]:
        for node,val in [(cx,x),(opacity,alpha)]:
            node.outputs[0].default_value=val;node.outputs[0].keyframe_insert('default_value',frame=f)
    delta=ndg.new('ShaderNodeMath');delta.operation='SUBTRACT';lkg.new(sep.outputs[0],delta.inputs[0]);lkg.new(cx.outputs[0],delta.inputs[1])
    absval=ndg.new('ShaderNodeMath');absval.operation='ABSOLUTE';lkg.new(delta.outputs[0],absval.inputs[0])
    fall=ndg.new('ShaderNodeMapRange');fall.interpolation_type='SMOOTHERSTEP'
    fall.inputs['From Max'].default_value=.42;fall.inputs['To Min'].default_value=1.;fall.inputs['To Max'].default_value=0.
    lkg.new(absval.outputs[0],fall.inputs['Value'])
    uvscale=ndg.new('ShaderNodeVectorMath');uvscale.operation='MULTIPLY';uvscale.inputs[1].default_value=(6.1,1.85,1)
    lkg.new(tex.outputs['UV'],uvscale.inputs[0])
    noise=ndg.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=1.65;noise.inputs['Detail'].default_value=1.8
    lkg.new(uvscale.outputs[0],noise.inputs['Vector'])
    m1=ndg.new('ShaderNodeMath');m1.operation='MULTIPLY';lkg.new(fall.outputs[0],m1.inputs[0]);lkg.new(noise.outputs[0],m1.inputs[1])
    m2=ndg.new('ShaderNodeMath');m2.operation='MULTIPLY';lkg.new(m1.outputs[0],m2.inputs[0]);lkg.new(opacity.outputs[0],m2.inputs[1])
    col=ndg.new('ShaderNodeMixRGB')
    col.inputs[1].default_value=(.025,.053,.05,1);col.inputs[2].default_value=(.305,.33,.285,1)
    lkg.new(m2.outputs[0],col.inputs[0]);lkg.new(col.outputs[0],gb.inputs['Base Color']);lkg.new(col.outputs[0],gb.inputs['Emission Color'])
    gb.inputs['Emission Strength'].default_value=.20;gb.inputs['Roughness'].default_value=.29
    # Steel transom has a rounded front edge and a thicker, shaded underside.
    near_black=painted('aged transom bottom',(.036,.063,.054),.42,.17)
    rail_high=painted('transom rubbed crown',(.285,.335,.30),.35,.30,contrast=.20,scale=15)
    window_strip('transom shadow over pane',8,333,35,44,[.009,.009,.03,.03],near_black)
    window_strip('transom curved upper half',8,332,32,36,[.008,.008,-.029,-.029],inner_lip)
    window_strip('transom highlight',13,326,35.5,38.2,-.032,rail_high)
    window_strip('transom lower rounding',8,332,38.2,40.3,[-.030,-.030,-.014,-.014],inner_lip)
    post=painted('pane spacers',(.071,.106,.087),.47,.16)
    for k,u in enumerate([104,137,217,243]):
        window_strip('mullion root '+str(k),u-1.9,u+1.7,39,89,.015,post)
        window_strip('mullion relief '+str(k),u-.45,u+.8,41,87,-.0005,inner_lip)
    ledge=painted('glazing sill weather stains',(.227,.242,.189),.46,.13,.53,9)
    window_strip('inner sill seal',12,334,85,91,[.024,.024,.01,.01],near_black)
    window_strip('stepped cast-metal ledge',12,334,90,106,[.009,.009,-.039,-.039],ledge)
    pane_shape('sill oil shadow at fan end',[(207,89),(330,87),(336,105),(271,105),(236,99)],-.045,inner_lip)
    window_strip('rolled lower rim',10,336,105,109,-.051,lip)
    window_strip('yellow sill marking',13,328,106.5,109.5,-.054,ochre)
    for k,u in enumerate([18,60,106,154,202,250,293]):
        pane_shape('faded chevron',[(u,109.5),(u+8,106.5),(u+25,106.5),(u+14,109.5)],-.057,dark)
    window_strip('ivory reveal lower edge',8,337,111.5,118,[-.051,-.051,-.034,-.034],top_al)
    for u in (119,123,128):
        window_strip('sill retaining clip',u,u+1.8,89,96,-.053,bronze)
    sv=trace['roof.port_vent']
    for i in range(3):
        band('port intake',interp(*sv,i/3),interp(*sv,(i+.82)/3),1.7,level(.364),dark)
    # The same cable shoe has different projected profiles at the two corners.
    def machined_yoke(name,sections,colors):
        """Loft transverse elliptical sections of a stepped aluminium guide support."""
        vs=[];fs=[];sectors=12
        for j,(x,y,r,h,z) in enumerate(sections):
            before=np.array(sections[max(0,j-1)][:2]);after=np.array(sections[min(j+1,len(sections)-1)][:2])
            along=after-before
            across=np.array((-along[1],along[0]))/np.linalg.norm(along)
            for i in range(sectors):
                ang=i*math.tau/sectors
                q=np.array((x,y))+r*math.cos(ang)*across
                vs.append(pt(q,z-h*math.sin(ang)))
        for j in range(len(sections)-1):
            for i in range(sectors):
                ni=(i+1)%sectors
                fs.append((j*sectors+i,j*sectors+ni,(j+1)*sectors+ni,(j+1)*sectors+i))
        fs.append(tuple(range(sectors-1,-1,-1)));fs.append(tuple(range(len(vs)-sectors,len(vs))))
        me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
        ob=bpy.data.objects.new(name,me);sc.collection.objects.link(ob);ob.parent=rig
        for m in colors:me.materials.append(m)
        for i,p in enumerate(me.polygons):
            sec=i%sectors;p.material_index=0 if sec in (1,2,3,4) else 1 if sec in (0,5) else 2
            p.use_smooth=sec not in (0,5)
    cast=painted('guide machined grey',(.245,.262,.227),.47,.18,.22,21)
    flange=painted('guide warm alloy',(.455,.429,.317),.45,.20,.17,28)
    oxidised=painted('guide black alloy',(.063,.080,.074),.48,.19,.21,17)
    def section(p,r,h,off):
        return (*p,r,h,roof_d(p)+off)
    # The guide support is broad and rounded beneath the near sill. The angled
    # coupling pin at C forks toward the sleeve; the shadow is visible between
    # the castings rather than in place of them.
    path=[(521,525),(557,505),(603,471),(647,439),(691,403),(735,374),(775,346),(801,326),(828,310)]
    radii=[3,13,15,15,17,14,17,18,6]
    machined_yoke('lower guide pressure casting',[section(p,r,.075,.27) for p,r in zip(path,radii)],[cast,lip,oxidised])
    for a_,b_ in [(1,2),(3,4),(5,6)]:
        p=interp(path[a_],path[b_],.67);q=interp(path[a_],path[b_],.75)
        machined_yoke('alloy flange clamp',[section(p,15.7,.086,.245),section(q,16.2,.087,.24)],[flange,cast,oxidised])
    machined_yoke('bearing cradle C',[section(p,r,.080,.25) for p,r in
        [((750,363),5),((763,356),11),((787,330),17),((799,302),12),((823,279),8),((841,265),3)]],
        [cast,flange,oxidised])
    for p,q in [((772,351),(794,360)),((788,340),(813,349)),((802,326),(835,339)),((813,315),(842,324))]:
        machined_yoke('torque clevis',[section(p,3,.02,.226),section(interp(p,q,.25),6,.024,.213),
            section(interp(p,q,.83),5,.023,.207),section(q,3,.019,.22)],[flange,cast,oxidised])
    sheet('A casting', 'shoe.a',8.98,side);sheet('C casting', 'shoe.c',7.99,main)
    sheet('C neck web',[(708,353),(756,304),(799,258),(828,250),(853,255),(853,276),
            (792,332),(777,355),(761,368),(740,376)],7.98,side)
    for k in range(3):
        rim('shoe attachment rails',[(724+k*7,357),(770+k*7,320),(815+k*7,272)],7.90-.003*k,
            .018 if k==2 else .013,bronze if k==0 else dark)
    sheet('B casting','shoe.b',7.03,main)
    sheet('C shoe flank',[(790,344),(884,350),(945,357),(933,372),(904,386),(865,385),(835,372),(778,359)],7.90,lip)
    sheet('C bearing bed',[(769,326),(821,265),(854,253),(884,264),(880,335),(849,348)],7.82,dark)
    fan_face=trace['shoe.fan'];sheet('fan square raised surround',fan_face,7.81,main)
    mid=np.array((918.,324.))
    case=[tuple(mid+(np.array(v)-mid)*.90) for v in fan_face];sheet('fan black recess',case,7.8,black)
    innercase=[tuple(mid+(np.array(v)-mid)*.82) for v in fan_face]
    for i in range(len(fan_face)):
        j=(i+1)%len(fan_face)
        sheet('rounded fan bezel',[fan_face[i],fan_face[j],case[j],case[i]],[7.817,7.817,7.788,7.788],
              light if i in (0,1,2,6) else lip)
        sheet('recess inner wall',[case[i],case[j],innercase[j],innercase[i]],[7.788,7.788,7.798,7.798],dark)
    fanline=trace['shoe.fan_rim'];rim('fan rim perimeter',fanline,7.785,.007,light)
    ux=np.array((20.,6.)); uy=np.array((-5.,18.))
    def ellipse(fac,t):return mid+fac*(ux*math.cos(t)+uy*math.sin(t))
    for i in range(28):
        t=2*math.pi*i/28
        sheet('impeller vane',[ellipse(.51,t),ellipse(.94,t+.03),ellipse(.94,t+.085),ellipse(.5,t+.14)],7.779,light)
    oval('fan boss',mid,ux*.39,uy*.39,7.771,bronze)
    oval('fan boss highlight',mid,ux*.31,uy*.31,7.769,cast)
    # Sleeve A / C, two collars and open center. Their axes are oblique to the roof.
    def sleeve(name,first,last,r0,r1,z,metal):
        # Revolve the bearing, lip and recessed bore around its physical guide axis.
        # The positive depth slope sets the ellipse visible down the mouth.
        start=pt(first,z-.12)
        length=np.linalg.norm(np.array(last)-first)*z/focal
        end=pt(last,z-.12+length*r1/r0)
        vec=end-start
        axis=vec.normalized()
        u=axis.cross(Vector((0,0,1))).normalized()
        v=axis.cross(u).normalized()
        radius=r0*z/focal
        profile=[(.22,.67,black),(.025,.67,dark),(-.01,.78,metal),(-.01,.94,metal),(.015,1.0,light),
                 (.07,.99,metal),(.086,.90,inset),(.12,.89,metal),(.139,1.03,metal),(.24,1.04,metal),
                 (.26,.95,dark),(.34,.95,dark),(.35,1.04,lip),(.38,1.05,lip),(.41,.91,dark),
                 (.82,.94,dark),(.85,1.05,black),(.9,1.05,dark),(.93,.93,dark),(1.,.93,inset)]
        vs=[]; fs=[]; mats=[]; sides=48
        for t,rad,material in profile:
            for i in range(sides):
                phi=i*math.tau/sides
                vs.append(start+vec*t+radius*rad*(math.cos(phi)*u+math.sin(phi)*v))
            if material not in mats:mats.append(material)
        for k in range(len(profile)-1):
            for i in range(sides):
                j=(i+1)%sides
                fs.append((k*sides+i,k*sides+j,(k+1)*sides+j,(k+1)*sides+i))
        me=bpy.data.meshes.new(name+' turned sleeve');me.from_pydata(vs,[],fs);me.update()
        ob=bpy.data.objects.new(name+' turned sleeve',me);sc.collection.objects.link(ob);ob.parent=rig
        for mat in mats:me.materials.append(mat)
        for i,poly in enumerate(me.polygons):
            k=i//sides;poly.material_index=mats.index(profile[k+1][2]);poly.use_smooth=True
        for i in range(8):
            phi=i*math.tau/8;rad=radius*.87*(math.cos(phi)*u+math.sin(phi)*v)
            ob=sr.geo.tube(name+' countersunk collar screw',start+rad,start+rad-axis*.009,
                           radius*.075,10,dark);ob.parent=rig
    sleeve('A', (163,71),(244,120),20,9,8.79,bronze)
    sleeve('C', (878,267),(850,334),14.5,6.4,7.75,light)
    for n,start,end,z in [('A', (208,64),(315,78),8.76),('A knee',(247,102),(308,74),8.76),
                          ('C', (887,280),(880,336),7.73),('C knee',(880,336),(847,325),7.73)]:
        rim(n+' gold brace',[start,end],z,.014,bronze)
    # B foreground shoe is mostly outside the frame. Its wear strips emerge under the glazing.
    for k in range(3):
        rim('B shoe wear rib',[(484+k*21,564),(503+k*17,530),(527+k*18,497)],6.91,.019,bronze if k==2 else dark)
    # Small manufactured features. Their positions follow the shoulder ridges, not a global grid.
    rng=random.Random(870)
    # Flaked rim paint concentrates around the joins and small black edge catches.
    oxide=painted('shoulder joint grime',(.23,.239,.186),.71,contrast=.38)
    for i,(x,y) in enumerate([(433,381),(510,333),(579,282),(656,229),(712,190),
                             (370,119),(468,59),(511,34)]):
        p=np.array((x,y),dtype=float); dep=level(.055 if i<5 else .117)
        a0=p+[-3.2,1.1];q0=p+[2.1,-2.8]
        sheet('edge keeper', [a0,q0,q0+[2.6,3.7],a0+[2.3,3.2]],dep,dark)
        band('keeper steel lip',a0+[-.4,.4],q0+[-.4,.3],.63,
             level(.053 if i<5 else .114),light)
        for j in range(12):
            xy=p+np.array([rng.gauss(1.1,4.8),rng.gauss(1.8,2.1)])
            radius=rng.uniform(.35,1.35)
            oval('chipped rim paint',xy,(radius,-.65*radius),(.19*radius,.37*radius),
                 level(.052 if i<5 else .111),oxide,6)
    for p,q in [((465,371),(475,385)),((669,221),(676,231)),((277,113),(281,121))]:
        band('pressed shoulder join',np.array(p),np.array(q),.47,level(.047),oxide)
    for u,v,n,z in [((315,147),(535,10),24,.182),((444,368),(686,195),27,.081),((623,14),(740,149),20,.183)]:
        for k in range(n):
            p=np.array(interp(u,v,rng.random()))+np.array([rng.uniform(-3,3),rng.uniform(-3,3)])
            s=rng.uniform(.45,1.55)
            oval('shell wear fleck',p,np.array((s,.2*s)),np.array((-.1*s,.53*s)),level(z),inset,6)
    for x,y in ((266,119),(300,132),(765,234),(752,216),(434,385),(721,189),(765,151),(271,293),(334,409)):
        oval('retainer seat',np.array((x,y)),(2.1,1.0),(-.5,2),level(.063 if x>650 or y>370 else .17),lip,12)
        oval('retainer',np.array((x,y)),(1.05,.4),(-.25,.8),level(.059 if x>650 or y>370 else .165),dark,8)
    # Screen-oriented stencils are mesh letters placed on the physical shell planes.
    def stencil_label(text,h,centre,deg,depth,mat):
        ob=sr.geo.label(text,h,loc=(0,0,0),mat=mat,font='C:/Windows/Fonts/bahnschrift.ttf',extrude=.0001)
        ob.parent=rig; ob.rotation_euler.z=math.radians(deg); ob.location=pt(centre,depth(centre) if callable(depth) else depth)
    for label,h,x,y,ang,z,mat in [('UEG',.052,255,221,-59,.33,dark),('02',.086,381,454,-62,.335,black),
                                  ('28',.056,458,395,-64,.064,inset),('D2',.035,765,236,38,.047,inset)]:
        stencil_label(label,h,(x,y),ang,level(z),mat)
    stencil_label('SEV  /  EXTERIOR ACCESS',.019,(596,296),36,level(.043),oxide)
    stencil_label('02',.047,(901,374),-14,7.875,dark)
    # Anchors are welded to the corresponding design features in the car mount.
    def anchor_depth(name,p):
        if name.endswith('fan_hub'): return 7.769
        if name.endswith('guide_a'): return 8.758
        if 'window' in name:return gl_d(p)-.012
        if 'chine' in name:return roof_d(p)+.4
        return roof_d(p)
    for name,p in data['anchors'].items():
        anchor=bpy.data.objects.new('anchor:'+name,None);sc.collection.objects.link(anchor)
        anchor.parent=rig;anchor.location=pt(p,anchor_depth(name,p));anchor.empty_display_size=.04
    # Apply per-frame measured roof drift to the camera-relative mount. Most of the
    # movement is subpixel; its 8-unit optical-depth approximation affects near/far points by <1 px.
    for f,aff in data['poses'].items():
        m=np.array(aff);p=m@np.array([640,282,1])
        s=float(np.linalg.norm(m[:,0]))
        rig.location=((p[0]-640)*PAD_DEPTH/focal,(282-p[1])*PAD_DEPTH/focal,0)
        rig.rotation_euler.z=-math.atan2(m[1,0],m[0,0]);rig.scale=(s,s,1)
        for prop in ('location','rotation_euler','scale'):rig.keyframe_insert(prop,frame=int(f))
    for curve in rig.animation_data.action.fcurves:
        for k in curve.keyframe_points:k.interpolation='LINEAR'
    sc.frame_set(sc.frame_start)
    return rig



