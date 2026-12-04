"""Shot lighting and the softly defocused point crossing the right pod."""
import math
import bpy
from mathutils import Vector
import sr

SUN_DIR = (-0.57, -0.28, 0.77)
SUN_KEYS = [(2130, 3.5), (2191, 2.2), (2197, .95), (2204, 2.6), (2213, 3.5), (2262, 3.5),
            (2270, 2.1), (2279, .50), (2288, .49), (2309, .52)]
# Different bays of the shaft expose the +Y side successively to direct light.
SIDE_KEYS = [(2260, -52, 0), (2269, -29, 500000), (2275, -56, 150000),
             (2280, 57, 0), (2284, 42, 55000), (2286, 38.5, 320000), (2290, 38, 550000),
             (2296, 28, 760000), (2302, 14, 840000), (2309, 4, 660000)]
SIDE_BOUNCE = .37
BLACK_FLOOR = (.00036,.0058,.0029,1)


def lighting(scene):
    rotation = Vector(SUN_DIR).to_track_quat('Z', 'Y').to_euler()
    sr.look.space(scene, sun_rot_deg=tuple(map(math.degrees, rotation)), key=4, fill=.020,
                  rim=.065, glow=.37, vignette=.19, grain=.009, exposure=-.18)
    tree = scene.node_tree
    grade = tree.nodes["grade_neutral"]
    grade.inputs["Color Lift"].default_value = (.992, 1.018, 1.003, 1)
    for f, energy in SUN_KEYS:
        lamp = bpy.data.objects["look_sun"].data
        lamp.energy = energy
        lamp.keyframe_insert("energy", frame=f)
    # The roof reaches open sunlight past the carrier. Backlight traces the far
    # shoulders while the side facing the lens remains in the shaft's shadow.
    for f,direction in [(2130,SUN_DIR),(2186,SUN_DIR),(2201,(-.35,.75,.63)),
                        (2268,(-.35,.75,.63)),(2278,(-.67,.28,.62))]:
        sun=bpy.data.objects["look_sun"]
        sun.rotation_quaternion=Vector(direction).to_track_quat('Z','Y')
        sun.keyframe_insert("rotation_quaternion",frame=f)
    source = bpy.data.lights.new("Shaft sunlight on side plates", "SPOT")
    source.color = (1, .985, .90)
    source.shadow_soft_size = .46
    source.spot_size = math.radians(52)
    source.spot_blend = .62
    light = bpy.data.objects.new("Sunlit opening in shaft", source)
    scene.collection.objects.link(light)
    light.rotation_euler = Vector((-10, -77, -38)).to_track_quat('-Z','Y').to_euler()
    for f, x, energy in SIDE_KEYS:
        light.location = (x + 10, 91, 43)
        light.keyframe_insert("location", frame=f)
        source.energy = energy
        source.keyframe_insert("energy", frame=f)
    # The lit carrier wall bounces a blue-green wash onto the shaded pod face.
    bounce = sr.light.sun("Carrier wall bounce", (74,0,180), SIDE_BOUNCE,
                          (.58,.78,.78), angle_deg=14)
    bounce.rotation_euler = Vector((0, 1, .40)).to_track_quat('Z','Y').to_euler()
    bounce.data.use_shadow = False
    for f, energy in [(2130,0),(2220,.10),(2270,.15),(2281,SIDE_BOUNCE),(2309,.22)]:
        bounce.data.energy = energy
        bounce.data.keyframe_insert("energy",frame=f)
    # Set the optical black after the contrast curve; otherwise unlit space clips to RGB 0.
    out = tree.nodes["out"]
    grain = out.inputs[0].links[0].from_socket
    floor = tree.nodes.new('CompositorNodeMixRGB')
    floor.name = "Optical black"
    floor.blend_type = 'ADD'
    floor.inputs[0].default_value = 1.
    floor.inputs[2].default_value = BLACK_FLOOR
    tree.links.new(grain,floor.inputs[1])
    soft = tree.nodes.new("CompositorNodeBlur")
    soft.name = "Lens diffusion"
    soft.filter_type = 'GAUSS'
    size = soft.inputs['Size']
    for frame,radius in [(2130,1.45),(2185,1.25),(2196,2.3),(2203,1.45),(2245,1.40),(2309,1.30)]:
        size.default_value = (radius,)*len(size.default_value) if size.type=='VECTOR' else radius
        size.keyframe_insert('default_value',frame=frame)
    tree.links.new(floor.outputs[0],soft.inputs['Image'])
    tree.links.new(soft.outputs[0],out.inputs[0])
    for f, degrees in [(2260,52),(2280,46),(2284,12),(2286,15),(2290,31),(2296,49),(2300,52)]:
        source.spot_size=math.radians(degrees)
        source.keyframe_insert('spot_size',frame=f)
    scene.eevee.motion_blur_max = 96


def soft_point(scene, camera):
    """A small out-of-focus light with a brighter annulus. Emerges at 2298."""
    focal = camera.data.lens * 1280 / camera.data.sensor_width
    depth = 3.
    px = depth / focal
    bpy.ops.mesh.primitive_plane_add(size=56*px)
    disk = bpy.context.object
    disk.name = "Defocused light at right"
    disk.parent = camera
    disk.visible_shadow = False
    for frame, x, y in [(2298,1073.5,227.5),(2301,1072.5,230),(2305,1071.5,231),(2309,1072,231)]:
        disk.location = ((x-640)*px, (282-y)*px, -depth)
        disk.keyframe_insert("location", frame=frame)
    disk.hide_render = True
    disk.keyframe_insert("hide_render", frame=2297)
    disk.hide_render = False
    disk.keyframe_insert("hide_render", frame=2298)
    m = bpy.data.materials.new("Defocused light with bright rim")
    m.use_nodes = True
    m.surface_render_method = 'BLENDED'
    n, link = m.node_tree.nodes, m.node_tree.links.new
    coord = n.new("ShaderNodeTexCoord")
    dist = n.new("ShaderNodeVectorMath")
    dist.operation = 'DISTANCE'
    link(coord.outputs["UV"], dist.inputs[0])
    dist.inputs[1].default_value = (.5,.5,0)
    def ramp(stops):
        node = n.new("ShaderNodeValToRGB")
        r = node.color_ramp
        r.elements.remove(r.elements[1])
        for i,(pos,val) in enumerate(stops):
            element = r.elements[0] if i == 0 else r.elements.new(pos)
            element.position = pos
            element.color = (val,val,val,1.)
        link(dist.outputs["Value"],node.inputs[0])
        return node.outputs["Color"]
    intensity = ramp([(0,.50),(.18,.58),(.25,.82),(.275,1.05),(.32,.48),(.44,.18)])
    coverage = ramp([(0,1),(.265,1),(.293,.91),(.33,.36),(.41,.05),(.47,0)])
    glow = n.new("ShaderNodeEmission")
    glow.inputs["Color"].default_value = (.75,.83,.82,1)
    link(intensity,glow.inputs["Strength"])
    mix = n.new("ShaderNodeMixShader")
    link(coverage,mix.inputs[0])
    link(n.new("ShaderNodeBsdfTransparent").outputs[0],mix.inputs[1])
    link(glow.outputs[0],mix.inputs[2])
    link(mix.outputs[0],n.get("Material Output").inputs["Surface"])
    disk.data.materials.append(m)
    return disk

def mask_belly(root):
    """The slot in the shaft lights the window band; the lower keel remains shaded."""
    excluded=bpy.data.collections.new('Below the lit opening')
    for ob in root.children_recursive:
        if ob.type=='MESH' and ob.name.split('.')[0].startswith(('belly','underside_machinery','pod_C','pod_D','booster_C','booster_D')):
            excluded.objects.link(ob)
    for member in excluded.collection_objects:
        member.light_linking.link_state = 'EXCLUDE'
    bpy.data.objects['Sunlit opening in shaft'].light_linking.receiver_collection = excluded

    # The far pair of pods is behind the sill by the time the camera passes under it.
    # Keep its independent early roof lighting, then let the weak ambient bounce describe it.
    rear=[o for o in root.children_recursive if o.type=='MESH' and
          o.name.split('.')[0].startswith(('pod_C','pod_D','booster_C','booster_D'))]
    in_shadow=bpy.data.collections.new('Rear pair behind sill')
    early_only=bpy.data.collections.new('Far pods in roof sunlight')
    for ob in rear:
        in_shadow.objects.link(ob)
        early_only.objects.link(ob)
    for member in in_shadow.collection_objects:
        member.light_linking.link_state='EXCLUDE'
    for name in ('look_sun','look_rim','Carrier wall bounce'):
        original = bpy.data.objects[name]
        duplicate=original.copy()
        duplicate.data=original.data.copy()
        duplicate.data.animation_data_clear()
        duplicate.name=name+' on rear pair'
        bpy.context.scene.collection.objects.link(duplicate)
        original.light_linking.receiver_collection=in_shadow
        duplicate.light_linking.receiver_collection=early_only
        for frame in sorted({2130,2186,2191,2197,2204,2213,2262,2268,2278,2284,2290,2309}):
            bpy.context.scene.frame_set(frame)
            strength=original.data.energy
            fraction=max(.07,min(1.,(2290-frame)/12.))
            duplicate.data.energy=strength*fraction
            duplicate.data.keyframe_insert('energy',frame=frame)

    near_faces=bpy.data.collections.new('Faces towards the passing station')
    for ob in root.children_recursive:
        if ob.type=='MESH':
            near_faces.objects.link(ob)
    wash=sr.light.sun('Bounce from carrier wall on near shoulder',(0,0,0),.22,
                      rgb=(.56,.78,.74),angle_deg=15)
    wash.rotation_euler=Vector((.49,-.90,.18)).to_track_quat('Z','Y').to_euler()
    wash.data.use_shadow=False
    wash.light_linking.receiver_collection=near_faces
    for f,energy in [(2196,0),(2204,.23),(2224,.32),(2245,.27),(2264,.25),(2274,0)]:
        wash.data.energy=energy
        wash.data.keyframe_insert('energy',frame=f)
