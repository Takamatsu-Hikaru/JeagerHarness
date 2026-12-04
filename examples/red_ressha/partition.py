"""Partition actual middle-car geometry at the observed folding seam.

The first part of the striped middle section moves with the front car, visible
in the user's 2026-11-05 step photos 4/5/7. Preserve straight-state world space.
"""
import bpy
from mathutils import Vector
from geometry import box

def front_section(mid,joint,cut=36.0):
    bpy.context.view_layer.update()
    candidates=[o for o in mid.children_recursive if o.type in ('MESH','CURVE')]
    moved=[];split=[]
    # A narrow seam is real geometry; avoid coplanar doubled faces.
    for obj in candidates:
        local=mid.matrix_world.inverted() @ obj.matrix_world
        xs=[(local @ Vector(p)).x for p in obj.bound_box]
        if min(xs)>=cut-.06:continue
        world=obj.matrix_world.copy()
        if max(xs)<=cut+.06:
            obj.parent=joint;obj.matrix_basis=joint.matrix_world.inverted() @ world
            obj['rigid_component']='front middle subsection';moved.append(obj.name)
            continue
        bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
        # Evaluated mesh retains native curves, bevels and original materials.
        deps=bpy.context.evaluated_depsgraph_get()
        data=bpy.data.meshes.new_from_object(obj.evaluated_get(deps),depsgraph=deps,preserve_all_data_layers=True)
        old_name=obj.name;parent=obj.parent;basis=obj.matrix_basis.copy()
        new=bpy.data.objects.new(old_name+' fixed section',data);bpy.context.collection.objects.link(new)
        new.parent=parent;new.matrix_basis=basis
        bpy.data.objects.remove(obj,do_unlink=True)
        moving=new.copy();moving.data=data.copy();moving.name=old_name+' moving section';bpy.context.collection.objects.link(moving)
        for part,plane,operation in [(moving,cut-.06,'INTERSECT'),(new,cut+.06,'DIFFERENCE')]:
            cutter=box('temporary section boundary',(plane-250,0,0),(500,500,500),'scarlet',mid,0)
            bpy.context.view_layer.update();bpy.context.view_layer.objects.active=part
            mod=part.modifiers.new('physical seam','BOOLEAN');mod.object=cutter;mod.operation=operation;mod.solver='EXACT'
            bpy.ops.object.modifier_apply(modifier=mod.name);bpy.data.objects.remove(cutter,do_unlink=True)
        moving.parent=joint;moving.matrix_basis=joint.matrix_world.inverted() @ world
        moving['rigid_component']='front middle subsection';split.append(old_name)
    joint['observed_seam']='user step photographs 4,5,7: first middle-car stripe subsection follows front fold'
    joint['partition_moved_count']=len(moved);joint['partition_split_count']=len(split)
