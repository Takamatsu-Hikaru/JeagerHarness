"""Layer panel-scale abraded paint over the existing hull and machinery materials."""
import bpy
import bmesh
import random


def edge_finishes():
    """Rubbed chamfers along a few short, exposed stretches of the built plate edges."""
    surfaces = []
    for name, brightness in (("bare steel",.26),("polished silver",.95),("sun glint",2.45)):
        mat = bpy.data.materials.new("Bright edge / "+name)
        mat.use_nodes = True
        bs = mat.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value=(.67,.70,.65,1)
        bs.inputs["Metallic"].default_value=.55
        bs.inputs["Roughness"].default_value=.28
        bs.inputs["Emission Color"].default_value=(.90,.99,.93,1)
        bs.inputs["Emission Strength"].default_value=brightness
        surfaces.append(mat)
    for o in list(bpy.context.scene.objects):
        if o.type!="MESH" or not o.data.materials:
            continue
        plate = o.data.materials[0].name
        ring = o.name.startswith(("Outer segmented","Inner transfer"))
        if not plate.startswith(("spine/","spine gallery")):
            continue
        if o.name.startswith(("Spine return","Notched","Foredeck","Underdeck beams")):
            continue
        kit = plate.startswith("spine gallery")
        # The ring/axis meshes use one local unit per traced pixel. The late
        # structures are written directly in world units.
        unit = 1. if kit else .019
        rng = random.Random(o.name+"/contact")
        bm = bmesh.new()
        bm.from_mesh(o.data)
        base = len(o.data.materials)
        for m in surfaces: o.data.materials.append(m)
        seen = set()
        for face in list(bm.faces):
            mid=face.calc_center_median()
            normal=face.normal
            # The port arc reflects the neighboring sunlit roof. The
            # highlight breaks at each change in the slope of the coaming.
            if ring and normal.z>.42 and face.material_index==8:
                score=max(0,(-mid.x-150)/445)
                if mid.x>435 and mid.y>10:
                    score=.7
                if rng.random()<score*.70:
                    face.material_index=base+rng.choices((0,1,2),weights=(.29,.47,.24))[0]
            if face.calc_area()<2.5*unit**2:
                continue
            weight=.105
            if ring:
                weight=.045+.34*(abs(mid.x)/620)**4
                if normal.z < .4: weight*=.40
            elif o.name.startswith("Stack") and abs(mid.x)>220:
                weight=.28
            elif o.name.startswith("Opening"):
                weight=.23
            elif not kit:
                weight=.043
            if rng.random()>=weight:
                continue
            edge=rng.choice(list(face.edges))
            if edge in seen or edge.calc_length()<3.5*unit: continue
            seen.add(edge)
            a,b=[v.co.copy() for v in edge.verts]
            line=b-a
            n=line.normalized()
            inward=(mid-a)-n*(mid-a).dot(n)
            if inward.length < .45*unit: continue
            thickness=min(inward.length*.37,unit*rng.uniform(.85,2.85))
            inward.normalize()
            t=rng.uniform(.03,.40)
            tail=min(.95,t+rng.uniform(.18,.98))
            offset=normal*unit*.21
            pa,pb=a+t*line+offset,a+tail*line+offset
            indices=(pa,pb,pb+inward*thickness*.56,pa+inward*thickness)
            strip=bm.faces.new([bm.verts.new(v) for v in indices])
            strip.material_index=base+rng.choices((0,1,2),weights=(.68,.25,.07))[0]
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()


def apply():
    for mat in bpy.data.materials:
        if not (mat.name.startswith("spine/") or mat.name.startswith("spine gallery")):
            continue
        if not mat.use_nodes:
            continue
        nt = mat.node_tree
        bs = next((n for n in nt.nodes if n.type=="BSDF_PRINCIPLED"), None)
        if bs is None:
            continue
        base = bs.inputs["Base Color"]
        previous = base.links[0].from_socket if base.is_linked else None
        if not previous:
            value = tuple(base.default_value)
        links = nt.links
        coord = nt.nodes.new("ShaderNodeTexCoord")
        scale = nt.nodes.new("ShaderNodeVectorMath")
        scale.operation = "MULTIPLY"
        scale.inputs[1].default_value = (26,29,54)
        links.new(coord.outputs["Generated"],scale.inputs[0])
        grain = nt.nodes.new("ShaderNodeTexNoise")
        grain.inputs["Scale"].default_value = 1.35
        grain.inputs["Detail"].default_value = 3.3
        grain.inputs["Roughness"].default_value = .64
        links.new(scale.outputs[0],grain.inputs[0])
        shade = nt.nodes.new("ShaderNodeValToRGB")
        ramp = shade.color_ramp
        for pos,level in ((.22,.24),(.39,.50),(.54,.88),(.69,1.0)):
            stop = ramp.elements.new(pos)
            stop.color = (level,level,level,1)
        ramp.elements[0].color=(.18,.18,.18,1)
        links.new(grain.outputs["Fac"],shade.inputs[0])
        mix = nt.nodes.new("ShaderNodeMixRGB")
        mix.blend_type="MULTIPLY"
        mix.inputs[0].default_value = .84
        if previous:
            links.new(previous,mix.inputs[1])
        else:
            mix.inputs[1].default_value=value
        links.new(shade.outputs[0],mix.inputs[2])
        links.new(mix.outputs[0],base)
        rough = bs.inputs["Roughness"]
        if not rough.is_linked:
            remap = nt.nodes.new("ShaderNodeMapRange")
            remap.inputs["To Min"].default_value = max(.12,rough.default_value-.29)
            remap.inputs["To Max"].default_value = min(.92,rough.default_value+.20)
            links.new(grain.outputs["Fac"],remap.inputs["Value"])
            links.new(remap.outputs[0],rough)
