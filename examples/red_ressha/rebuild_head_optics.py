"""C2: supported eye inlays and a separately thin controlled goggle shell."""
from pathlib import Path
import argparse,sys,json,hashlib
import bpy,bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).parent))
from geometry import mesh

def replace(name,verts,faces,root,mat=None,smooth=True):
    old=bpy.data.objects[name];mat=mat or old.data.materials[0]
    bpy.data.objects.remove(old,do_unlink=True)
    return mesh(name,verts,faces,mat,root,smooth=smooth)

def make_lens(root):
    lo=[(0,-13.05,12.30),(1.6,-13.02,12.30),(3.2,-12.86,12.15),(4.9,-12.45,11.78),(6.6,-11.85,11.45),(7.9,-11.25,11.14),(8.4,-10.95,11.12)]
    hi=[(0,-13.00,16.35),(1.8,-12.94,16.35),(3.6,-12.70,16.35),(5.8,-12.20,16.35),(7.6,-11.55,16.32),(9.2,-10.85,16.28),(10.2,-10.50,16.20)]
    verts=[];ts=[0,.04,.25,.65,.96,1]
    for t in ts:
        for a,b in zip(lo,hi):verts.append(tuple(Vector(a).lerp(Vector(b),t)))
    n=len(lo);faces=[(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i) for j in range(len(ts)-1) for i in range(n-1)]
    old=bpy.data.objects['smoke transparent curved goggles'];mat=old.data.materials[0].copy();mat.name='HEAD controlled smoke lens'
    bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.45,.46,.47,1)
    bs.inputs['Roughness'].default_value=.11;bs.inputs['IOR'].default_value=1.46
    for node in mat.node_tree.nodes:
        if node.type=='VOLUME_ABSORPTION':node.inputs['Density'].default_value=450
    lens=replace('smoke transparent curved goggles',verts,faces,root,mat)
    mir=lens.modifiers.new('centred optical shell','MIRROR');mir.use_clip=True
    sub=lens.modifiers.new('sparse lens control surface','SUBSURF');sub.levels=2;sub.render_levels=3
    sol=lens.modifiers.new('thin physical lens','SOLIDIFY');sol.thickness=.18;sol.offset=1
    lens['construction']='symmetric sparse control shell, monotonic lower edge, thickness 0.18 mm'
    return lens

def face_tree(face):
    bpy.context.view_layer.update();ev=face.evaluated_get(bpy.context.evaluated_depsgraph_get());data=ev.to_mesh()
    tree=BVHTree.FromPolygons([v.co.copy() for v in data.vertices],[list(p.vertices) for p in data.polygons])
    ev.to_mesh_clear();return tree

def make_eyes(root,tree):
    # Each inlay front and back follows the face itself. Its back enters the
    # silver skin; it is no longer positioned relative only to the goggles.
    outline=[(3.55,14.81),(8.25,14.95),(8.67,14.66),(8.52,13.60),(8.03,13.28),(3.77,13.22),(3.43,13.75)]
    report={}
    for sign in (-1,1):
        old=bpy.data.objects[f'gold eye window {sign}'];mat=old.data.materials[0]
        # Boundary-only projection leaves a planar n-gon crossing the curved
        # face. Subdivide the actual 2D inlay and project every surface vertex.
        bm=bmesh.new();border=[bm.verts.new((sign*x,0,z)) for x,z in outline]
        bm.faces.new(border);bmesh.ops.triangulate(bm,faces=list(bm.faces))
        bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=8,use_grid_fill=True)
        bm.verts.ensure_lookup_table();bm.verts.index_update()
        plan=[v.co.copy() for v in bm.verts];frontfaces=[tuple(v.index for v in f.verts) for f in bm.faces]
        boundary=[tuple(v.index for v in e.verts) for e in bm.edges if e.is_boundary];bm.free()
        verts=[];hits=[]
        for depth in (-.035,.16):
            for p in plan:
                x,z=p.x,p.z
                hit=tree.ray_cast(Vector((x,-40,z)),Vector((0,1,0)),80)[0]
                if hit is None:raise RuntimeError('eye outline has no face support')
                hits.append(tuple(hit));verts.append((x,hit.y+depth,z))
        n=len(plan);faces=frontfaces+[tuple(i+n for i in reversed(f)) for f in frontfaces]
        faces += [(i,j,j+n,i+n) for i,j in boundary]
        eye=replace(f'gold eye window {sign}',verts,faces,root,mat,smooth=True)
        eye['construction']='gold inlay front 0.035 mm outside face, base embedded 0.16 mm; original amber geometry under separate lens'
        report[str(sign)]={'support_samples':hits,'front_offset':-.035,'base_offset':.16}
    return report

def make_brow(root):
    xs=[-11.15,-10.95,-8,-4,0,4,8,10.95,11.15]
    # Flat central brow blends into the wrapping side instead of a flat plank.
    ys=[-10.25,-10.55,-11.85,-12.75,-13.03,-12.75,-11.85,-10.55,-10.25]
    rings=[]
    for x,y in zip(xs,ys):
        rings.append([(x,y,15.95),(x,y-.08,16.15),(x,y-.05,17.42),(x,y+.14,17.60),(x,y+1.05,17.45),(x,y+1.1,16.0)])
    verts=[p for r in rings for p in r];n=6
    faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(rings)-1) for i in range(n)]
    faces.extend([tuple(reversed(range(n))),tuple(range((len(rings)-1)*n,len(rings)*n))])
    brow=replace('lower ivory eyebrow',verts,faces,root)
    bevel=brow.modifiers.new('brow moulded edge','BEVEL');bevel.width=.10;bevel.segments=3

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
    source=Path(bpy.data.filepath);sha=hashlib.sha256(source.read_bytes()).hexdigest();root=bpy.data.objects['HEAD_sculpture']
    lens=make_lens(root);eyes=make_eyes(root,face_tree(bpy.data.objects['FACE_continuous_cast_sculpt']));make_brow(root)
    record={'stage':'C2','source':str(source),'source_sha256':sha,'changed_objects':['smoke transparent curved goggles','gold eye window -1','gold eye window 1','lower ivory eyebrow'],'eyes':eyes,'acceptance':'pending actual clearance and reference review'}
    (a.out/'construction.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'candidate.blend'))
if __name__=='__main__':main()
