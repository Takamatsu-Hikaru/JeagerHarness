"""Underside latch and keeper visible as the camera leaves for the L5 close pass."""
import bpy
from mathutils import Vector
import sr

# The underside is viewed at a grazing angle. 31 backward-tracked image corners
# on its beam and latch give a near-horizontal z of -15 to -17 m, with the
# lower keeper extending toward the rear cable pair. Coordinates below are
# hand-traced features at frame 2309, not projected reference textures.
EXIT = 2309
BEAM_Z = -15.7

def build(scene,cam,car):
    scene.frame_set(EXIT)
    mw=cam.matrix_world.copy()
    focal=1280*cam.data.lens/cam.data.sensor_width
    eye=mw.translation
    def on_plane(x,y,z):
        ray=mw.to_3x3()@Vector(((x-640)/focal,(282-y)/focal,-1.))
        return eye+ray*((z-eye.z)/ray.z)
    def finish(obj):
        obj.parent=car
        obj.matrix_parent_inverse=car.matrix_world.inverted()
        hardware.objects.link(obj)
        return obj
    def plate(name, outline, z, thick, mat):
        lower=[on_plane(*p,z) for p in outline]
        top=[p+Vector((0,0,thick)) for p in lower]
        count=len(lower)
        faces=[tuple(range(count))[::-1], tuple(range(count,2*count))]
        faces += [(i,(i+1)%count,(i+1)%count+count,i+count) for i in range(count)]
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(lower+top,[],faces)
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        scene.collection.objects.link(obj)
        obj.data.materials.append(mat)
        edge=obj.modifiers.new("Worn casting edge","BEVEL")
        edge.width=.065
        edge.segments=2
        return finish(obj)
    def rod(name,a,b,z,r,mat):
        return finish(sr.geo.tube(name,on_plane(*a,z),on_plane(*b,z),r,verts=12,mat=mat))
    original=next(o for o in car.children_recursive if o.name.split('.')[0]=='underside_machinery')
    original.hide_render=True
    original.hide_viewport=True
    hardware=bpy.data.collections.new("Exit latch receivers")
    body=sr.mat.hull_grey("Forged latch body",value=.040,wear=.53)
    steel=sr.mat.metal_dark("Exit latch worn steel",rough=.37)
    rim=sr.mat.paint("Exit latch relieved lip",(.32,.36,.31),rough=.35,wear=.22)
    plate("underside_machinery channel",[(566,193),(1060,151),(1064,173),(992,187),(607,211),(567,214)],BEAM_Z,1.1,body)
    plate("underside_machinery upper latch",[(737,170),(750,131),(770,119),(923,110),(947,123),(958,151),(915,170),(780,182)],-16.35,2.6,steel)
    rod("underside_machinery edge return",(576,202),(1058,161),-15.82,.15,rim)
    rod("underside_machinery hinge spindle",(805,129),(897,119),-16.72,.32,rim)
    for x,y in [(755,128),(775,124),(795,124),(910,116),(927,117)]:
        rod("underside_machinery lock lug",(x,y),(x+2,y+20),-16.68,.42,steel)
    keeper=[(806,182),(810,239),(889,234),(889,177)]
    for a,b in zip(keeper,keeper[1:]):
        rod("underside_machinery keeper",a,b,-16.4,.40,steel)
    sr.proj.anchor('keeper.lower_right',on_plane(889,234,-16.4),parent=car)
    for x,y in [(636,194),(739,187),(947,170),(1016,163)]:
        rod("underside_machinery flange pin",(x,y),(x+5,y),-15.94,.24,rim)
    # Polished ram by the near pod. Its top returns diagonally to the sill.
    end=on_plane(551,152,-17.0)
    top=end+Vector((0,0,9.7))
    finish(sr.geo.tube("Exit return cylinder",end,top,1.1,verts=28,mat=steel))
    finish(sr.geo.tube("Exit return lip",end,end+Vector((0,0,.55)),1.15,verts=28,mat=rim))
    finish(sr.geo.tube("Exit return rod",top,top+Vector((0,0,4.6)),.65,verts=24,mat=rim))
    finish(sr.geo.tube("Exit fork stay",top,top+Vector((7,3.7,3.5)),.46,verts=16,mat=rim))
    lamp=sr.light.sun("Reflected strip below latch",(70,0,0),2.3,rgb=(.78,.89,.87),angle_deg=2.0)
    lamp.rotation_euler=Vector((.74,.37,-.24)).to_track_quat('Z','Y').to_euler()
    lamp.light_linking.receiver_collection=hardware
