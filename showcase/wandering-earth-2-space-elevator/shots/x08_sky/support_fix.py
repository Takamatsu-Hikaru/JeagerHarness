"""Fixed load-bearing cable fans surrounding the three vehicle guideways."""
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

import bpy


GROUND = -12.0
TOP = 9000.0
FOCAL_PX = 1088.0

# A rope lies in the plane X = a*Y + b*Z through the ground observer.
# The fans can be distinguished by the spacing and thickness of their
# strands. Rows at y=40,282,525 in frames 1069, 1100 and 1146 constrain each
# plane. Each tuple below is (name, horizontal depth at Z=0, a, b, dY/dZ,
# strands). A strand has a lateral separation at launch in metres and its
# observed width in pixels near the horizon. Depth is free under pure pitch.
FANS = (
    # Near perimeter stays recede away from the launch pad. Their angular
    # diameter naturally collapses as the camera tilts past their direction.
    ("west outer", 78.0, -.558, .145, 1.44,
     ((-3.6, 12.4), (-2.15, 4.2), (-.32, 10.1), (1.07, 8.3), (5.44, 10.8))),
    # Intermediate stays narrow towards their distant attachment. The more
    # upright crown strands remain almost parallel to the car in the high view.
    ("west intermediate", 196.0, -.251, .061, .86,
     ((-5.6, 11.2), (-2.6, 5.3), (3.1, 12.5))),
    ("west crown", 224.0, -.079, .021, -.42,
     ((-4.4, 4.8), (-1.7, 2.3), (1.0, 4.4))),
    ("east inner", 298.0, .286, .025, .06,
     ((-8.1, 1.8), (0., 3.1), (2.7, 4.7), (10.8, 4.9))),
    ("east outer", 125.0, .424, .026, -.09,
     ((-5.6, 2.0), (-3.9, 5.1), (-.55, 7.0), (.65, 3.7), (2.2, 1.4),
      (3.36, 5.3), (5.20, 7.8))),
)


def strand_finish(name, clear, extinct):
    cable = bpy.data.materials.new("Galvanized stays, "+name)
    cable.use_nodes = True
    surface = cable.node_tree.nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value = (.024, .041, .051, 1)
    surface.inputs["Roughness"].default_value = .79
    surface.inputs["Metallic"].default_value = .04
    surface.inputs["Specular IOR Level"].default_value = .12

    # Finite optical depth removes the needle tip where a receding stay
    # becomes sub-pixel. A cloud behind it remains visible through the haze.
    nt = cable.node_tree
    fade = nt.nodes.new("ShaderNodeMapRange")
    fade.interpolation_type = "SMOOTHERSTEP"
    fade.inputs["From Min"].default_value = clear
    fade.inputs["From Max"].default_value = extinct
    position = nt.nodes.new("ShaderNodeNewGeometry")
    distance = nt.nodes.new("ShaderNodeVectorMath")
    distance.operation = "LENGTH"
    nt.links.new(position.outputs["Position"],distance.inputs[0])
    nt.links.new(distance.outputs["Value"],fade.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fade.outputs[0],mix.inputs[0])
    nt.links.new(surface.outputs[0],mix.inputs[1])
    nt.links.new(nt.nodes.new("ShaderNodeBsdfTransparent").outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get("Material Output").inputs["Surface"])
    cable.surface_render_method = 'BLENDED'
    cable.use_backface_culling = True

    return cable


def add_suspension_cables():
    for name, depth, a, b, lean, strands in FANS:
        # Near stays leave the launch pad through the lower, dense air layer.
        # The more distant uprights remain legible against the upper cloud deck.
        limits = {"west outer":(100,230),"west intermediate":(300,710)}.get(name,(500,2800))
        cable = strand_finish(name,*limits)
        for i, (offset, width) in enumerate(strands, 1):
            # Neighbouring strands of a bank share a far vanishing point.
            x_at_ground_level = a * depth + offset
            slope_x = a * lean + b
            def at(z):
                return (x_at_ground_level + z * slope_x, depth + z * lean, z)

            sr.geo.tube(f"Suspension {name} {i}", at(GROUND), at(TOP),
                        radius=.77 * width * depth / FOCAL_PX, verts=12, mat=cable)
