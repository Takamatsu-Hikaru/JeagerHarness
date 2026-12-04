"""Visible shell folds and fittings of the near upper hull, in solved shot coordinates."""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import sr


def enamel(name,rgb):
    """Broad variations from the salt film on a single pressed-metal panel."""
    material=bpy.data.materials.new(name)
    material.use_nodes=True
    nodes=material.node_tree.nodes
    link=material.node_tree.links.new
    surface=nodes.get("Principled BSDF")
    surface.inputs["Roughness"].default_value=.67
    noise=nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value=.24
    noise.inputs["Detail"].default_value=3.0
    link(nodes.new("ShaderNodeNewGeometry").outputs["Position"],noise.inputs["Vector"])
    tint=nodes.new("ShaderNodeValToRGB")
    for elem, scale in zip(tint.color_ramp.elements,(.82,1.12)):
        elem.color=tuple(v*scale for v in rgb)+(1,)
    link(noise.outputs["Fac"],tint.inputs[0])
    link(tint.outputs[0],surface.inputs["Base Color"])
    return material


def build(cam, frame, survey, car):
    tracked = survey["points"]
    source = {n[2:]: Vector(v) for n,v in tracked.items() if n.startswith("F.")}
    eye = cam.matrix_world.translation.copy()
    for obj in car.children:
        name = obj.name.split(".00")[0]
        if (name.startswith(("hull_shoulder","shoulder_vents","upper_band_mark","roof_skylight"))
                or name == "hull_upper"):
            obj.hide_render = True
    mats = {
        "face":enamel("Fairing salt washed paint",(.141,.147,.131)),
        "cap":enamel("Fairing sunward enamel",(.55,.51,.30)),
        "side":sr.mat.paint("Fairing end chamfer",(.22,.26,.24),rough=.65,wear=.39),
        "shade":sr.mat.paint("Fairing recessed panel",(.12,.15,.14),rough=.77,wear=.38),
        "vent":sr.mat.paint("Fairing louvre",(.048,.052,.045),rough=.78),
    }

    def screen(uv,d):
        return sr.proj.unproject(cam,frame,uv,d)

    def facet(name, verts, mat):
        vertices = [source[v] if isinstance(v,str) else v for v in verts]
        face = list(range(len(vertices)))
        if (vertices[1]-vertices[0]).cross(vertices[2]-vertices[0]).dot(eye-vertices[0]) < 0:
            face.reverse()
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices,[],[face])
        mesh.materials.append(mats[mat])
        mesh.update()
        obj = bpy.data.objects.new(name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj

    # Long straight metal folds keep their near returns on the same wall plane.
    # The left end crest loses its tracked corner in the sleeve shadow at 255.
    source["left_top"] = screen((429,392),100.2)
    source["right_top"] = screen((727,403),92.3)
    source["fl"],source["fr"] = screen((484,415),98.8),screen((659,426),93.0)
    source["bl"],source["br"] = Vector(tracked["car.pad_bl"]),Vector(tracked["car.pad_br"])
    source["side_l"] = screen((405,407),104)
    source["side_r"] = screen((745,392),99)
    front = facet("SEV recessed U fairing",
        ["left_top","left_inner","notch_l","notch_r","right_inner","right_top","right_bottom","left_bottom"],"face")
    facet("Upper west end bevel",["side_l","left_top","left_bottom","end_l"],"side")
    facet("Upper east end bevel",["right_top","side_r","face_r","end_r","right_bottom"],"side")
    facet("West sunward shoulder",["left_inner","left_top","side_l","outer_l","bl"],"cap")
    facet("East sunward shoulder",["right_inner","br","outer_r","step_r","rearvent_r","right_top"],"cap")
    facet("East deep return",["outer_r","side_r","rearvent_r","step_r"],"shade")
    facet("Pad forward shelf",["notch_l","fl","fr","notch_r"],"cap")
    facet("West forward return",["left_inner","fl","notch_l"],"side")
    facet("East forward return",["right_inner","notch_r","fr"],"side")
    # Rectangular slot pairs interrupt the bright cap, not the front face.
    for i, (x,y,w,h,d) in enumerate([(437,391,29,4,98),(680,400,30,4,92),
                                     (542,421,23,3,95),(570,422,23,3,94.5)]):
        facet("Top inset %s"%i,[screen((x,y),d),screen((x+w,y+1),d),screen((x+w-1,y+h+1),d),
                                 screen((x-1,y+h),d)],"vent")

    # Project real mesh glyphs onto the measured multi-facet fairing.
    bvh=BVHTree.FromPolygons([v.co for v in front.data.vertices],
                              [list(p.vertices) for p in front.data.polygons])
    projection = cam.matrix_world.copy()
    focal = cam.data.lens*1280/36
    for text, (u,v), (w,h) in [("UEG",(441,434),(25,8)),("02",(661,447),(20,11))]:
        glyph=sr.geo.label(text,1,(0,0,0),(0,0,0),mats["vent"],font=r"C:\Windows\Fonts\arialbd.ttf",extrude=.001)
        coords=np.array([vertex.co[:] for vertex in glyph.data.vertices])
        uv=(coords[:,:2]-coords[:,:2].min(axis=0))/np.ptp(coords[:,:2],axis=0)
        for vertex, (s,t) in zip(glyph.data.vertices,uv):
            x,y = u+w*s+h*.18*t, v+h*(1-t)+w*.052*s
            ray=(projection.to_3x3() @ Vector(((x-640)/focal,(282-y)/focal,-1))).normalized()
            hit=bvh.ray_cast(eye,ray)[0]
            if hit is not None:
                vertex.co=hit-ray*.025
        glyph.location=(0,0,0)
        glyph.data.update()


def rear_cradles(guides):
    """Longitudinal castings visible beneath the two rear cable receivers."""
    body=enamel("Guide cradle castings",(.075,.089,.076))
    edge=enamel("Guide cradle flange",(.155,.157,.127))
    for rear, near in [("D","A"),("C","B")]:
        base = guides[rear].matrix_world.translation - Vector((0,0,5.7))
        near_foot = guides[near].matrix_world.translation-Vector((0,0,4.8))
        for dx in (-.9,.9):
            side=Vector((dx,0,0))
            sr.geo.tube(rear+" rear cradle",base+side,near_foot+side,1.15,verts=12,mat=body)
            sr.geo.tube(rear+" cradle flange",base+side+Vector((0,0,1.7)),near_foot+side,
                        .35,verts=12,mat=edge)
        if rear=="D":
            for j in range(4):
                pos=base.lerp(near_foot,(j+.3)/4)
                sr.geo.tube("Rear cradle cross tie",pos-Vector((1.6,0,0)),pos+Vector((1.6,0,0)),
                            .54,verts=12,mat=edge)
