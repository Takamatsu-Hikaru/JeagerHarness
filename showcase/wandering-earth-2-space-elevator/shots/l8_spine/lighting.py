import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import math

import bpy
from mathutils import Vector


def grazing_reflectors(scene):
    """The two sunward arcs pick up strong, narrow bounces from adjacent decks."""
    for section in ("Outer segmented gallery", "Inner transfer ring"):
        mesh = next(o for o in scene.objects if o.name.startswith(section))
        for side in (-1, 1):
            aim = Vector((side*535, 0, 0))
            pos = Vector((side*720, -24, 195 if side==-1 else 132))
            data = bpy.data.lights.new(section+f" deck bounce {side}", "AREA")
            obj = bpy.data.objects.new(data.name, data)
            scene.collection.objects.link(obj)
            obj.parent = mesh
            obj.location = pos
            obj.rotation_euler = (aim-pos).to_track_quat("-Z","Y").to_euler()
            data.shape = "RECTANGLE"
            data.size, data.size_y = 88, 260
            data.color = (.92, .98, .95)
            # The rig coordinates are in profile units (about one pixel on
            # the traced view). Blender light power is in scene units.
            f = 2841 if section.startswith("Outer") else 2861
            scene.frame_set(f)
            unit = mesh.matrix_world.to_scale().x
            energy = unit*unit * (580000 if side==-1 else 360000)
            f0,f1 = (2827,2860) if f==2841 else (2847,2876)
            for frame,value in [(f0-1,0),(f0,energy),(f1,energy),(f1+1,0)]:
                data.energy = value
                data.keyframe_insert("energy",frame=frame)


def optics(cam, nt, scene):
    cam.data.dof.use_dof = True
    focus = [(2805,182,1.1),(2820,250,1.1),(2831,359,.72),(2847,340,.7),
             (2853,350,.42),(2859,96,.63),(2864,90,.75),(2874,94,.82),
             (2895,94,1.35),(2919,82,3.8),(2949,82,4.5),(2976,64,4.5),(2984,45,4.8)]
    dof = cam.data.dof
    for f,depth,fstop in focus:
        dof.focus_distance = depth
        dof.aperture_fstop = fstop
        dof.keyframe_insert("focus_distance",frame=f)
        dof.keyframe_insert("aperture_fstop",frame=f)
    # Sampling and lens softness survive even on the focused metal skin.
    out = nt.nodes["out"]
    soft = nt.nodes.new("CompositorNodeBlur")
    soft.name = "Lens diffusion"
    soft.filter_type = "GAUSS"
    size = soft.inputs.get("Size")
    if size:
        for frame, radius in [(2805,1.25),(2841,1.35),(2854,2.5),(2860,1.65),
                              (2890,.98),(2978,1.2),(2982,1.9),(2984,3.7)]:
            if size.type=="VECTOR":
                size.default_value = (radius,)*len(size.default_value)
            else:
                size.default_value = radius
            size.keyframe_insert("default_value",frame=frame)
    nt.links.new(out.inputs["Image"].links[0].from_socket,soft.inputs["Image"])
    nt.links.new(soft.outputs[0],out.inputs["Image"])
