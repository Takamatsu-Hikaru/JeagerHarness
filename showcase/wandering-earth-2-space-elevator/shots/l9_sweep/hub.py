"""Service equipment on the three axial heads and inside the elevator well."""
import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import bpy
from assets.ark_disc.build import Batch, polar


def build_hub_services(station):
    # In the 3066 view the ochre markings sit on exposed white aprons.
    # Behind each apron an offset clamp and two long outriggers rise into
    # the cable bundle. Keep the marked halves of the existing heads exposed.
    m = Batch("Hub | cable tensioners, inspection galleries and drive shoes")
    enamel, alloy, iron, gasket, ochre = range(5)
    for angle, side, reach, height in ((149,1,438,550),(36,-1,471,535),(-88,1,460,564)):
        m.box(247,-19,angle,499,48,49,14,iron,6)
        for t in (-38,-5):
            m.box(247,t,angle,516,63,12,24,enamel,5)
            m.axial(219,274,angle,t,530,4,alloy)
        shoe = polar(221,angle,height,-21)
        m.beam(polar(242,angle,505,-22),shoe,12,iron,10)
        m.beam(shoe,polar(211,angle,height+13,-20),14,alloy,10)
        for off in (-60,55):
            foot = polar(reach,angle,303,off*1.44)
            elbow = polar(292,angle,493,off)
            tip = polar(241,angle,height-4,off*.8)
            m.beam(foot,elbow,5.2,enamel,6)
            m.beam(elbow,tip,6.5,alloy,8)
            m.beam(elbow,polar(274,angle,466,off*.61),3.0,iron)
            m.beam(foot,foot.lerp(elbow,.50),7.1,alloy,10)
            m.beam(foot.lerp(elbow,.50),foot.lerp(elbow,.55),8.3,gasket,10)
            m.box(293,off,angle,493,24,15,13,ochre,3)
        for i in range(4):
            m.box(277+i*13,side*(55+i*3),angle,492,10,18,7,alloy,2)
    # In the same view the bearing is mostly in shadow. Stepped housings
    # and short, uneven runs of catwalk catch light on just part of its lip.
    for a,b,z in ((-62,-29,78),(-16,3,57),(32,80,84),(117,133,68),
                  (152,181,66),(209,248,95),(267,275,59)):
        bays = max(2,round((b-a)/7))
        m.wedge(167,193,a,b,z,8,enamel,bays,2)
        m.arc(172,a,b,z+14,1.8,alloy,bays)
        for i in range(bays):
            t = a+(b-a)*(i+.5)/bays
            m.beam(polar(195,t,30),polar(169,t,z),4.3,iron)
            if i%2==0:
                m.box(179,0,t,z+11,13,9,9,alloy,2)
        m.box(186,0,b,z-2,28,17,19,iron,3)
    # The film has broken reflections on drive arms beside the dark spindle.
    for a,r in ((13,136),(158,112),(284,149)):
        m.axial(49,r,a,-6,-24,5.5,alloy)
        m.axial(r-28,r+5,a,-6,-24,8.2,enamel)
        m.box(r+5,0,a,-19,19,25,15,iron,4)
    m.wedge(25,35,12,141,-28,9,alloy,12,2)
    m.beam(polar(0,0,-21),polar(0,0,-15),6.3,enamel,16)
    mesh = bpy.data.meshes.new(m.name)
    mesh.from_pydata(m.vertices, [], m.faces)
    for name in ("Ceramic armour","Bright anodized girders","Structural steel",
                 "Cable and expansion joints","Foil ochre"):
        mesh.materials.append(bpy.data.materials["Ark | " + name])
    mesh.polygons.foreach_set("material_index", m.mats)
    mesh.update()
    obj = bpy.data.objects.new(m.name,mesh)
    station.users_collection[0].objects.link(obj)
    obj.parent = station
