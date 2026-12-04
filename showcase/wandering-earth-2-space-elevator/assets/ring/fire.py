"""Animated flame fronts for the guide-ring explosions, scaled by angular radius.

The three-dimensional explosion still supplies scattered light, soot and ejecta. The
small hot structures are resolved on the camera-facing surface at image resolution.
"""
import math
import bpy
from sr.fx import _Graph


def dim_pockets(event):
    """Reduce the unresolved glow in volume cells while keeping the original animation."""
    for obj in event.children_recursive:
        if obj.type != 'MESH' or 'pocket' not in obj.name:
            continue
        tree = obj.data.materials[0].node_tree
        shader = next(node for node in tree.nodes if node.type == 'PRINCIPLED_VOLUME')
        for name, factor in (("Emission Strength", .009), ("Density", .38)):
            socket = shader.inputs[name]
            source = socket.links[0].from_socket
            multiplier = tree.nodes.new('ShaderNodeMath')
            multiplier.operation = 'MULTIPLY'
            multiplier.label = 'Unresolved burning gas'
            multiplier.inputs[1].default_value = factor
            tree.links.new(source, multiplier.inputs[0])
            tree.links.new(multiplier.outputs[0], socket)


def fire_front(name, cam, seed=73):
    extent = 2.6
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(-extent,-extent,0), (extent,-extent,0),
                      (extent,extent,0), (-extent,extent,0)], [], [(0,1,2,3)])
    uv = mesh.uv_layers.new()
    for loop, coord in zip(uv.data, ((0,0),(1,0),(1,1),(0,1))):
        loop.uv = coord
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = cam
    obj.visible_shadow = False
    material = bpy.data.materials.new(name + ' | burning sheets and soot')
    material.surface_render_method = 'BLENDED'
    material.use_transparency_overlap = False
    mesh.materials.append(material)
    g = _Graph(material)
    uv = g.node('ShaderNodeTexCoord').outputs['UV']
    p = g.vec('MULTIPLY', g.vec('SUBTRACT', uv, (.5,.5,0)), (2*extent,2*extent,0))
    co = g.noise(p, 1.62, 2.8, .020, seed*.071-39, .27)['Color']
    warp = g.vec('MULTIPLY', g.vec('SUBTRACT',co,(.5,.5,.5)), (1.30,1.50,0))
    advected = g.vec('ADD',p,warp)
    x,y = g.components(advected)[:2]
    grain = g.noise(advected, 4.1, 3.5, .017, seed*.11-33.0, .48)['Fac']
    radial = g.vec('LENGTH',p)
    def add(a,b): return g.op('ADD',a,b)
    def mul(a,b): return g.op('MULTIPLY',a,b)
    def sub(a,b): return g.op('SUBTRACT',a,b)
    def limit(a): return g.op('MINIMUM',1,g.op('MAXIMUM',0,a))
    def ellipse(cx,cy,rx,ry,angle):
        dx,dy = sub(x,cx),sub(y,cy)
        c,s = math.cos(angle),math.sin(angle)
        u=mul(add(mul(dx,c),mul(dy,s)),1/rx)
        v=mul(sub(mul(dy,c),mul(dx,s)),1/ry)
        return g.op('SQRT',add(mul(u,u),mul(v,v)))
    # A vertical turbulent jet opens into an incandescent elbow at lower right.
    curl = 0
    inside = 0
    for cx,cy,rx,ry,rot,weight in (
            (-.39,.18,.36,.48,-.52,.84), (.39,.04,.33,.54,.20,.81),
            (.06,-.36,.46,.32,-.49,.72), (-.30,-.59,.28,.35,.44,.69),
            (.28,.55,.28,.29,-.44,.63), (-.49,.50,.23,.29,-.88,.52),
            (.68,-.35,.61,.16,-.66,.39), (-.66,-.38,.52,.18,.92,.36),
            (.55,.63,.41,.13,.94,.45), (-.33,-.83,.46,.16,1.25,.38),
            (.32,-.69,.24,.27,.41,.47)):
        r=ellipse(cx,cy,rx,ry,rot)
        # The rim of a rolling pocket burns, leaving a dark cavity visible through it.
        skin=limit(sub(1,mul(g.op('ABSOLUTE',sub(r,.83)),1.72)))
        curl = g.op('MAXIMUM',curl,mul(skin,weight))
        inside = g.op('MAXIMUM',inside,limit(sub(1,mul(r,.68))))
    core = limit(sub(1,ellipse(.03,.02,.27,.79,.17)))
    elbow = limit(sub(1,ellipse(.16,-.28,.49,.26,-.31)))
    core = g.op('MAXIMUM',core,mul(elbow,.9))
    turbulence = add(.53,mul(grain,.83))
    body = mul(mul(inside,turbulence),.36)
    fuel = limit(add(add(body,mul(curl,mul(turbulence,.66))),mul(core,.85)))
    # A low-amplitude amber halo follows the burning material through the lens.
    halo = g.op('POWER',limit(sub(1,mul(radial,.40))),2.0)
    opacity = limit(add(add(mul(inside,.77),mul(curl,.66)),mul(halo,.82)))
    # Irregular soot breaks up the left and upper-right shoulders and occludes rear cables.
    soot = g.op('MAXIMUM',
                limit(sub(1,ellipse(-.44,.16,.25,.32,-.46))),
                limit(sub(1,ellipse(.40,.40,.26,.33,-.49))))
    opacity = g.op('MAXIMUM',opacity,mul(soot,.88))
    heat = mul(fuel,sub(1,mul(soot,.78)))
    colour = g.ramp(heat, [
        (0,(.29,.052,.008)),(.16,(.39,.062,.010)),(.33,(.72,.13,.019)),
        (.56,(1,.22,.043)),(.74,(1,.36,.094)),(.92,(1,.60,.30)),
        (1,(1,.78,.54))], 'Burn temperature')
    radiance = add(add(.10,mul(halo,.68)),mul(5.9,g.op('POWER',heat,4.3)))
    shader = g.node('ShaderNodeMixShader')
    g.put(opacity,shader.inputs[0])
    g.put(g.node('ShaderNodeBsdfTransparent').outputs[0],shader.inputs[1])
    g.put(g.emission(colour,radiance),shader.inputs[2])
    g.put(shader.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    return obj
