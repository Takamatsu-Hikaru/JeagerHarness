"""Shadow from the overhead guideway moving across the carriers and ventral cases."""
import json,math
import bpy
from mathutils import Quaternion,Vector
def carrier_shadows(scene,here):
    def use_sun(f,xyz):
        sun=scene.objects.get('look_sun')
        q=(-Vector(xyz)).to_track_quat('-Z','Y')
        if use_sun.prev:q.make_compatible(use_sun.prev)
        use_sun.prev=q.copy();sun.rotation_quaternion=q;sun.keyframe_insert('rotation_quaternion',frame=f)
    use_sun.prev=None
    poses=json.loads((here/'tools/subject_poses.json').read_text())
    base=scene.objects['look_sun'].rotation_quaternion@Vector((0,0,1))
    for f in (2310,2320,2330,2340,2350,2354,2355,2356,2364,2374,2380,2390,2400,2415):
        p=poses['case_far' if f<2355 else 'case_near'][f-2310]
        q=Quaternion((p[6],*p[3:6]))
        direction=q@Vector((.52,-.85,.49))
        mix=min(1,max(0,(f-2380)/34))
        use_sun(f,direction.lerp(base,mix))
    # Object tint controls how much of each diffuse surface lies in the passing equipment shadow.
    # Geometry remains lit by the scene sun with contact and cast shadows.
    sun=scene.objects['look_sun'].data
    for f,val in [(2310,False),(2344,False),(2345,True)]:
        sun.use_shadow=val;sun.keyframe_insert('use_shadow',frame=f)
    data=bpy.data.lights.new('Carriage underside reflection','SUN')
    data.use_shadow=False;data.color=(.83,.90,.85)
    bounce=bpy.data.objects.new(data.name,data);scene.collection.objects.link(bounce)
    bounce.rotation_mode='QUATERNION'
    for f,e in [(2310,.75),(2320,.75),(2340,.85),(2354,.60),(2366,.22),(2375,0)]:
        cp=poses['case_near'][f-2310];rot=Quaternion((cp[6],*cp[3:6]))
        bounce.rotation_quaternion=(rot@Vector((0,0,1))).to_track_quat('-Z','Y')
        bounce.keyframe_insert('rotation_quaternion',frame=f)
        data.energy=e;data.keyframe_insert('energy',frame=f)
    originals={}
    def shadowable(mat,suit):
        key=(mat.name,suit)
        if key in originals:return originals[key]
        m=mat.copy();m.name=mat.name+' | guideway shade';tree=m.node_tree
        p=next((n for n in tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if p:
            base=p.inputs['Base Color'];prior=base.links[0].from_socket if base.is_linked else None
            tint=tree.nodes.new('ShaderNodeObjectInfo')
            mix=tree.nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
            if prior:tree.links.new(prior,mix.inputs[1])
            else:mix.inputs[1].default_value=base.default_value
            tree.links.new(tint.outputs['Color'],mix.inputs[2]);tree.links.new(mix.outputs[0],base)
            if suit:
                # Shadow rises from the outer thigh onto the visor as the worker passes under the beam.
                coord=tree.nodes.new('ShaderNodeTexCoord');axis=tree.nodes.new('ShaderNodeSeparateXYZ')
                tree.links.new(coord.outputs['Generated'],axis.inputs[0])
                ramp=tree.nodes.new('ShaderNodeValToRGB')
                ramp.color_ramp.elements[0].position=.52;ramp.color_ramp.elements[0].color=(1,1,1,1)
                ramp.color_ramp.elements[1].position=.74;ramp.color_ramp.elements[1].color=(.28,.30,.29,1)
                tree.links.new(axis.outputs['Z'],ramp.inputs[0])
                top=tree.nodes.new('ShaderNodeMixRGB');top.blend_type='MULTIPLY';top.inputs[0].default_value=1
                tree.links.new(mix.outputs[0],top.inputs[1]);tree.links.new(ramp.outputs[0],top.inputs[2])
                tree.links.new(top.outputs[0],base)
        originals[key]=m;return m
    for ob in scene.objects:
        if ob.type!='MESH':continue
        if ob.name.startswith('Operator follow'):
            profile=[(2310,.48),(2415,.60),(2430,.64),(2452,.62),(2462,.38),(2470,.19),(2474,.16)]
        elif ob.name.startswith('Operator near'):
            profile=[(2310,.48),(2360,.42),(2380,.64),(2400,.62),(2416,.31),(2430,.22)]
        elif ob.name.startswith('Operator distant'):profile=[(2310,.24)]
        elif 'Paired lockers | far' in ob.name:
            profile=[(2310,.28),(2320,.28),(2331,.72),(2343,.86),(2350,.20),(2355,.08),(2365,.08),(2376,.70),(2400,.55)]
        elif 'Following rig, small case' in ob.name:
            profile=[(2310,.57),(2420,.45),(2430,.24 if ' A' in ob.name else .065),(2440,.14),(2452,.05)]
        else:continue
        for slot in ob.material_slots:
            if slot.material:
                old=slot.material;slot.link='OBJECT';slot.material=shadowable(old,'operator' in ob.name)
        for f,value in profile:
            if ob.name.endswith('| operator'):
                value*=1.22 if f<2460 else 1.75
            ob.color=(value,value,value,1);ob.keyframe_insert('color',frame=f)
