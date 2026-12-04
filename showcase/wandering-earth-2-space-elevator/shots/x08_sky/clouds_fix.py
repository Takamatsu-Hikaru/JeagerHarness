"""Distant cumulus for the fixed observation point of x08.

The two working channels of the sky lookup are opacity and mean direct sunlight through
a volume. Build it with the project Python; no reference images enter the calculation.
The shader samples it by world direction and mixes scattering with the daylight sky.
"""
import math
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
FIELD = HERE / "tex" / "cumulus_optics.png"
A0, A1, E0, E1 = -89.0, 39.0, -11.0, 101.0
PIXELS_PER_DEGREE = 14
# Bulk eastward and downward apparent drift of the distant cloud field (degrees/frame).
WIND_A, WIND_E = .70, -.33
START_FRAME = 1069
CLOUD_SHADE = (.82, 1.28, 1.44)
CLOUD_SUN = (6.7, 6.9, 6.45)

# Longitude about the camera's pitch axis, elevation, and half-axes of each bank.
# The low eastern bank and isolated western tuft are visible before the camera tilts.
# The higher layer has a west bank, a large broken eastern wall and an opening between.
BANKS = (
    (-28, -3, 17, 4), (-10, -2, 16, 4), (5, -1, 11, 5),
    (21, 2.5, 14, 5.4), (30, 5.7, 14, 5.5), (17, 5.9, 6.8, 3.5),
    (-20, 21.0, 7.5, 2.4), (-25, 19.0, 3.5, 1.9),
    # Fragmented horizon bank crossing the western side during the middle of the tilt.
    (-57, 46.7, 11.0, 5.5), (-51, 49.4, 12, 4.6), (-42, 47.2, 9.5, 3.8),
    (-35.5, 45.3, 5.0, 2.3), (-40, 54.3, 4.1, 2.0), (-49, 56, 4.5, 2.9),
    # Long wall, running diagonally from the receding low shelf into the right skyline.
    (-11, 53, 15, 6.3), (-3.5, 57, 13, 8), (-14, 62, 14, 9.4),
    (-24.5, 64.9, 12.8, 8.2), (-32.3, 63.8, 7.2, 5),
    (-32, 72.5, 9.0, 7.8), (-24, 77.8, 6, 6), (-12, 75, 14, 12),
    (-29.5, 88, 14.5, 12.4), (-37, 85.4, 8, 6.4),
    # High, sunlit western tower with a gap before its isolated crown.
    (-64.5, 73.9, 8.1, 5.8), (-59.7, 76.0, 8.5, 4.4),
    (-66.7, 78.6, 5.1, 3.8), (-62.2, 87.7, 4.5, 3.2),
    (-53, 86, 4.4, 2.4), (-83, 61, 6.2, 5),

)


def bake_field(path=FIELD):
    import cv2
    import numpy as np

    cv2.setNumThreads(2)
    rng = np.random.default_rng(87215)
    width = int((A1 - A0) * PIXELS_PER_DEGREE)
    height = int((E1 - E0) * PIXELS_PER_DEGREE)
    depth_min, step, count = -13.0, 0.40, 66
    px = PIXELS_PER_DEGREE
    # A bank is a union of irregularly interlocking ellipsoids at different depths.
    lobes = []
    for az, el, w, h in BANKS:
        d = rng.uniform(-2.0, 3.3)
        lobes.append((az, el - .15*h, d, .74*w, .53*h, min(h, 7.5)))
        for x in np.linspace(-.76, .76, 7):
            ball = h*rng.uniform(.29, .86)*(1-.36*abs(x))
            lobes.append((az + w*(x + rng.uniform(-.09,.09)),
                          el + h*(rng.uniform(-.47,.65) + .15*(1-abs(x))),
                          d+rng.uniform(-2.5,2), ball*rng.uniform(1.0,1.5),
                          ball, ball*rng.uniform(.74,1.55)))
        for _ in range(12):
            x = rng.uniform(-.97, .97)
            ball = h*rng.uniform(.17,.42)
            lobes.append((az+w*x, el+h*rng.uniform(-.49,.74)*(1-.40*abs(x)),
                          d+rng.uniform(-2.0,2.6), ball*1.45, ball, ball*1.25))

    footprints = []
    for az, el, d, sx, sz, sy in lobes:
        # Keep a generous margin outside each lobe for multi-octave density erosion.
        xa = max(0, int((az - 1.8*sx - A0)*px))
        xb = min(width, math.ceil((az + 1.8*sx - A0)*px))
        za = max(0, int((el - 1.8*sz - E0)*px))
        zb = min(height, math.ceil((el + 1.8*sz - E0)*px))
        if xa >= xb or za >= zb:
            continue
        x = (A0 + (np.arange(xa,xb,dtype='f')+.5)/px - az)/sx
        z = (E0 + (np.arange(za,zb,dtype='f')+.5)/px - el)/sz
        q = z[:,None]**2 + x[None,:]**2
        footprints.append((np.s_[za:zb,xa:xb], d, sy, q))

    # Tricubic spatial noise at six scales; z-slices of the random lattice interpolate
    # continuously along the line of sight too, so illuminated surfaces wrap the puffs.
    octaves = []
    for spacing, amplitude in ((7.5,.42),(3.5,.34),(1.7,.24),(.82,.15),(.40,.085),(.18,.041)):
        dims = (math.ceil(count*step/spacing)+2,
                max(3,math.ceil((E1-E0)/spacing)), max(3,math.ceil((A1-A0)/spacing)))
        octaves.append((spacing, amplitude, rng.standard_normal(dims, dtype=np.float32)))

    transmission = np.ones((height,width),np.float32)
    sunlight = np.zeros_like(transmission)
    shadow_depth = np.zeros_like(transmission)
    # A sun ray samples the preceding integration slice to the upper left.
    shadow_shift = np.float32([[1,0,step*px*.57], [0,1,-step*px*1.34]])
    for i in range(count):
        d = depth_min + i*step
        signed = np.full_like(transmission,-2.25)
        for bounds, centre, radius, q in footprints:
            yd = (d-centre)/radius
            if abs(yd) < 1.8:
                np.maximum(signed[bounds], 1-q-yd*yd, out=signed[bounds])
        for spacing, amp, noise in octaves:
            t = i*step/spacing
            k = int(t)
            w = t-k
            w = w*w*(3-2*w)
            coarse = noise[k]*(1-w) + noise[k+1]*w
            signed += amp*cv2.resize(coarse,(width,height),interpolation=cv2.INTER_CUBIC)
        density = np.maximum(signed-.035,0)
        tau = np.minimum(density*density*2.7,3.0)*step
        intercepted = transmission*(-np.expm1(-tau))
        shadow_depth = cv2.warpAffine(shadow_depth, shadow_shift, (width,height))
        # Integrate sun attenuation independently of view attenuation.
        direct = np.exp(-1.72*(shadow_depth + tau*.88))
        sunlight += intercepted*direct
        transmission -= intercepted
        shadow_depth += tau
    opacity = 1-transmission
    mean_sun = sunlight/np.maximum(opacity,1e-6)
    # File is numerical data with linear channels. The chart origin is the lower left.
    data = np.stack((np.zeros_like(opacity), mean_sun, opacity), axis=-1)
    path.parent.mkdir(parents=True,exist_ok=True)
    if not cv2.imwrite(str(path),(np.clip(data[::-1],0,1)*65535+.5).astype(np.uint16)):
        raise IOError(f"Cannot write cloud optical field {path}")


def setup_clouds(scene):
    import bpy

    if not FIELD.exists():
        python = HERE.parents[1] / ".venv" / "Scripts" / "python.exe"
        subprocess.run([str(python), str(Path(__file__).resolve())], check=True)
    tree = scene.world.node_tree
    bg = next(n for n in tree.nodes if n.type == 'BACKGROUND')
    sky = bg.inputs["Color"].links[0].from_socket

    def node(kind, label):
        n = tree.nodes.new(kind)
        n.label = label
        return n

    def math_node(op, a, b=None):
        n = node("ShaderNodeMath", op)
        n.operation = op
        for i, val in enumerate((a,b)):
            if val is None:
                continue
            if isinstance(val,(int,float)):
                n.inputs[i].default_value = val
            else:
                tree.links.new(val,n.inputs[i])
        return n.outputs[0]

    def unit_coord(angle, start, end, drift):
        # One continuous advection for the entire layer, independent of the camera.
        offset = node("ShaderNodeValue", "Cloud drift from prevailing wind")
        fc = offset.outputs[0].driver_add("default_value")
        fc.driver.expression = f"({-start} - ({drift})*(frame-{START_FRAME})) / {end-start}"
        return math_node('ADD',math_node('MULTIPLY',angle,180/math.pi/(end-start)),
                         offset.outputs[0])

    coords = node("ShaderNodeTexCoord","World direction")
    separate = node("ShaderNodeSeparateXYZ","Pitch cylinder")
    tree.links.new(coords.outputs["Generated"],separate.inputs[0])
    x,y,z = separate.outputs[:3]
    az = math_node('ARCSINE', x)
    el = math_node('ARCTAN2', z, y)
    uv = node("ShaderNodeCombineXYZ","Angular lookup coordinates")
    tree.links.new(unit_coord(az,A0,A1,WIND_A),uv.inputs[0])
    tree.links.new(unit_coord(el,E0,E1,WIND_E),uv.inputs[1])
    lookup = node("ShaderNodeTexImage","Integrated cumulus density and sunlight")
    lookup.image = bpy.data.images.load(str(FIELD),check_existing=True)
    lookup.image.colorspace_settings.name = 'Non-Color'
    lookup.extension = 'CLIP'
    tree.links.new(uv.outputs[0],lookup.inputs[0])
    channels = node("ShaderNodeSeparateColor","Opacity and sun exposure")
    tree.links.new(lookup.outputs["Color"],channels.inputs[0])
    scattering = node("ShaderNodeMixRGB","Cool skylight and warm direct light")
    scattering.inputs[1].default_value = (*CLOUD_SHADE,1)
    scattering.inputs[2].default_value = (*CLOUD_SUN,1)
    tree.links.new(channels.outputs[1],scattering.inputs[0])
    final = node("ShaderNodeMixRGB","Scattering over the daylight sky")
    tree.links.new(channels.outputs[0],final.inputs[0])
    tree.links.new(sky,final.inputs[1])
    tree.links.new(scattering.outputs[0],final.inputs[2])
    tree.links.new(final.outputs[0],bg.inputs["Color"])


if __name__ == '__main__':
    bake_field()
