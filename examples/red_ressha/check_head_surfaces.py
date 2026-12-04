"""Measure evaluated head interfaces in head-local mm, including buried inserts."""
from pathlib import Path
import sys,json,hashlib
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def geometry(obj):
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    mat=bpy.data.objects['HEAD_sculpture'].matrix_world.inverted() @ obj.matrix_world
    vertices=[mat@v.co for v in m.vertices];faces=[list(p.vertices) for p in m.polygons]
    tree=BVHTree.FromPolygons(vertices,faces);ev.to_mesh_clear()
    return vertices,tree

def main():
    out=Path(sys.argv[sys.argv.index('--')+1]);out.parent.mkdir(parents=True,exist_ok=True)
    bpy.context.view_layer.update()
    visor_v,visor=geometry(bpy.data.objects['smoke transparent curved goggles'])
    report={'blend':bpy.data.filepath,'blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
            'units':'head authoring mm','eyes':{},'attachments':{},'scope':'Evaluated mesh intersections and ray depth ordering; fixed welded relief intentionally enters the helmet.'}
    for s in (-1,1):
        obj=bpy.data.objects[f'gold eye window {s}'];verts,tree=geometry(obj)
        gaps=[];missing=0
        # Cast from behind to find the rear surface of the optical shell.
        for v in verts:
            hit=visor.ray_cast(Vector((v.x,0,v.z)),Vector((0,-1,0)),50)[0]
            if hit is None:missing+=1
            else:gaps.append(v.y-hit.y)
        report['eyes'][str(s)]={'surface_intersection_pairs':len(tree.overlap(visor)),
            'minimum_depth_gap_mm':min(gaps) if gaps else None,'sampled_vertices':len(verts),'rays_missing_visor':missing}
    hv,helmet=geometry(bpy.data.objects['helmet shaped red crown'])
    names=[o.name for o in bpy.data.objects if o.name.startswith(('helmet front rivet','helmet raised corner','silver crown edge','forehead silver crest'))]
    for name in names:
        vs,tr=geometry(bpy.data.objects[name]);depths=[]
        for v in vs:
            hit=helmet.ray_cast(Vector((v.x,-50,v.z)),Vector((0,1,0)),100)[0]
            if hit:depths.append(v.y-hit.y)
        report['attachments'][name]={'surface_intersection_pairs':len(tr.overlap(helmet)),
            'max_embedded_depth_mm':max(depths) if depths else None,'sampled_surface_rays':len(depths),
            'has_embedded_vertices':bool(depths and max(depths)>.03)}
    report['eyes_pass']=all(v['surface_intersection_pairs']==0 and v['minimum_depth_gap_mm'] is not None and v['minimum_depth_gap_mm']>.15 and v['rays_missing_visor']==0 for v in report['eyes'].values())
    report['attachments_pass']=all(v['has_embedded_vertices'] for v in report['attachments'].values())
    out.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))

if __name__=='__main__':main()
