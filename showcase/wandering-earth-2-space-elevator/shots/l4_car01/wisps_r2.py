"""Ribbon of vapour separating from each guide fairing; modelled in car-local metres."""
import math
import bpy


def material():
    mat = bpy.data.materials.new("Wisps shedding off guide fairings")
    mat.use_nodes = True
    mat.surface_render_method = 'BLENDED'
    n, link = mat.node_tree.nodes, mat.node_tree.links.new
    uv = n.new('ShaderNodeTexCoord').outputs['UV']
    split = n.new('ShaderNodeSeparateXYZ')
    link(uv, split.inputs[0])
    def math_node(op, a, b):
        node = n.new('ShaderNodeMath')
        node.operation = op
        for i,v in enumerate((a,b)):
            if hasattr(v,'is_output'):
                link(v,node.inputs[i])
            else:
                node.inputs[i].default_value = v
        return node.outputs[0]
    cross = math_node('SINE', math_node('MULTIPLY', split.outputs['X'], math.pi), 0)
    cross = math_node('POWER',cross,2.15)
    start = math_node('MINIMUM', 1, math_node('MULTIPLY',split.outputs['Y'],26))
    fade = math_node('POWER', math_node('SUBTRACT',1,split.outputs['Y']),1.35)
    mapping = n.new('ShaderNodeMapping')
    link(uv,mapping.inputs['Vector'])
    mapping.inputs['Scale'].default_value = (5.,2.,1.)
    mapping.inputs['Location'].driver_add('default_value',1).driver.expression='-0.035*(frame-2190)'
    noise = n.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 2.9
    noise.inputs['Roughness'].default_value = .62
    link(mapping.outputs[0],noise.inputs[0])
    opacity = math_node('MULTIPLY',math_node('MULTIPLY',cross,start),fade)
    opacity = math_node('MULTIPLY',opacity,math_node('POWER',noise.outputs[0],1.25))
    gain=n.new('ShaderNodeValue').outputs[0]
    for f, value in [(2130,0),(2199,0),(2204,.18),(2252,.25),(2265,.62),(2277,.21),(2290,.95),(2309,.72)]:
        gain.default_value=value
        gain.keyframe_insert("default_value", frame=f)
    opacity = math_node('MULTIPLY',opacity,gain)
    emi=n.new('ShaderNodeEmission')
    emi.inputs['Color'].default_value=(.087,.139,.122,1)
    blend = n.new('ShaderNodeMixShader')
    link(opacity,blend.inputs[0])
    link(n.new('ShaderNodeBsdfTransparent').outputs[0],blend.inputs[1])
    link(emi.outputs[0],blend.inputs[2])
    link(blend.outputs[0],n['Material Output'].inputs['Surface'])
    return mat


def build(root):
    mat = material()
    for sx,sy in [(1,1),(-1,1),(1,-1),(-1,-1)]:
        verts,faces,uvs=[],[],[]
        for j in range(25):
            t = j / 24.
            # Flow turns out over a rounded lip, then falls almost vertically.
            x = sx*(41.7+8.1*(1-math.exp(-t*13))+2.5*t)
            z = 10.4-82*t**1.48
            width=1.34 + 7.3*(1-math.exp(-t*7))
            for i in range(6):
                q=i/5.
                verts.append((x+sx*(q-.5)*width,sy*(13.0+(q-.5)*4.4+1.2*math.sin(2.6*t+q*3.3)),z))
                uvs.append((q,t))
                if j and i:
                    k=len(verts)-1
                    faces.append((k-7,k-6,k,k-1))
        mesh=bpy.data.meshes.new('Fairing vapour')
        mesh.from_pydata(verts,[],faces)
        mesh.update()
        uv=mesh.uv_layers.new()
        for loop in mesh.loops:
            uv.data[loop.index].uv=uvs[loop.vertex_index]
        obj=bpy.data.objects.new(f'Fairing wisp {sx} {sy}', mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent=root
        obj.visible_shadow=False
        obj.data.materials.append(mat)
