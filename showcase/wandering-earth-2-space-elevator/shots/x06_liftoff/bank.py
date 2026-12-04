"""Pump-room exhaust bank, set in tower-solve metres."""
import json
import math
import random
from pathlib import Path

import bpy
from mathutils import Vector

import sr

FOLDER = Path(__file__).resolve().parent
FOCAL_PX = 24.56 * 1280 / 36
# depth, (projected width, height), density, sky fill, colour, wind in m/s
LAYERS = {
    "bank.left": (72, (228, 323), .40, .68, (.73,.81,.81), (-2.3,-.9,1.2)),
    "bank.right": (60, (255, 320), .40, 1.12, (.94,.94,.77), (2.1,-.65,1.3)),
    "bank.blanket": (49, (442, 243), .28, .45, (.79,.87,.83), (-2,-1,.4)),
}
SAMPLES = {"bank.left": [0, .28, .60, .76], "bank.right": [.33,.62,.90], "bank.blanket":[0,.18,.37,.57,.78,1]}
# Individual masses beyond the broken foreground contour. Units here are projection
# pixels at frame 700 and depth in the tower camera's local metre scale.
DEEP = [
    ("Port dark cloud",-38,73,175,390,204,.25,.16,(.47,.58,.63)),
    ("Port rear dark curl",56,38,158,190,148,.3,.17,(.47,.58,.63)),
    ("Port distant silver lining",27,-42,178,253,160,.25,.48,(.84,.90,.91)),
    ("Port high cloud",17,-135,190,250,173,.15,1.44,(.93,.98,.96)),
    ("Port detached cloud",191,-143,192,103,42,.09,1.26,(.94,.98,.95)),
    ("Port cirrus fringe",242,-116,188,93,23,.055,1.00,(.89,.96,.93)),
    ("Port foot",-26,312,69,525,293,.34,.28,(.65,.75,.77)),
    ("Port gantry haze",406,145,57,590,516,.015,.30,(.67,.77,.81)),
    ("Starboard gantry haze",951,107,49,678,525,.029,.40,(.84,.85,.76)),
    ("Port shadow pocket",270,308,84,606,334,.20,.56,(.60,.73,.78)),
    ("Shaded spill from cradle",466,283,90,395,282,.09,.26,(.56,.70,.75)),
    ("Under the pad",577,351,113,830,305,.15,.31,(.59,.69,.71)),
    ("Mixing wash port",514,364,76,146,195,.20,.50,(.70,.80,.80)),
    ("Mixing wash centre",576,339,78,109,179,.14,.48,(.75,.81,.80)),
    ("Mixing wash starboard",681,381,75,129,147,.18,.60,(.83,.87,.82)),
    ("Foredeck drift west",269,477,51,904,203,.105,.54,(.80,.86,.82)),
    ("Foredeck drift east",1021,442,44,844,153,.18,1.08,(.84,.94,.84)),
    ("Eastward groundwash",1320,456,41,745,190,.22,1.02,(.86,.95,.87)),
    ("Starboard shoulder",1146,35,54,410,427,.31,.68,(.86,.90,.77)),
    ("Starboard high curl",1230,-155,52,403,400,.28,.38,(.85,.88,.77)),
    ("Starboard base",1274,260,79,519,398,.28,.22,(.69,.77,.74)),
    ("Near lower left",-30,562,39,946,280,.21,.42,(.78,.86,.81)),
    ("Near lower middle",609,571,42,1110,273,.23,.43,(.78,.86,.81)),
    ("Near lower right",1241,558,42,915,298,.25,.56,(.81,.88,.83)),
    ("Outboard spindrift",1239,303,53,425,312,.24,.42,(.72,.81,.80)),
]
RNG_SEED = 2395
CROWN_GROWTH = .21
CROWN_ORIGIN = 680

def accelerate_flow(obj,factor):
    tree = obj.data.materials[0].node_tree
    for curve in tree.animation_data.drivers:
        driver = curve.driver
        driver.expression = driver.expression.replace("frame",f"(700+(frame-700)*{factor})")

def soften_billow(obj, crown, blanket):
    """Break the density contour with advected eddies while keeping the broad lit masses."""
    mat = obj.data.materials[0]
    tree = mat.node_tree
    labeled = {node.label: node for node in tree.nodes if node.label}
    volume = next(n for n in tree.nodes if n.type == 'PRINCIPLED_VOLUME')
    fine = next(n for n in tree.nodes if n.type == 'TEX_NOISE' and n.inputs["Detail"].default_value == 3)
    medium = next(n for n in tree.nodes if n.type == 'TEX_NOISE' and n.inputs["Detail"].default_value == 1)
    math_node = lambda op, a, b: sr.mat._math(tree, op, a, b)
    def modulate(socket, factor):
        original = socket.links[0].from_socket
        tree.links.new(math_node('MULTIPLY', original, factor), socket)

    # The nearest-cell normal jumps at a cell wall. Fade its contribution into the
    # continuous envelope normal there; distance and fine eddies still define the fold.
    puffs = labeled["Puffs"]
    normal = next(link.to_node for link in puffs.outputs["Position"].links)
    normal = normal.outputs[0].links[0].to_node
    dot = next(link.to_node for link in normal.outputs[0].links if link.to_node.operation == 'DOT_PRODUCT')
    sun = dot.inputs[1].links[0].from_socket
    envelope = next(link.to_node.inputs[0].links[0].from_socket for link in sun.links
                    if link.to_node != dot and link.to_node.operation == 'DOT_PRODUCT')
    weight = tree.nodes.new("ShaderNodeMapRange")
    weight.label = "Diffuse across neighbouring puffs"
    weight.interpolation_type = 'SMOOTHERSTEP'
    weight.inputs['From Min'].default_value = .32
    weight.inputs['From Max'].default_value = .80
    weight.inputs['To Min'].default_value = .16
    weight.inputs['To Max'].default_value = .88
    tree.links.new(puffs.outputs['Distance'], weight.inputs[0])
    # A vector mix preserves negative normal components.
    mix = tree.nodes.new('ShaderNodeMix')
    mix.data_type = 'VECTOR'
    tree.links.new(weight.outputs[0],mix.inputs[0])
    tree.links.new(normal.outputs[0],mix.inputs[4])
    tree.links.new(envelope,mix.inputs[5])
    tree.links.new(mix.outputs[1],dot.inputs[0])
    surface = labeled["Billow surface"].inputs[0]
    original = surface.links[0].from_socket
    small = math_node('SUBTRACT',fine.outputs['Fac'],.5)
    middle = math_node('SUBTRACT',medium.outputs['Fac'],.5)
    uneven = math_node('ADD', math_node('MULTIPLY', small, .50 if crown else .24),
                        math_node('MULTIPLY', middle, .36 if crown else .18))
    tree.links.new(math_node('ADD',original,uneven),surface)
    light = math_node('ADD',.70,math_node('MULTIPLY',fine.outputs['Fac'],.60))
    modulate(volume.inputs['Emission Strength'],light)
    if blanket:
        # Keep the lower sheet optically continuous. Broad illumination variation
        # reads as shallow folds without an additional layer of upright puffs.
        crease = labeled['Shadowed creases'].color_ramp
        crease.elements[-1].color = (.77,.77,.77,1)


def build_bank(cam, primitive=False):
    rng = random.Random(RNG_SEED)
    contours = json.loads((FOLDER/'bank_lines.json').read_text())['frames']
    cache = {}
    def position(frame,x,y,d):
        if frame not in cache:
            view, projection = sr.proj._cam_at(cam,frame)
            cache[frame] = view, projection
        return sr.proj._unproject_with(*cache[frame],(x,y),d)
    def make(name,loc,size,density,fill,rgb,wind,seed):
        if primitive:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, location=loc)
            o = bpy.context.object
            o.name = name
            o.scale = Vector(size)*.42
            bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
            o.data.materials.append(sr.mat.paint("Layout "+name,rgb))
            return o
        dense = density >= .09
        crown = dense and name.startswith(("bank.left", "bank.right"))
        blanket = name.startswith(("bank.blanket","Foredeck drift","Near lower","Eastward groundwash"))
        if blanket:
            density *= .42
            fill *= .84
        volume=sr.fx.smoke_volume(name,loc,size,density,rgb,noise_scale=rng.uniform(.74,1.2),
                                  drift=wind,ms=fill,seed=seed,kind="billow" if dense else "smoke",
                                  grow=CROWN_GROWTH if crown else 0, grow_frame=CROWN_ORIGIN)
        if dense:
            soften_billow(volume, crown, blanket)
        if blanket:
            accelerate_flow(volume,2.05)
        return volume
    for group,(depth,extent,density,fill,rgb,wind) in LAYERS.items():
        for i,t in enumerate(SAMPLES[group]):
            d = depth + rng.uniform(-6,6)
            width = extent[0]*rng.uniform(.86,1.13)
            height = extent[1]*rng.uniform(.89,1.15)
            if group == "bank.blanket":
                width *= 1.16
                height *= 1.10
            # Each left/right silhouette rises over a different sequence of
            # billows. Follow corresponding fractions along its traced span.
            size = Vector((width, width*.82, height))*d/FOCAL_PX
            o = make(group+f" {i:02}",(0,0,0),size,density,fill,rgb,wind,rng.randrange(50))
            for f,record in contours.items():
                pts = record["lines"][group]["pts"]
                x = pts[0][0] + t*(pts[-1][0]-pts[0][0])
                j = next(k for k in range(1,len(pts)) if pts[k][0]>=x)
                x0,y0 = pts[j-1]
                x1,y1 = pts[j]
                y = y0 + (x-x0)/(x1-x0)*(y1-y0)
                # The first optical depths appear ~0.39 box heights above centre.
                growth = 1 if group == "bank.blanket" else 1+CROWN_GROWTH*(int(f)-CROWN_ORIGIN)/30
                if group == "bank.left":
                    # The wide-angle view also magnifies the near side of a growing
                    # lobe. Keep the photographed upper-left notch as the puff swells.
                    y += {"660": -5, "700": -2, "720": 42}[f]*(1-.45*t)
                elif group == "bank.right":
                    # The sunlit shoulder rolls outward as the nozzle clears the jaw.
                    x += {"660": 0, "700": 11, "720": 32}[f]
                o.location = position(int(f),x,y+.39*height*growth,d)
                o.keyframe_insert(data_path="location",frame=int(f))
            # The traced top already includes the rise through 720. During the tilt
            # the camera climbs above the layer and the wind carries the crown outboard.
            if group != "bank.blanket":
                o.location.z -= .39*size.z*CROWN_GROWTH*(746-720)/30
            o.location += Vector(wind)*.65
            o.keyframe_insert(data_path="location",frame=746)
            for f,s in ((660,.96),(700,1),(746,1.10)):
                o.scale = (s,s,1+(s-1)*.55)
                o.keyframe_insert(data_path="scale",frame=f)
    for i,(name,x,y,d,w,h,density,fill,rgb) in enumerate(DEEP):
        unit = d/FOCAL_PX
        size = (w*unit,.60*w*unit,h*unit)
        if name.startswith(("Near lower", "Foredeck drift","Eastward groundwash")):
            size = (w*unit*1.28,w*unit*.81,h*unit*1.18)
        loc = position(700,x,y,d)
        vel = (rng.uniform(-2,1.5),-.7,rng.uniform(.4,1.2))
        o = make(name,loc,size,density,fill,rgb,vel,171+i*2)
        for f in (660,746):
            o.location = loc+Vector(vel)*((f-700)/30)
            o.keyframe_insert(data_path="location",frame=f)
    # When the nozzles begin to clear the enclosure, a returning wall of gas
    # rises in the slot in front of the back apron. The plume then falls behind
    # the tilting camera. The early bank has a visible hollow beneath the belly.
    for i,(x,top,w,h,d) in enumerate(((513,279,151,169,72),(605,222,174,201,66),
                                     (689,241,189,206,69),(814,242,224,230,65))):
        unit=d/FOCAL_PX
        size=(w*unit,w*.82*unit,h*unit)
        target=position(720,x,top+.39*h,d)
        o=make("Rising entrained steam %d"%i,target,size,.19,.46,(.72,.80,.78),(-1.8,-1,1.2),93+i*2)
        for f,down,s in ((660,15,.63),(699,12,.76),(719,0,1),(731,-1.1,1.1),(746,-2.4,1.2)):
            o.location=target+Vector(((f-720)*(-.013 if i%2 else .006),0,-down))
            o.scale=(s,s,s)
            o.keyframe_insert(data_path="location",frame=f)
            o.keyframe_insert(data_path="scale",frame=f)
    bpy.context.scene.frame_set(660)

