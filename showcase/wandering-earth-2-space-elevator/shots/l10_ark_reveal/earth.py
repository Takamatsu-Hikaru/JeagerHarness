"""Camera-visible hemisphere at astronomical distance, from the two NASA maps.

Run the project venv's python on this file to regenerate the hemisphere atlas.
The atlas stores reflected sunlight and atmospheric scattering in linear RGB.
No source footage is sampled. Actual camera rotation drives the reveal.
"""
import math
import random
import subprocess
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAPS = ROOT / "assets/_downloads/earth"
ATLAS = HERE / "earth_hemisphere.png"
# Station coordinates from solve_earth.py. The reference dolly measures angular
# size much more strongly than absolute range.
EARTH_CENTER = (-128.208, 43096.879, -10668253.5)
EARTH_RADIUS = 2310268.737
SKY_CLIP_END = 24000000
ATLAS_RADIUS = 1.068   # include the scattering halo beyond the surface
ATLAS_RANGE = 2.5      # linear radiance represented by texture white
CELESTIAL_DISTANCE = 11000000
EARTH_VIEW = (11.81, 10.93, 146.46)  # subobserver longitude, latitude, roll
CLOUD_VIEW = (34.54, 21.81, 111.18)  # cloud formation registered independently
PERSPECTIVE_RATIO = .53           # radius / distance to the projection centre


def bake_atlas():
    import cv2
    import numpy as np
    from PIL import Image

    size = 1792
    day = np.asarray(Image.open(MAPS / "world.200407.3x5400x2700.jpg"))
    cloud = np.asarray(Image.open(MAPS / "cloud_combined_8192.tif").convert("L"))
    def view_basis(view):
        lon, lat, roll = np.radians(view)
        east = np.array([-np.sin(lon), np.cos(lon), 0])
        north = np.array([-np.sin(lat)*np.cos(lon), -np.sin(lat)*np.sin(lon), np.cos(lat)])
        return np.stack((np.cos(roll)*east + np.sin(roll)*north,
                         np.cos(roll)*north - np.sin(roll)*east, np.cross(east, north)))
    terrain_basis, cloud_basis = map(view_basis, (EARTH_VIEW, CLOUD_VIEW))
    coords = ((np.arange(size, dtype=np.float32)+.5) / size * 2 - 1) * ATLAS_RADIUS
    result = np.zeros((size, size, 3), dtype=np.uint16)
    # Work in strips so texture reprojection is inexpensive on the shared laptop.
    for start in range(0, size, 64):
        x, y = np.meshgrid(coords, -coords[start:start+64])
        radius = np.hypot(x,y)
        z = np.sqrt(np.maximum(1-radius*radius, 0))
        # A near-side perspective sees a cap smaller than a hemisphere; this
        # changes the spacing of the western Sahara coast and Mediterranean.
        rho = np.clip(radius,0,1)
        theta = np.arcsin(rho)-np.arcsin(PERSPECTIVE_RATIO*rho)
        radial = np.sin(theta)/np.maximum(radius,1.e-8)
        screen = np.stack((x*radial,y*radial,np.cos(theta)), axis=-1)

        def sample(image, basis):
            directions = screen @ basis
            u = .5 + np.arctan2(directions[:,:,1],directions[:,:,0])/(2*np.pi)
            v = .5 - np.arcsin(np.clip(directions[:,:,2],-1,1))/np.pi
            return cv2.remap(image, (u*image.shape[1]-.5).astype('f'),
                             (v*image.shape[0]-.5).astype('f'), cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_WRAP).astype('f') / 255

        swatch = sample(day, terrain_basis)
        # The Blue Marble ocean is nearly black. Add blue light scattered by
        # the water column and maritime haze while keeping the land map visible.
        ocean = np.clip((swatch[:,:,2]-swatch[:,:,0]+.01)*15,0,1)
        surface = np.power(swatch, 2.05)*2.75
        # Dust over the Sahel and Sahara lightens the short wavelengths and
        # softens the ochre/green boundary seen from this slant angle.
        land = 1-ocean
        mineral = np.clip((swatch[:,:,0]-.18)*2.8,0,1)*land
        luma = surface @ np.array([.28,.60,.12])
        surface += mineral[:,:,None]*(.50*(luma[:,:,None]-surface)+[.055,.10,.115])
        surface += ocean[:,:,None]*np.array([.021,.133,.147])
        coverage = np.clip((sample(cloud, cloud_basis)-.035)*1.56,0,1)**1.10
        # Clear Atlantic north of the rim and the broad sunlit cloud shield
        # over the Gulf of Guinea are visible through separate station bays.
        atlantic = np.exp(-(((x+.05)/.46)**2+((y-.70)/.32)**2))
        coverage *= 1-.95*atlantic
        storm = np.exp(-(((x-.60)/.23)**2+((y-.39)/.19)**2)**1.6)
        coverage = np.maximum(coverage,storm*(.60+.40*coverage))
        surface *= 1 + .70*land[:,:,None]*np.exp(-(((x-.66)/.22)**2+((y+.30)/.24)**2))[:,:,None]
        surface = surface*(1-coverage[:,:,None]) + coverage[:,:,None]*[1.84,1.92,1.78]
        incidence = .74*x + .66*y - .095*z
        direct = np.maximum(incidence, 0)**1.22
        twilight = np.clip((incidence+.20)/.24, 0, 1)
        radiance = surface*(.003+.013*twilight+direct)[:,:,None]
        radiance += np.array([.0007,.0023,.0022])*(1-twilight[:,:,None])
        # Slant path through the sunlit air column. The thin outer contribution
        # decays over approximately 6 px in the 1280 px reference frame.
        sunward = np.maximum(.78*x+.57*y+.13,0)**.70
        grazing = (1-z)**5
        radiance += (grazing*sunward)[:,:,None]*[.18,.47,.48]
        halo = sunward*np.exp(-np.maximum(radius-1,0)*105)
        radiance = np.where((radius<=1)[:,:,None],radiance,halo[:,:,None]*[.034,.25,.26])
        encoded = np.clip(radiance/ATLAS_RANGE,0,1)
        result[start:start+64] = np.round(encoded[:,:,::-1]*65535).astype(np.uint16)
    if not cv2.imwrite(str(ATLAS),result,[cv2.IMWRITE_PNG_COMPRESSION,6]):
        raise RuntimeError("Failed to write NASA hemisphere atlas")


def mesh_object(scene, name, vertices, faces, parent):
    import bpy
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    obj.parent = parent
    obj.visible_shadow = False
    return obj


def emissive_material(name):
    import bpy
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    emission = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(emission.outputs[0],out.inputs['Surface'])
    return mat, emission


def celestial_frame(scene, camera):
    import bpy
    frame = scene.frame_current
    scene.frame_set(scene.frame_end)
    anchor = bpy.data.objects.new("Celestial directions at last frame",None)
    scene.collection.objects.link(anchor)
    anchor.rotation_mode = 'QUATERNION'
    anchor.rotation_quaternion = camera.matrix_world.to_quaternion()
    anchor.location = camera.matrix_world.translation
    scene.frame_set(frame)
    return anchor


def add_earth(scene, layout=False):
    """Construct the fixed globe. The original NASA atlas covers its near cap."""
    import bpy
    from mathutils import Matrix, Vector
    import sr

    # These only orient the mapped prime meridian and hemisphere. Mesh vertices
    # are in globe-local coordinates and the world transform never changes.
    observer = Vector((15.183, -3.301, 7140.541))
    centre = Vector(EARTH_CENTER)
    facing = (observer-centre).normalized()
    up = Vector((0,1,0))
    right = up.cross(facing).normalized()
    up = facing.cross(right).normalized()
    pose = Matrix((right,up,facing)).transposed().to_quaternion()
    distance = (observer-centre).length
    limb_angle = math.acos(EARTH_RADIUS/distance)
    limb_plane_z = EARTH_RADIUS*math.cos(limb_angle)
    limb_ring_radius = EARTH_RADIUS*math.sin(limb_angle)
    limb_slope = limb_ring_radius/(distance-limb_plane_z)
    meridians = 192
    vertices = [(0,0,EARTH_RADIUS)]
    texcoords = [(.5,.5)]
    faces = []
    def ring(r,z,uv_rad,previous):
        start = len(vertices)
        for j in range(meridians):
            angle = 2*math.pi*j/meridians
            x,y = math.cos(angle),math.sin(angle)
            vertices.append((r*x,r*y,z))
            texcoords.append((.5+.5*uv_rad*x/ATLAS_RADIUS,.5+.5*uv_rad*y/ATLAS_RADIUS))
        for j in range(meridians):
            k=(j+1)%meridians
            if previous == 0:
                face=(0,start+j,start+k)
            else:
                face=(previous+j,start+j,start+k,previous+k)
            faces.append(face)
        return start
    previous = 0
    # Include the exact tangent latitude as a mesh ring, then close the sphere.
    for start,end,count in ((0,limb_angle,48),(limb_angle,math.pi,40)):
        for i in range(1,count+1):
            if end==math.pi and i==count:
                pole=len(vertices)
                vertices.append((0,0,-EARTH_RADIUS))
                texcoords.append((.5,.5))
                faces.extend((previous+j,pole,previous+(j+1)%meridians) for j in range(meridians))
                break
            theta = start+(end-start)*i/count
            r,z = EARTH_RADIUS*math.sin(theta),EARTH_RADIUS*math.cos(theta)
            previous=ring(r,z,r/(distance-z)/limb_slope,previous)
        if start==0:
            tangent=previous
    if not layout:
        for factor in (1.004,1.013,1.032,ATLAS_RADIUS):
            tangent=ring(limb_ring_radius*factor,limb_plane_z,factor,tangent)
    globe = mesh_object(scene,'layout_globe' if layout else 'Earth | Blue Marble and global cloud composite',
                        vertices, faces, None)
    globe.location = centre
    globe.rotation_mode = 'QUATERNION'
    globe.rotation_quaternion = pose
    sr.proj.anchor("earth.center",centre)
    if layout:
        globe.data.materials.append(sr.mat.emit("layout_ocean",(.04,.15,.19),1))
        return
    if not ATLAS.is_file():
        subprocess.run([str(ROOT/'.venv/Scripts/python.exe'),str(Path(__file__).resolve())],check=True)
    uv = globe.data.uv_layers.new()
    for loop in globe.data.loops:
        uv.data[loop.index].uv = texcoords[loop.vertex_index]
    mat, emission = emissive_material("Earth reflected sunlight and limb scattering")
    image = mat.node_tree.nodes.new('ShaderNodeTexImage')
    image.image = bpy.data.images.load(str(ATLAS),check_existing=True)
    image.image.colorspace_settings.name = 'Non-Color'
    image.extension = 'EXTEND'
    mat.node_tree.links.new(image.outputs['Color'],emission.inputs['Color'])
    emission.inputs['Strength'].default_value = ATLAS_RANGE
    globe.data.materials.append(mat)


def add_stars(scene, anchor, scale):
    rng = random.Random(5081)
    verts, faces, color_indices = [], [], []
    # Cover all celestial directions sampled by the pitched and rolling camera.
    for _ in range(605):
        x,y = rng.uniform(-1450,1450),rng.uniform(-1450,1450)
        r = rng.uniform(.45,1.55)
        first = len(verts)
        for j in range(8):
            a = 2*math.pi*j/8
            verts.append(((x+r*math.cos(a))*scale,(y+r*math.sin(a))*scale,0))
        faces.append(tuple(range(first,first+8)))
        color_indices.append(rng.choices([0,1,2],weights=[.70,.24,.06])[0])
    obj = mesh_object(scene,'Distant stellar field',verts,faces,anchor)
    obj.scale = (1.5,1.5,1.5)
    obj.location.z = -1.5*CELESTIAL_DISTANCE
    for i,strength in enumerate((.10,.35,.93)):
        mat, emission = emissive_material(f'Stellar magnitude {i}')
        emission.inputs['Color'].default_value = (.83,.89,.86,1)
        emission.inputs['Strength'].default_value = strength
        obj.data.materials.append(mat)
    for face,index in zip(obj.data.polygons,color_indices):
        face.material_index = index


def add_moon(scene, camera, scale, name, position, intensities):
    import bpy
    depth = CELESTIAL_DISTANCE*.66
    s = scale*.66
    rings = ((0,.39),(10,.40),(14.5,.50),(16.4,.41),(17.5,.12),(20,.020),(24,0))
    vertices = [(0,0,0)]
    intensity = [rings[0][1]]
    faces = []
    steps = 48
    for i,(r,value) in enumerate(rings[1:]):
        for j in range(steps):
            a = 2*math.pi*j/steps
            vertices.append((s*r*math.cos(a),s*r*math.sin(a),0))
            intensity.append(value)
            k = 1+i*steps+j
            n = 1+i*steps+(j+1)%steps
            faces.append((0,k,n) if i==0 else (k-steps,k,n,n-steps))
    obj = mesh_object(scene,name,vertices,faces,None)
    from mathutils import Vector
    keep = scene.frame_current
    frame,x,y = position
    scene.frame_set(frame)
    obj.location = camera.matrix_world @ Vector(((x-640)*s,(282-y)*s,-depth))
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = camera.matrix_world.to_quaternion()
    scene.frame_set(keep)
    color = obj.data.color_attributes.new(name='Moon radiance',type='FLOAT_COLOR',domain='POINT')
    for point,value in zip(color.data,intensity):
        point.color = (value*.88,value*.93,value,1)
    mat, emission = emissive_material('Lunar disc and halo')
    nt = mat.node_tree
    att = nt.nodes.new('ShaderNodeVertexColor')
    att.layer_name = 'Moon radiance'
    nt.links.new(att.outputs['Color'],emission.inputs['Color'])
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(nt.nodes.new('ShaderNodeBsdfTransparent').outputs[0],add.inputs[0])
    nt.links.new(emission.outputs[0],add.inputs[1])
    nt.links.new(add.outputs[0],next(node for node in nt.nodes if node.type=='OUTPUT_MATERIAL').inputs[0])
    mat.surface_render_method = 'BLENDED'
    obj.data.materials.append(mat)
    for f,brightness in intensities:
        emission.inputs['Strength'].default_value = brightness
        emission.inputs['Strength'].keyframe_insert('default_value',frame=f)


def build_environment(scene, camera):
    scale = CELESTIAL_DISTANCE*camera.data.sensor_width/(1280*camera.data.lens)
    anchor = celestial_frame(scene,camera)
    add_earth(scene)
    add_stars(scene,anchor,scale)
    # The footage shows two stationary luminous discs on separate sightlines;
    # the first crosses the terrestrial limb, the second appears in open space.
    add_moon(scene,camera,scale,'Luminous disc at terrestrial limb',(3286,1043,324),
             ((3090,0),(3281,0),(3282,.90),(3286,.90),(3292,.24),(3299,0)))
    add_moon(scene,camera,scale,'Luminous disc in open space',(3314,1152,96),
             ((3090,0),(3309,0),(3310,.89),(3318,.89),(3321,.65)))


if __name__=='__main__':
    bake_atlas()
