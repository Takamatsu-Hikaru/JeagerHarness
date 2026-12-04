"""Ark station end title. Run with the project Python to regenerate title.png."""
from pathlib import Path


HERE = Path(__file__).resolve().parent
IMAGE = HERE / "title.png"
ONSET = HERE / "title_onset.png"
SIZE = (1280, 564)
FADE = ((3090, 0.0), (3114, 0.0), (3115, .92), (3116, 1.0))


def draw_title():
    from PIL import Image, ImageDraw, ImageFont

    scale = 4
    fonts = Path("C:/Windows/Fonts")
    result = Image.new("RGBA", tuple(n * scale for n in SIZE))

    def place(text, face, rect, ink):
        font = ImageFont.truetype(str(fonts / face), 160)
        left, top, right, bottom = font.getbbox(text)
        stencil = Image.new("L", (right - left, bottom - top))
        ImageDraw.Draw(stencil).text((-left, -top), text, font=font, fill=255)
        stencil = stencil.crop(stencil.getbbox())
        x, y, w, h = rect
        stencil = stencil.resize((w * scale, h * scale), Image.Resampling.LANCZOS)
        lettering = Image.new("RGBA", stencil.size, ink)
        lettering.putalpha(stencil)
        result.alpha_composite(lettering, (x * scale, y * scale))

    # 舟 through 站 span x=14..248. Only the right tip of 方 enters the crop.
    place("方", "STXINGKA.TTF", (-24, 425, 41, 44), (247, 251, 249))
    result.paste((0,0,0,0), (0,0,12*scale,SIZE[1]*scale))
    place("舟国际空间站", "STXINGKA.TTF", (14, 425, 234, 44), (247, 251, 249))
    place("[在建]", "msyhbd.ttc", (253, 436, 91, 32), (245, 249, 247))
    place("ARK ISS", "ARIALN.TTF", (18, 477, 76, 18), (235, 240, 236))
    place("[UNDER-CONSTRUCTION]", "AGENCYR.TTF", (101, 476, 234, 20), (158, 44, 52))
    result.resize(SIZE, Image.Resampling.LANCZOS).save(IMAGE, optimize=True)
    # The lettering resolves over two exposures. On the first the Chinese
    # brush line is compressed and the construction labels are still absent.
    result = Image.new("RGBA", tuple(n * scale for n in SIZE))
    place("舟国际空间站", "STXINGKA.TTF", (14,435,231,33), (247,251,249))
    place("ARK ISS", "ARIALN.TTF", (18,475,74,15), (235,240,236))
    result.resize(SIZE, Image.Resampling.LANCZOS).save(ONSET, optimize=True)


def add_title(scene):
    """Insert the resolution-aware, animated graphic after sr.comp.setup."""
    import bpy

    tree = scene.node_tree
    composite = next(n for n in tree.nodes if n.type == "COMPOSITE")
    plate = composite.inputs["Image"].links[0].from_socket
    def title_layer(path):
        graphic = tree.nodes.new("CompositorNodeImage")
        graphic.image = bpy.data.images.load(str(path), check_existing=True)
        graphic.image.colorspace_settings.name = "Non-Color"
        graphic.image.alpha_mode = "STRAIGHT"
        return graphic.outputs["Image"]
    def resolve(first,second):
        node = tree.nodes.new("CompositorNodeMixRGB")
        node.label = "Title resolves at 3116"
        tree.links.new(first,node.inputs[1])
        tree.links.new(second,node.inputs[2])
        for f,state in ((3115,0),(3116,1)):
            node.inputs[0].default_value = state
            node.inputs[0].keyframe_insert("default_value",frame=f)
        return node.outputs[0]
    def alpha(socket):
        channels = tree.nodes.new("CompositorNodeSeparateColor")
        tree.links.new(socket,channels.inputs[0])
        return channels.outputs["Alpha"]
    first,second = title_layer(ONSET),title_layer(IMAGE)
    switch = tree.nodes.new("CompositorNodeSetAlpha")
    switch.mode = 'REPLACE_ALPHA'
    tree.links.new(resolve(first,second),switch.inputs["Image"])
    tree.links.new(resolve(alpha(first),alpha(second)),switch.inputs["Alpha"])
    premul = tree.nodes.new("CompositorNodePremulKey")
    premul.mapping = "STRAIGHT_TO_PREMUL"
    tree.links.new(switch.outputs[0], premul.inputs[0])
    scale = tree.nodes.new("CompositorNodeScale")
    scale.space = "RENDER_SIZE"
    scale.frame_method = "STRETCH"
    tree.links.new(premul.outputs[0], scale.inputs["Image"])
    # Blend the lettering in display space. Scene-linear blending of a bright
    # white title makes even tiny antialiasing lobes appear as hard outlines.
    def convert(socket, source, target, offset):
        node = tree.nodes.new("CompositorNodeConvertColorSpace")
        node.location = (composite.location.x + offset[0], offset[1])
        node.from_color_space = source
        node.to_color_space = target
        tree.links.new(socket, node.inputs[0])
        return node.outputs[0]

    display = "AgX Base sRGB"
    linear = "Linear Rec.709"
    over = tree.nodes.new("CompositorNodeAlphaOver")
    over.label = "Ark title fade"
    tree.links.new(convert(plate, linear, display, (-600, -180)), over.inputs[1])
    tree.links.new(scale.outputs["Image"], over.inputs[2])
    for frame, opacity in FADE:
        over.inputs[0].default_value = opacity
        over.inputs[0].keyframe_insert("default_value", frame=frame)
    # Preserve the original scene-linear plate everywhere outside the letters.
    channels = tree.nodes.new("CompositorNodeSeparateColor")
    tree.links.new(scale.outputs["Image"], channels.inputs[0])
    coverage = tree.nodes.new("CompositorNodeMath")
    coverage.operation = "GREATER_THAN"
    tree.links.new(channels.outputs["Alpha"], coverage.inputs[0])
    coverage.inputs[1].default_value = 1e-6
    mix = tree.nodes.new("CompositorNodeMixRGB")
    tree.links.new(coverage.outputs[0], mix.inputs[0])
    tree.links.new(plate, mix.inputs[1])
    tree.links.new(convert(over.outputs["Image"], display, linear, (-300, -180)), mix.inputs[2])
    for output in (node for node in tree.nodes if node.type in {"COMPOSITE", "VIEWER"}):
        tree.links.new(mix.outputs["Image"], output.inputs["Image"])
    for node, x, y in (
        (switch, -1080, -520), (premul, -900, -520), (scale, -720, -520),
        (channels, -530, -670), (coverage, -325, -670),
        (over, -470, -320), (mix, -125, -120),
    ):
        node.location = (composite.location.x + x, y)


if __name__ == "__main__":
    draw_title()
