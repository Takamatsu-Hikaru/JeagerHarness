import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import math
from pathlib import Path

import bpy
from mathutils import Vector

COLLAR_Z = 4922
COLLAR_OFFSET = Vector((21.5, 13.4, 0))
SPINES = (149, 36, -88)
CABLE_RADIUS = 220


def at(radius, degrees, z, tangent=0):
    a = math.radians(degrees)
    return (radius * math.cos(a) - tangent * math.sin(a),
            radius * math.sin(a) + tangent * math.cos(a), z)


def annulus(name, r1, r2, z, height, start, end, material, steps):
    verts, faces = [], []
    for i in range(steps + 1):
        angle = start + (end - start)*i/steps
        verts.extend(at(r, angle, zz) for r, zz in (
            (r1,z), (r2,z), (r2,z+height), (r1,z+height)))
        if i:
            j = 4*i
            for k in range(4):
                n = (k+1) % 4
                faces.append((j-4+k,j+k,j+n,j-4+n))
    faces.extend(((0,1,2,3), tuple(reversed(range(len(verts)-4,len(verts))))))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def guide_fairing(name, a, b, enamel, edge):
    # Stamped shoulders catch sunlight on the inner or outer slope as the
    # viewing angle changes. The narrow gutter remains open between covers.
    profile = ((207,3),(207,7),(211,12),(216,13),(225,11),(231,6),(231,3))
    vertices, faces = [], []
    for i in range(5):
        angle = a+(b-a)*i/4
        vertices.extend(at(r,angle,COLLAR_Z+h) for r,h in profile)
        if i:
            j = i*len(profile)
            for k in range(len(profile)-1):
                faces.append((j-7+k,j+k,j+k+1,j-6+k))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    mesh.materials.append(enamel)
    mesh.materials.append(edge)
    for face in mesh.polygons:
        face.flip()
        face.material_index = int(face.index % 6 == 0)
    obj = bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(obj)


def build_guides(detailed=True):
    existing = set(bpy.context.scene.objects)
    enamel = sr.mat.paint("guide_ivory", (.58,.61,.56), rough=.39, wear=.14)
    liner = sr.mat.paint("guide_rail", (.14,.17,.16), rough=.34, wear=.13)
    black = sr.mat.paint("guide_dark", (.035,.045,.043), rough=.45)
    rope = sr.mat.paint("cable_braid", (.077,.088,.079), rough=.48)
    for sector, a in enumerate(SPINES):
        for lane, (offset,radius) in enumerate(((-8,2.7),(0,3.9),(8,2.7))):
            base = Vector(at(CABLE_RADIUS,a,160,offset))
            shoe = Vector(at(229,a,COLLAR_Z,offset*2.2)) + COLLAR_OFFSET
            sr.geo.tube(f"riser_base_{sector}_{lane}",base,shoe,radius,verts=12,mat=rope)
        # Large open-centred guide bogies, two pale shoulders and the cable clamp.
        for side in (-1,1):
            sr.geo.box(f"guide_shoulder_{sector}_{side}",(71,17,19),
                       at(227,a,COLLAR_Z,side*22),rot=(0,0,a),bevel=2.2,mat=enamel)
        sr.geo.box(f"guide_yoke_{sector}",(21,59,18),at(193,a,COLLAR_Z),
                   rot=(0,0,a),bevel=2,mat=enamel)
        if detailed:
            sr.geo.box(f"guide_outer_crossbar_{sector}",(7,58,6),at(261,a,COLLAR_Z-5),
                       rot=(0,0,a),mat=liner)
            for lane, off in enumerate((-8,0,8)):
                sr.geo.box(f"roller_{sector}_{lane}",(14,7,24),at(220,a,COLLAR_Z+5,off),
                           rot=(0,0,a),bevel=1.2,mat=black)
            for side in (-1,1):
                for r in (201,251):
                    sr.geo.cyl(f"bogie_axle_{sector}_{side}_{r}",7,18,
                               loc=at(r,a,COLLAR_Z+4,side*24),rot=(90,0,a),verts=12,mat=liner)
                for i in range(3):
                    sr.geo.box(f"shoe_{sector}_{side}_{i}", (8,5,1.8),
                               at(201+i*16,a,COLLAR_Z+9.3,side*19),rot=(0,0,a),mat=liner)
                for off in (13,24):
                    sr.geo.tube(f"shoe_piping_{sector}_{side}_{off}",at(190,a,COLLAR_Z+10,side*off),
                                at(245,a,COLLAR_Z+10,side*off),.85,verts=8,mat=liner)
    # Each carriage has an open end exposing the darker structural rail below.
    for sector,(a,b) in enumerate(((42,142),(156,265),(-81,29))):
        annulus(f"guide_lower_flange_{sector}",207,230,COLLAR_Z-9,5,a,b,liner,40)
        annulus(f"guide_web_{sector}",213,226,COLLAR_Z-4,8,a,b,black,40)
        annulus(f"guide_skin_{sector}",209,229,COLLAR_Z+3,3,a,b,enamel,40)
        if detailed:
            for i in range(12):
                q=a+(b-a)*i/12
                guide_fairing(f"fairing_{sector}_{i}",q,q+(b-a)/12-.75,enamel,liner)
                if (i+sector)%5 in (1,3):
                    annulus(f"inspection_lid_{sector}_{i}",212,221,COLLAR_Z+12.8,1.4,
                            q+1.2,q+(b-a)/12-1.3,liner,3)
                for r in (210,227):
                    annulus(f"rail_edge_{sector}_{i}_{r}",r,r+.9,COLLAR_Z+8,1.4,
                            q+.7,q+(b-a)/12-.8,liner,3)
                if i%3==0:
                    annulus(f"guide_pad_{sector}_{i}",207,231,COLLAR_Z+6,3,
                            q+.35,q+1.9,enamel,2)
    for obj in set(bpy.context.scene.objects) - existing:
        if not obj.name.startswith("riser_"):
            obj.location += COLLAR_OFFSET


    return sorted(set(bpy.context.scene.objects) - existing,key=lambda obj:obj.name)
