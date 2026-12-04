"""Build the distant fluted guide and crosshead for the approach to SEV-01."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import bpy
import math

sr.scene.reset()
g = sr.geo
dark = sr.mat.paint("shaft_jacket_green_black", (.010, .018, .017), rough=.31, wear=.23)
rib = sr.mat.paint("shaft_flute_satin", (.030, .046, .044), rough=.25, wear=.18)
rib_edge = sr.mat.paint("shaft_flute_grazing_edge", (.061, .079, .072), rough=.26, wear=.19)
metal = sr.mat.hull_grey("shaft_cast_iron", value=.083, wear=.68)
cheek = sr.mat.hull_grey("shaft_shoe_wear", value=.19, wear=.71)
inner = sr.mat.paint("shaft_recess", (.015,.019,.017), rough=.68, wear=.5)
rod = sr.mat.paint("shaft_guide_steel", (.21,.23,.22), rough=.23, wear=.12)
amber = sr.mat.emit("shaft_warm_pin", (1,.38,.14), 3.3)

# Dark structural paint catches broad grazing reflections in the narrow grooves; the bare upper
# castings retain their independent specular response.
for m,reflectance in [(dark,.10),(rib,.15),(rib_edge,.27)]:
    nodes=m.node_tree.nodes; link=m.node_tree.links.new
    bs=next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
    surface=next(n for n in nodes if n.type=="OUTPUT_MATERIAL").inputs["Surface"]
    mix=nodes.new("ShaderNodeMixShader");mix.inputs[0].default_value=reflectance
    black=nodes.new("ShaderNodeBsdfDiffuse");black.inputs["Color"].default_value=(.002,.004,.0035,1)
    link(black.outputs[0],mix.inputs[1]);link(bs.outputs[0],mix.inputs[2]);link(mix.outputs[0],surface)

def jacket():
    profiles = [(-172, .98), (-18.5, 1), (-17.7,1.01), (-15.8,.91)]
    vertices=[]; faces=[]; ids=[]
    for z, scale in profiles:
        for i in range(48*4):
            a=math.tau*i/(48*4)
            # Extruded shoulders face sideways into the key, against a darker central web.
            relief=.35+.65*(.5+.5*math.cos(5*a-.3))**2
            rr=(1-relief*(0, .007, .030, .027)[i%4]) * (1+.035*math.cos(5*a))
            vertices.append((25.4*math.cos(a)*rr*scale,14.5+22*math.sin(a)*rr*scale,z))
    for k in range(len(profiles)-1):
        for i in range(192):
            j=(i+1)%192
            faces.append((192*k+i,192*k+j,192*(k+1)+j,192*(k+1)+i))
            edge_zone=(i//4)%13 in (0,1,8)
            ids.append((1 if edge_zone else 0,2 if edge_zone and i//4%2 else 0,0,1 if edge_zone else 0)[i%4])
    mesh=bpy.data.meshes.new("fluted jacket"); mesh.from_pydata(vertices,[],faces)
    ob=bpy.data.objects.new("longitudinal_flutes",mesh); bpy.context.scene.collection.objects.link(ob)
    for m in [dark,rib,rib_edge]: mesh.materials.append(m)
    for poly,idx in zip(mesh.polygons,ids): poly.material_index=idx
    return ob

def faceted(name, profile, z0,z1,material):
    n=len(profile); vs=[(x,y,z) for z in [z0,z1] for x,y in profile]
    fs=[tuple(range(n-1,-1,-1)),tuple(range(n,n*2))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.materials.append(material)
    ob=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(ob);return ob

def crosshead():
    profile=[(-27,-1),(-21,-8),(20,-8),(27,-2),(27,31),(21,37),(-20,37),(-27,31)]
    obs=[faceted("collar casting",profile,-6.5,-.5,metal),
         faceted("lower recessed casting",[(x*.94,(y-14.5)*.95+14.5) for x,y in profile],-8.1,-6.5,inner),
         sr.kit.panel_roof((37,26),8,4,seed=74,name="collar top panels",loc=(0,14.5,-.25))]
    for y,sgn in [(-8,-1),(37,1)]:
        for i in range(9):
            x=-18+i*4.5
            obs.append(g.box("inspection fascia",(4.32,.68,4.85),(x,y+sgn*.2,-3.3),bevel=.14,mat=metal))
            if i%2==0: obs.append(g.box("fascia vent",(.55,.19,1.6),(x+1.1,y+sgn*.63,-3.9),mat=inner))
        obs.append(g.box("sill",(41.0,.95,.42),(0,y+sgn*.35,-5.9),mat=rib))
    for sx in (-1,1):
        for sy in (0,29):
            obs.append(g.box("chamfered_end",(5.6,6.8,6.25),(sx*23.5,sy,-3.3),rot=(0,0,sx*(18 if sy==0 else -18)),bevel=.85,mat=cheek))
    bpy.context.view_layer.update()
    return g.join(obs,"chamfered_crosshead")

def guide_shoes():
    obs=[]
    for sx in (-1,1):
        for y in (0,29):
            x=18*sx
            obs.extend([g.cyl("guide boss",1.9,1.5,(x,y,-.75),verts=12,mat=cheek),
                        g.cyl("seal",1.5,.37,(x,y,.12),verts=16,mat=inner),
                        g.cyl("rod",.55,45,(x,y,22.5),verts=16,mat=rod),
                        g.cyl("runner",.9,168,(sx*21.6,y,-89.5),verts=12,mat=rib),
                        g.box("lamp fairing",(2.5,1.8,2.4),(sx*23,y-2,-6.4),bevel=.4,mat=inner),
                        g.box("warm pin",(.85,.56,.74),(sx*23,y-3.0,-6.4),mat=amber)])
            obs.append(g.tube("shoe foot",(sx*24,y,-4),(sx*21.8,y,-10.2),1.6,verts=6,mat=metal))
    for sx in (-1,1):
        for y in (1,28):
            x=sx*22
            obs += [g.box("lower bearing casting",(6.1,8,7.1),(x,y,-12.3),bevel=.85,mat=cheek),
                    g.box("bearing inset jaw",(2.9,.5,4.5),(x,y-4.1,-12.1),bevel=.32,mat=metal),
                    g.box("bright outer jaw",(.38,6.8,5.5),(x+sx*3.15,y,-12.0),bevel=.12,mat=rod)]
            for dx in (-1.1,1.1):
                obs.append(g.cyl("service bolt",.27,.27,(x+dx,y-4.42,-11.8),rot=(90,0,0),verts=6,mat=rod))
    obs.append(g.box("lower bearing beam",(42,2.4,2.1),(0,1,-15.3),bevel=.45,mat=dark))
    bpy.context.view_layer.update()
    return g.join(obs,"guide_shoes_and_runners")

def handrail():
    obs=[sr.kit.hull_block((10,4.0,1.5),seed=33,plating=True,markings=False,dirty=True,name="inspection bridge",loc=(0,13.8,10.1)),
         sr.kit.railing([(-5,15.6,10.8),(5,15.6,10.8)],height=1.1,name="bridge guard")]
    for x in (-3.3,3.3):
        obs.append(g.cyl("hanger",.115,42,(x,13.5,23.5),verts=8,mat=rod))
    bpy.context.view_layer.update()
    return g.join(obs,"upper_inspection_bridge")

parts=[jacket(),crosshead(),guide_shoes(),handrail()]
sr.asset.save(g.collection("l4_shaft",parts),"l4_shaft")
