"""Editable native Blender geometry; dimensions in the model's mm coordinates."""
import math
import bpy
import bmesh
from mathutils import Vector

MATS={}

def linear(c):
    return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4

def material(name,hexcolor,metal=0,rough=.28,coat=0,texture=0):
    color=tuple(linear(int(hexcolor[i:i+2],16)/255) for i in (0,2,4))
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*color,1)
    m.use_nodes=True
    n=m.node_tree.nodes
    bs=n.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Coat Weight'].default_value=coat
    bs.inputs['Coat Roughness'].default_value=.12
    if texture:
        noise=n.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value=180
        noise.inputs['Detail'].default_value=2
        bump=n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=texture
        bump.inputs['Distance'].default_value=.008
        m.node_tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
        m.node_tree.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    MATS[name]=m
    return m

def materials():
    material('scarlet','CA071D',rough=.22,coat=.30)
    material('red_recess','720711',rough=.3)
    material('black_plastic','171A1E',rough=.25,coat=.15)
    material('black_recess','090B0E',rough=.38)
    material('gunmetal','727980',metal=.08,rough=.34,texture=.055)
    material('silver_paint','C5CDD0',metal=.88,rough=.23,texture=.045)
    material('face_silver','CFD1D2',metal=.74,rough=.29,texture=.028)
    material('gray_plastic','AFB5B9',metal=.025,rough=.29)
    material('white_paint','E4E5E1',rough=.31)
    material('blue_trim','0757AE',metal=.22,rough=.25)
    material('visor','1A1C24',metal=.28,rough=.16,coat=.3)
    smoked=material('smoke_glass','D7DADC',metal=0,rough=.12)
    bs=smoked.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Transmission Weight'].default_value=1.0;bs.inputs['IOR'].default_value=1.49
    bs.inputs['Specular IOR Level'].default_value=.28
    absorb=smoked.node_tree.nodes.new('ShaderNodeVolumeAbsorption')
    absorb.inputs['Color'].default_value=(.22,.25,.28,1);absorb.inputs['Density'].default_value=120
    smoked.node_tree.links.new(absorb.outputs['Volume'],smoked.node_tree.nodes.get('Material Output').inputs['Volume'])
    material('eyes','C99422',metal=.32,rough=.25)
    material('screw','292C31',metal=.6,rough=.32)
    material('rubber','191A1C',rough=.62)

def empty(name,parent=None,location=(0,0,0)):
    obj=bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(obj)
    obj.empty_display_type='PLAIN_AXES'; obj.empty_display_size=4
    obj.parent=parent;obj.location=location
    return obj

def finish(obj,name,mat,parent,bevel=0,smooth=False):
    obj.name=name;obj.parent=parent
    if isinstance(mat,str):mat=MATS[mat]
    if mat:obj.data.materials.append(mat)
    if smooth:
        for p in obj.data.polygons:p.use_smooth=True
    if bevel:
        mod=obj.modifiers.new('moulded edge radius','BEVEL')
        mod.width=bevel;mod.segments=3;mod.limit_method='ANGLE'
    if obj.type=='MESH' and not smooth:
        mod=obj.modifiers.new('weighted mould normals','WEIGHTED_NORMAL')
        mod.keep_sharp=True;mod.weight=40
    return obj

def mesh(name,verts,faces,mat,parent=None,bevel=0,smooth=False):
    data=bpy.data.meshes.new(name+'_mesh');data.from_pydata(verts,[],faces);data.update()
    bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(data);bm.free()
    obj=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(obj)
    return finish(obj,name,mat,parent,bevel,smooth)

def box(name,center,size,mat,parent=None,bevel=.25):
    dx,dy,dz=[v/2 for v in size]
    v=[(x,y,z) for z in (-dz,dz) for y in (-dy,dy) for x in (-dx,dx)]
    f=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)]
    obj=mesh(name,v,f,mat,parent,bevel);obj.location=center
    return obj

def cylinder(name,center,radius,depth,mat,parent=None,axis=(0,0,1),segments=48,bevel=.12):
    v=[]
    for z in (-depth/2,depth/2):
        v.extend((radius*math.cos(2*math.pi*i/segments),radius*math.sin(2*math.pi*i/segments),z) for i in range(segments))
    f=[tuple(reversed(range(segments))),tuple(range(segments,segments*2))]
    f.extend((i,(i+1)%segments,(i+1)%segments+segments,i+segments) for i in range(segments))
    o=mesh(name,v,f,mat,parent,bevel)
    for p in o.data.polygons[2:]:p.use_smooth=True
    o.location=center;o.rotation_mode='QUATERNION';o.rotation_quaternion=Vector((0,0,1)).rotation_difference(Vector(axis))
    return o

def ring(name,center,outer,inner,depth,mat,parent=None,axis=(0,0,1),n=48):
    v=[]
    for z,r in [(-depth/2,outer),(depth/2,outer),(-depth/2,inner),(depth/2,inner)]:
        v.extend((r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n),z) for i in range(n))
    f=[]
    for i in range(n):
        j=(i+1)%n
        f.extend([(i,j,n+j,n+i),(2*n+j,2*n+i,3*n+i,3*n+j),(i,2*n+i,2*n+j,j),(n+i,n+j,3*n+j,3*n+i)])
    o=mesh(name,v,f,mat,parent,.06)
    for i,p in enumerate(o.data.polygons):p.use_smooth=i%4<2
    o.location=center;o.rotation_mode='QUATERNION';o.rotation_quaternion=Vector((0,0,1)).rotation_difference(Vector(axis))
    return o

def profile(name,points,lo,hi,mat,parent=None,plane='XZ',bevel=.15):
    # A closed polygon extruded normal to the selected plane.
    def point(p,d):
        if plane=='XZ':return(p[0],d,p[1])
        if plane=='XY':return(p[0],p[1],d)
        return(d,p[0],p[1])
    n=len(points);v=[point(p,d) for d in (lo,hi) for p in points]
    f=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    f.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    return mesh(name,v,f,mat,parent,bevel)

def sweep_rings(name,rings,mat,parent=None,closed_ends=True,smooth=True):
    count=len(rings[0]);v=[p for r in rings for p in r];f=[]
    for j in range(len(rings)-1):
        for i in range(count):f.append((j*count+i,j*count+(i+1)%count,(j+1)*count+(i+1)%count,(j+1)*count+i))
    if closed_ends:f.extend([tuple(reversed(range(count))),tuple(range((len(rings)-1)*count,len(rings)*count))])
    return mesh(name,v,f,mat,parent,0,smooth)

def pipe(name,points,radius,mat,parent=None,cyclic=False,smooth=False):
    data=bpy.data.curves.new(name+'_curve','CURVE');data.dimensions='3D';data.resolution_u=12
    data.bevel_depth=radius;data.bevel_resolution=3;data.resolution_u=8;data.use_fill_caps=True
    sp=data.splines.new('BEZIER' if smooth else 'POLY')
    if smooth:
        sp.bezier_points.add(len(points)-1)
        for p,co in zip(sp.bezier_points,points):p.co=co;p.handle_left_type='AUTO';p.handle_right_type='AUTO'
    else:
        sp.points.add(len(points)-1)
        for p,co in zip(sp.points,points):p.co=(*co,1)
    sp.use_cyclic_u=cyclic
    o=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(o)
    o.parent=parent;data.materials.append(MATS[mat]);return o

def rounded_path(points,r=.8,steps=5):
    pts=[Vector(p) for p in points]
    out=[tuple(pts[0])]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        d=min(r,(b-a).length*.4,(c-b).length*.4)
        p=b+(a-b).normalized()*d;q=b+(c-b).normalized()*d
        for j in range(steps+1):
            t=j/steps;out.append(tuple((1-t)**2*p+2*(1-t)*t*b+t*t*q))
    out.append(tuple(pts[-1]));return out

def line(name,points,r,mat,parent=None,corner=.8):
    return pipe(name,rounded_path(points,corner),r,mat,parent)

def bolt(name,x,y,z,mat,parent=None,r=.55):
    return cylinder(name,(x,y,z),r,.42,mat,parent,axis=(0,1,0),segments=16,bevel=.05)

def boolean_cut(target,cutter):
    bpy.context.view_layer.objects.active=cutter;cutter.select_set(True)
    if cutter.type!='MESH':bpy.ops.object.convert(target='MESH');cutter=bpy.context.object
    cutter.select_set(False);target.select_set(True);bpy.context.view_layer.objects.active=target
    for prior in list(target.modifiers):
        bpy.ops.object.modifier_apply(modifier=prior.name)
    m=target.modifiers.new('engraved recess','BOOLEAN');m.operation='DIFFERENCE';m.solver='EXACT';m.object=cutter
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter,do_unlink=True);target.select_set(False)

def side_hatch(name,x,z,w,h,y,mat,parent):
    side=1 if y>0 else -1
    box(name+' inset',(x,y,z),(w,.35,h),'black_recess',parent,.14)
    box(name+' lower face',(x,y+side*.12,z),(w-.7,.3,h-.7),mat,parent,.16)
    p=[(x-w/2,y+side*.4,z-h/2),(x+w/2,y+side*.4,z-h/2),(x+w/2,y+side*.4,z+h/2),(x-w/2,y+side*.4,z+h/2),(x-w/2,y+side*.4,z-h/2)]
    line(name+' rim',p,.18,mat,parent,.45)
