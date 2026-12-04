"""Compositor post: exposure, glow, colour grade, saturation, vignette, film grain.
Everything runs in scene-linear space before the AgX view transform."""
import bpy

from .util import die

GRADES = {
    # lift/gamma/gain colours for the LIFT_GAMMA_GAIN colour balance, + offset, + saturation mult
    #   lift < 1 crushes blacks, gamma colour tints mids, gain tints highlights
    "teal_dark": dict(lift=(0.97, 0.985, 0.99), gamma=(0.95, 1.01, 1.04), gain=(0.98, 1.0, 1.02), sat=0.85),
    "day_haze":  dict(lift=(1.035, 1.035, 1.04), gamma=(1.04, 1.04, 1.03), gain=(1.0, 1.0, 0.98), sat=0.88),
    "neutral":   dict(lift=(1.0, 1.0, 1.0), gamma=(1.0, 1.0, 1.0), gain=(1.0, 1.0, 1.0), sat=1.0),
}


def _node(nt, kind, x, y=0, label=None):
    n = nt.nodes.new(kind)
    n.location = (x, y)
    if label:
        n.label = n.name = label
    return n


def _grain_texture(seed=0):
    t = bpy.data.textures.get("sr_grain")
    if t is None:
        t = bpy.data.textures.new("sr_grain", 'NOISE')
    return t


def setup(scene=None, glow=0.3, grade="teal_dark", vignette=0.25, grain=0.02, exposure=0.0, saturation=1.0):
    """(Re)build the scene's compositor tree. glow 0..1 (bloom strength on highlights > 1.0),
    grade = 'teal_dark' | 'day_haze' | 'neutral', vignette 0..1 (corner darkening), grain 0..0.1
    (multiplicative, animated per frame; 0.02 ~ 2 levels std on mid grey), exposure in stops, saturation multiplier."""
    sc = scene or bpy.context.scene
    if grade not in GRADES:
        die(f"comp.setup: grade must be one of {list(GRADES)}, got {grade!r}")
    g = GRADES[grade]
    sc.use_nodes = True
    sc.render.use_compositing = True
    nt = sc.node_tree
    nt.nodes.clear()
    x = 0
    rl = _node(nt, "CompositorNodeRLayers", x, label="render")
    rl.scene = sc
    img = rl.outputs["Image"]

    x += 250
    ex = _node(nt, "CompositorNodeExposure", x, label="exposure")
    ex.inputs["Exposure"].default_value = float(exposure)
    nt.links.new(img, ex.inputs["Image"])
    img = ex.outputs[0]

    if glow and glow > 0:
        x += 250
        gl = _node(nt, "CompositorNodeGlare", x, label="glow")
        gl.glare_type = 'FOG_GLOW'
        gl.quality = 'MEDIUM'
        gl.inputs["Threshold"].default_value = 1.0
        gl.inputs["Smoothness"].default_value = 0.3
        gl.inputs["Strength"].default_value = float(glow)
        gl.inputs["Size"].default_value = 0.6
        nt.links.new(img, gl.inputs["Image"])
        img = gl.outputs["Image"]

    x += 250
    cb = _node(nt, "CompositorNodeColorBalance", x, label="grade_" + grade)
    cb.correction_method = 'LIFT_GAMMA_GAIN'
    cb.inputs["Fac"].default_value = 1.0
    for key, ident in (("lift", "Color Lift"), ("gamma", "Color Gamma"), ("gain", "Color Gain")):
        cb.inputs[ident].default_value = (*g[key], 1.0)
    nt.links.new(img, cb.inputs["Image"])
    img = cb.outputs[0]

    x += 250
    hs = _node(nt, "CompositorNodeHueSat", x, label="saturation")
    hs.inputs["Saturation"].default_value = float(saturation) * g["sat"]
    nt.links.new(img, hs.inputs["Image"])
    img = hs.outputs[0]

    if vignette and vignette > 0:
        # radial falloff from normalized image coordinates
        x += 250
        ic = _node(nt, "CompositorNodeImageCoordinates", x, -300, label="coords")
        nt.links.new(rl.outputs["Image"], ic.inputs["Image"])
        sep = _node(nt, "CompositorNodeSeparateXYZ", x + 150, -300)
        nt.links.new(ic.outputs["Normalized"], sep.inputs[0])

        def m(op, a, b=None, y=-450, clamp=False):
            n = _node(nt, "CompositorNodeMath", x + 300, y)
            n.operation = op
            n.use_clamp = clamp
            for i, v in enumerate((a, b)):
                if v is None:
                    continue
                if hasattr(v, "is_output"):
                    nt.links.new(v, n.inputs[i])
                else:
                    n.inputs[i].default_value = float(v)
            return n.outputs[0]
        dx = m('SUBTRACT', sep.outputs["X"], 0.5)
        dy = m('SUBTRACT', sep.outputs["Y"], 0.5)
        r2 = m('ADD', m('MULTIPLY', dx, dx), m('MULTIPLY', dy, dy))    # 0 centre .. 0.5 corner
        fall = m('MULTIPLY', m('SUBTRACT', r2, 0.06), 1.0 / 0.44, clamp=True)
        fall = m('MULTIPLY', fall, fall)
        vmul = m('SUBTRACT', 1.0, m('MULTIPLY', fall, float(vignette)))
        mul = _node(nt, "CompositorNodeMixRGB", x + 450, 0, label="vignette")
        mul.blend_type = 'MULTIPLY'
        mul.inputs[0].default_value = 1.0
        nt.links.new(img, mul.inputs[1])
        nt.links.new(vmul, mul.inputs[2])
        img = mul.outputs[0]
        x += 450

    if grain and grain > 0:
        x += 250
        tx = _node(nt, "CompositorNodeTexture", x, -300, label="grain_tex")
        tx.texture = _grain_texture()
        fc = tx.inputs["Offset"].driver_add("default_value", 0)
        fc.driver.type = 'SCRIPTED'
        fc.driver.expression = "frame*0.731"
        fc = tx.inputs["Offset"].driver_add("default_value", 1)
        fc.driver.type = 'SCRIPTED'
        fc.driver.expression = "frame*0.377"
        gm = _node(nt, "CompositorNodeMath", x + 150, -300)
        gm.operation = 'MULTIPLY_ADD'      # (v - 0.5)*2*a + 1  ==  v*2a + (1-a),  a = 4*grain
        a = 4.0 * float(grain)
        nt.links.new(tx.outputs["Value"], gm.inputs[0])
        gm.inputs[1].default_value = 2.0 * a
        gm.inputs[2].default_value = 1.0 - a
        mul = _node(nt, "CompositorNodeMixRGB", x + 300, 0, label="grain")
        mul.blend_type = 'MULTIPLY'
        mul.inputs[0].default_value = 1.0
        nt.links.new(img, mul.inputs[1])
        nt.links.new(gm.outputs[0], mul.inputs[2])
        img = mul.outputs[0]
        x += 300

    x += 250
    co = _node(nt, "CompositorNodeComposite", x, label="out")
    nt.links.new(img, co.inputs["Image"])
    vw = _node(nt, "CompositorNodeViewer", x, -200)
    nt.links.new(img, vw.inputs[0])
    sc["sr_comp"] = f"glow={glow} grade={grade} vignette={vignette} grain={grain} exposure={exposure} saturation={saturation}"
    return nt
