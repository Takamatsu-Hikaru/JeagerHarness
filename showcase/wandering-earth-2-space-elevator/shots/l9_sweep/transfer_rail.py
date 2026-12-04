import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import json
from pathlib import Path

import bpy
from mathutils import Vector


def mount(cabin, station, metal):
    fit = json.loads(Path(__file__).with_name("transfer_rail.json").read_text())
    scale = fit["scale"]
    points = [Vector(p) for p in fit["samples"]]
    curve = bpy.data.curves.new("Transfer guide centreline", "CURVE")
    curve.dimensions = '3D'
    curve.twist_mode = 'Z_UP'
    spline = curve.splines.new('POLY')
    spline.points.add(len(points) - 1)
    for point, pos in zip(spline.points, points):
        point.co = (*pos, 1)
    guide = bpy.data.objects.new("Transfer rail datum", curve)
    bpy.context.scene.collection.objects.link(guide)
    guide.parent = station

    # The same centreline defines both fixed steel heads and the guided bogie.
    # Each runner's lower face is tangent to the crown of its rail.
    heads = bpy.data.curves.new("Transfer running surfaces", 'CURVE')
    heads.dimensions = '3D'
    heads.resolution_u = 1
    heads.bevel_depth = .55
    heads.bevel_resolution = 1
    heads.materials.append(metal)
    for lateral in (-3.3*scale, 3.3*scale):
        rail = heads.splines.new('POLY')
        rail.points.add(len(points)-1)
        for i, p in enumerate(points):
            back = (points[max(0,i-1)] - points[min(i+1,len(points)-1)]).normalized()
            side = Vector((0,0,1)).cross(back).normalized()
            up = back.cross(side)
            rail.points[i].co = (*(p + lateral*side - .55*up), 1)
    steel = bpy.data.objects.new("Transfer rail heads", heads)
    bpy.context.scene.collection.objects.link(steel)
    steel.parent = station
    # Seat the approach and return on the existing upper and lower chords of
    # the Ark rim. Both heads share a fixed yoke over each attachment.
    inner = min(range(len(points)), key=lambda i: points[i].xy.length)
    for radius, height in ((788,-8),(985,-20)):
        for branch in (range(1,inner), range(inner,len(points)-1)):
            i = min(branch, key=lambda j: abs(points[j].xy.length-radius))
            centre = points[i]
            back = (points[i-1]-points[i+1]).normalized()
            side = Vector((0,0,1)).cross(back).normalized()
            up = back.cross(side)
            pad = centre-1.2*up
            foot = Vector((*centre.xy.normalized()*radius,height))
            for sign in (-1,1):
                seat = pad + sign*3.3*scale*side
                sr.geo.tube("Transfer rail yoke", pad, seat, .65, 6, metal).parent = station
                sr.geo.tube("Transfer rail stay", foot, seat, .75, 6, metal).parent = station

    bogie = bpy.data.objects.new("Transfer cabin bogie", None)
    bpy.context.scene.collection.objects.link(bogie)
    follow = bogie.constraints.new('FOLLOW_PATH')
    follow.target = guide
    follow.use_fixed_location = True
    follow.use_curve_follow = True
    follow.forward_axis = 'TRACK_NEGATIVE_Z'
    follow.up_axis = 'UP_Y'
    cabin.parent = bogie
    cabin.scale = (scale,)*3
    cabin.location = (0, 2.745*scale, 2*scale)
    for f, distance, slope in fit['keys']:
        follow.offset_factor = distance/fit['length']
        follow.keyframe_insert(data_path="offset_factor", frame=f, group="Rail travel")
    fc = bogie.animation_data.action.fcurves[0]
    # Convert the monotone cubic distance law into native Bezier handles.
    keys = fit['keys']
    for i, (f, distance, slope) in enumerate(keys):
        left = (f-keys[max(0,i-1)][0])/3
        right = (keys[min(i+1,len(keys)-1)][0]-f)/3
        key = fc.keyframe_points[i]
        key.interpolation = 'BEZIER'
        key.handle_left_type = key.handle_right_type = 'FREE'
        key.handle_left = (f-left,(distance-left*slope)/fit['length'])
        key.handle_right = (f+right,(distance+right*slope)/fit['length'])
    fc.update()
