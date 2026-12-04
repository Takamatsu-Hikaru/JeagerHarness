"""Lay three steel strands about a carrier. Their pitch controls both relief and the glint."""
import math
import bpy

def material(name,body,glint):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Metallic'].default_value=.52
    bs.inputs['Roughness'].default_value=.31
    uv=nt.nodes.new("ShaderNodeTexCoord")
    ax=nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs["UV"],ax.inputs[0])
    def mathnode(mode,a,b=0):
        node=nt.nodes.new("ShaderNodeMath");node.operation=mode
        for socket,val in zip(node.inputs,(a,b)):
            if isinstance(val,(float,int)): socket.default_value=val
            else: nt.links.new(val,socket)
        return node.outputs[0]
    phase=mathnode('ADD',mathnode('MULTIPLY',ax.outputs['X'],3),ax.outputs['Y'])
    strand=mathnode('COSINE',mathnode('MULTIPLY',phase,math.tau))
    ridges=mathnode('MULTIPLY_ADD',strand,.5)
    ridges.node.inputs[2].default_value=.5
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(*body,1);ramp.color_ramp.elements[0].position=.14
    ramp.color_ramp.elements[1].color=(*glint,1);ramp.color_ramp.elements[1].position=.8
    ramp.color_ramp.elements[0].color=tuple(body[i]*.65+glint[i]*.35 for i in range(3))+(1,)
    nt.links.new(ridges,ramp.inputs[0]);nt.links.new(ramp.outputs[0],bs.inputs['Base Color'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.24;bump.inputs['Distance'].default_value=.15
    nt.links.new(ridges,bump.inputs['Height']);nt.links.new(bump.outputs[0],bs.inputs['Normal'])
    # Cool grazing reflection on the skyward side of the steel, visible in the dark.
    layer=nt.nodes.new('ShaderNodeLayerWeight')
    edge=mathnode('POWER',layer.outputs['Facing'],3)
    nt.links.new(mathnode('MULTIPLY',edge,.11),bs.inputs['Emission Strength'])
    bs.inputs['Emission Color'].default_value=(.24,.32,.36,1)
    return mat

def set_pitch(obj,radius,height):
    """Map circumference to U, strand turns to V. The join preserves the independent maps."""
    mesh=obj.data
    uv=mesh.uv_layers.active or mesh.uv_layers.new()
    for poly in mesh.polygons:
        corners=[mesh.vertices[mesh.loops[i].vertex_index].co for i in poly.loop_indices]
        angles=[(math.atan2(p.y,p.x)/math.tau)%1 for p in corners]
        seam=max(angles)-min(angles)>.5
        for idx,u,pt in zip(poly.loop_indices,angles,corners):
            uv.data[idx].uv=(u+(1 if seam and u<.5 else 0),pt.z/max(radius*1.75,1))

