"""Ignition gas in the coordinate system of each bell. Lengths are metres."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import bpy
from mathutils import Matrix

FIRST = 587
LENGTH = 7.6
WIDTH = 5.0
GAS_SPEED = .29  # metres per frame downstream
# Initial pilot, intermediate rose jet and fully pressurised exhaust.
STAGES = {"far": (612, 637, .50, 3.73), "near": (608, 633, .47, 8.25)}


def _level(graph, label, keys):
    out = graph.node("ShaderNodeValue", label).outputs[0]
    for frame, value in keys:
        out.default_value = value
        out.keyframe_insert("default_value", frame=frame)
    return out


def _gas(ob, radius, seed, first, peak, near):
    mat = bpy.data.materials.new(ob.name + " gas")
    ob.data.materials.append(mat)
    g = sr.fx._Graph(mat)
    mul = lambda a,b: g.op('MULTIPLY', a,b)
    add = lambda a,b: g.op('ADD', a,b)
    burn = _level(g, "Chamber pressure", [(587,0),(first-4,.035),(first+2,.62),
                                         (peak-3,.66),(peak+3,1),(659,1)])
    pos = g.node('ShaderNodeTexCoord').outputs['Generated']
    t = g.components(pos)[2]
    xyz = g.vec('MULTIPLY',g.vec('SUBTRACT',pos,(.5,.5,0)),(WIDTH,WIDTH,LENGTH))
    # A material parcel moves outwards as the mixing layer widens. Sampling its
    # upstream coordinates keeps neighbours coherent while 4D noise evolves.
    xy = g.vec('MULTIPLY',xyz,(1,1,0))
    expansion = add(1,mul(t,1.35))
    upstream_xy = g.vec('DIVIDE',xy,expansion)
    axial = g.vec('MULTIPLY',xyz,(0,0,.42))
    flow = g.drift(g.vec('ADD',upstream_xy,axial),(0,0,-.42*GAS_SPEED))
    eddy = g.noise(flow,2.10,1.35,.030,seed,.32)
    warp = g.vec('MULTIPLY',g.vec('SUBTRACT',eddy['Color'],(.5,.5,.5)),(1,1,0))
    shear = add(.10,mul(t,2.18))
    folded = g.vec('ADD',xy,g.vec('MULTIPLY',warp,shear))
    distance = g.vec('LENGTH',folded)
    width = add(radius,mul(t,add(-.12,mul(burn,.91))))
    r = g.op('DIVIDE',distance,width)
    envelope = g.ramp(mul(r,.70),[(0,1),(.36,.94),(.56,.67),(.70,.22),(.88,0)],"Soft mixing layer")
    # Large hot sheets twist through the gas. Cooler pockets let the far wall
    # show through and separate the two streams during the intermediate stage.
    parcels = g.ramp(eddy['Fac'],[(.28,.045),(.40,.09),(.48,.36),(.59,.95),(.68,1)],"Hot pockets")
    pilot = g.ramp(t,[(0,1),(.09,.86),(.22,.43),(.4,.13),(.63,.04),(.92,0)],"Cooling pilot")
    # Hot gas behind the narrower pilot remains visible below the nozzle.
    # Compression brightens the upper body; the expanding tail cools again.
    hot_zone = g.ramp(t,[(0,.42),(.08,.61),(.23,1),(.32,.82),
                          (.46,.53),(.62,.44),(.83,.51),(1,.42)],"Axial temperature")
    heat = add(mul(pilot,8.8),mul(burn,mul(15.2,hot_zone)))
    strength = mul(envelope,mul(heat,parcels))
    # Three packets emerge around the liner. Each samples the same kind of
    # downstream velocity field at a different azimuth. Their centres meander
    # with depth and time, so their soft cross-sections part and rejoin.
    lip = g.ramp(t,[(0,1),(.11,.92),(.26,.74),(.49,.26),(.69,0)],"Bore mixing length")
    strength = mul(strength,add(1,mul(lip,-.68)))
    elapsed = g.node('ShaderNodeValue','Flow travel since ignition').outputs[0]
    sr.util.add_frame_driver(elapsed,None,f"(frame-{FIRST})*{-GAS_SPEED*.42}")
    advect = g.node('ShaderNodeCombineXYZ')
    g.put(elapsed,advect.inputs['Z'])
    pilot_reach = g.ramp(t,[(0,1),(.075,.96),(.18,.50),(.31,.15),(.50,.03)],
                         "Pilot tongues lose heat downstream")
    running = g.op('MINIMUM',1,mul(burn,1.56))
    reach = add(pilot_reach,mul(running,g.op('SUBTRACT',1,pilot_reach)))
    tongue_heat = mul(lip,mul(reach,add(33,mul(burn,2))))
    wiggle = add(.13,mul(t,1.60))
    longitudinal = add(1,mul(running,-.41))
    sample = g.vec('ADD',g.vec('MULTIPLY',axial,longitudinal),advect.outputs[0])
    for index,(dx,dy,thickness) in enumerate(((-.295,.10,.122),(.015,-.22,.108),(.27,.14,.125))):
        # The fast pilot breaks up quickly. The pressurised flow stretches
        # each hot pocket into a longer fold before it reaches the mixing zone.
        bend = g.noise(sample,2.85,.65,.032,seed+index*4.2,.27)
        displacement = g.vec('SUBTRACT',bend['Color'],(.5,.5,.5))
        centre = g.vec('ADD',(dx,dy,0),g.vec('MULTIPLY',displacement,wiggle))
        offset = g.vec('MULTIPLY',g.vec('SUBTRACT',xy,centre),(1,1,0))
        spread = add(thickness,mul(t,add(.29,mul(burn,.54))))
        dist = g.op('DIVIDE',g.vec('LENGTH',offset),spread)
        tongue = g.ramp(mul(dist,.66),[(0,1),(.40,.84),(.71,.23),(.96,0)],"Moving tongue")
        pocket = g.ramp(bend['Fac'],[(.30,.08),(.45,.25),(.56,.87),(.70,1)],"Hot parcel")
        strength = add(strength,mul(tongue_heat,mul(tongue,pocket)))
    if near:
        # The lower liner is seen against the wall; at intermediate pressure
        # its entrained gas is cooler and the orange wall shows through.
        near_power = _level(g,"Near chamber output",[(587,1),(605,1),(615,.57),
                                                   (631,.57),(640,.87),(659,.87)])
        strength = mul(strength,near_power)
    tint = g.node('ShaderNodeMixRGB',"Rose collar to orange-white exhaust")
    rose = g.ramp(t,[(0,1),(.12,.90),(.32,.26),(.55,0)],"Ionised bore gas")
    tint.inputs[1].default_value = (1,.396,.044,1)
    tint.inputs[2].default_value = (1,.206,.210,1)
    # The flash subsides from rose to warm white at full pressure.
    flash = _level(g,"Ionisation flash",[(587,0),(first-2,0),(first+2,1),
                                         (peak-3,.96),(peak+4,.42),(659,.42)])
    margin = g.ramp(mul(r,.80),[(0,.66),(.36,.75),(.66,1)],"Rose shear layer")
    g.put(mul(rose,mul(flash,margin)),tint.inputs[0])
    if near:
        tint.inputs[1].default_value = (1,.36,.032,1)
    v = g.node('ShaderNodeVolumePrincipled')
    v.inputs['Density'].default_value = 0
    v.inputs['Density Attribute'].default_value = ''
    g.put(strength,v.inputs['Emission Strength'])
    g.put(tint.outputs[0],v.inputs['Emission Color'])
    g.put(v.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Volume'])


def build(cam):
    for label,(first,peak,radius,seed) in STAGES.items():
        bell = bpy.data.objects['anchor:bell_' + label + '.centre']
        start = bell.matrix_world.translation.copy()
        x,y,depth = sr.proj.project(cam,FIRST,start)
        # The fixed engine axes run from the recessed liners down the launch
        # well, towards the low camera. Both physical jets travel the same way.
        end = sr.proj.unproject(cam,FIRST,(x + (5 if label=='far' else -10),860),depth*.64)
        axis = (end-start).normalized()
        ob = sr.geo.box(label.capitalize() + " turbulent exhaust", (WIDTH,WIDTH,LENGTH),
                        start + axis*(LENGTH*.5-.15))
        view = (start - cam.matrix_world.translation).normalized()
        across = axis.cross(view).normalized()
        ob.rotation_euler = Matrix((across,axis.cross(across),axis)).transposed().to_euler()
        ob.parent = bell
        ob.matrix_parent_inverse = bell.matrix_world.inverted()
        _gas(ob,radius,seed,first,peak,label == "near")
        # EEVEE volume emission contributes to the image but needs a lamp to
        # light the ceramic petals. The gas immediately downstream lights them.
        spot = sr.light.point(label + ' combustion spill', start + axis*.39, 90,
                              (1,.38,.12), radius=.38)
        spot.data.volume_factor = .20
        spot.parent = bell
        spot.matrix_parent_inverse = bell.matrix_world.inverted()
        sr.util.add_frame_driver(spot.data,'energy',
                                f"95*(1+.22*sin(frame*.83+{seed})+.12*sin(frame*1.23+{seed}))")


