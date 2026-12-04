"""Local semantic control-surface rebuild; no whole-head regeneration.

The authored half cage is mirrored by Blender, then subdivided. Nose, cheek,
philtrum, lip and chin vertices belong to one connected front surface. The
control rows are explicit sculpt sections, not additive relief functions.
"""
from pathlib import Path
import argparse,sys,json,hashlib
import bpy,bmesh
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from geometry import mesh

# Seven controls per half-section: centre, crest, crest return, side plane,
# mouth corner/cheek, cheek return, silver-blue border. All in head-local mm.
# Each triple is (x, depth, height); rows follow the face from chin to brow.
ROWS = [
('chin_boundary',[(0,-11.8,3.5),(.9,-11.75,3.25),(1.8,-11.6,2.85),(2.6,-11.32,2.50),(3.35,-10.95,2.35),(3.75,-10.60,2.65),(4.0,-10.30,3.05)]),
('chin_return',[(0,-11.88,4.2),(.9,-11.85,4.1),(1.8,-11.72,3.9),(2.6,-11.47,3.65),(3.55,-11.02,3.45),(4.15,-10.48,3.60),(4.5,-9.98,3.90)]),
('chin_plane',[(0,-12.04,5.30),(1.0,-12.02,5.25),(2.0,-11.92,5.15),(2.9,-11.70,4.98),(3.8,-11.20,4.70),(4.50,-10.53,4.65),(4.90,-9.90,4.75)]),
('lower_lip_return',[(0,-12.15,6.18),(1.1,-12.14,6.16),(2.15,-12.03,6.02),(3.1,-11.79,5.76),(3.9,-11.28,5.40),(4.8,-10.55,5.35),(5.35,-9.85,5.55)]),
('lower_lip_turn',[(0,-12.42,6.48),(1.1,-12.39,6.45),(2.15,-12.28,6.31),(3.15,-12.01,6.05),(3.95,-11.43,5.70),(4.9,-10.59,5.70),(5.55,-9.82,5.90)]),
('lower_lip_face',[(0,-12.46,6.95),(1.1,-12.43,6.91),(2.2,-12.30,6.76),(3.2,-12.03,6.48),(4.05,-11.44,6.15),(5.1,-10.63,6.18),(5.80,-9.78,6.40)]),
('mouth_lower_edge',[(0,-12.34,7.16),(1.1,-12.32,7.14),(2.2,-12.22,7.00),(3.25,-11.98,6.73),(4.12,-11.43,6.38),(5.2,-10.66,6.48),(5.95,-9.75,6.70)]),
('mouth_seam',[(0,-12.17,7.28),(1.1,-12.16,7.28),(2.2,-12.08,7.14),(3.3,-11.87,6.86),(4.15,-11.38,6.52),(5.3,-10.67,6.75),(6.1,-9.72,7.05)]),
('mouth_upper_edge',[(0,-12.34,7.43),(1.1,-12.33,7.42),(2.2,-12.23,7.27),(3.3,-12.00,7.00),(4.15,-11.41,6.65),(5.35,-10.66,7.0),(6.2,-9.70,7.35)]),
('upper_lip_face',[(0,-12.40,7.67),(1.1,-12.39,7.68),(2.2,-12.27,7.50),(3.3,-12.02,7.23),(4.1,-11.44,6.90),(5.4,-10.66,7.30),(6.3,-9.67,7.70)]),
('upper_lip_return',[(0,-12.30,7.94),(1.1,-12.30,7.98),(2.2,-12.21,7.79),(3.3,-11.93,7.55),(4.15,-11.42,7.35),(5.45,-10.67,7.60),(6.45,-9.65,8.05)]),
('philtrum_base',[(0,-12.24,8.30),(.85,-12.27,8.32),(1.5,-12.24,8.25),(2.7,-12.02,8.08),(4.2,-11.49,8.02),(5.55,-10.68,8.20),(6.6,-9.62,8.50)]),
('nasal_foot',[(0,-12.08,8.68),(.66,-12.08,8.67),(.92,-12.04,8.65),(2.55,-11.65,8.61),(4.2,-11.35,8.75),(5.65,-10.50,8.85),(6.8,-9.58,9.05)]),
('nose_tip_return',[(0,-12.32,8.96),(.66,-12.32,8.96),(.90,-12.28,8.96),(2.75,-11.35,9.02),(4.2,-11.12,9.30),(5.85,-10.35,9.45),(7.0,-9.54,9.65)]),
('nose_tip',[(0,-12.40,9.20),(.68,-12.40,9.20),(.96,-12.37,9.20),(2.80,-11.35,9.26),(4.2,-11.12,9.70),(6.0,-10.35,9.90),(7.2,-9.50,10.25)]),
('nose_front',[(0,-12.28,10.10),(.76,-12.28,10.10),(1.08,-12.25,10.10),(2.95,-11.35,10.13),(4.3,-11.12,10.55),(6.25,-10.35,10.70),(7.5,-9.46,10.95)]),
('nose_slope',[(0,-12.13,11.25),(.86,-12.13,11.25),(1.23,-12.10,11.25),(3.10,-11.35,11.30),(4.6,-11.10,11.62),(6.55,-10.33,11.70),(7.85,-9.40,11.90)]),
('bridge_upper',[(0,-11.94,12.80),(.98,-11.94,12.80),(1.42,-11.91,12.80),(3.30,-11.35,12.85),(5.0,-11.06,12.92),(7.1,-10.28,13.0),(8.5,-9.30,13.10)]),
('eye_plane',[(0,-12.15,14.05),(1.5,-12.14,14.05),(1.85,-12.09,14.05),(3.1,-11.89,14.05),(5.5,-11.20,14.05),(7.65,-10.18,14.05),(9.2,-9.20,14.05)]),
('upper_socket',[(0,-12.04,15.45),(1.6,-12.03,15.45),(2.0,-11.97,15.45),(3.3,-11.76,15.45),(5.9,-11.00,15.45),(8.3,-9.95,15.45),(9.85,-9.08,15.45)]),
('brow_boundary',[(0,-11.95,16.3),(1.65,-11.94,16.3),(2.05,-11.88,16.3),(3.4,-11.66,16.3),(6.05,-10.88,16.3),(8.45,-9.85,16.3),(10.05,-9.0,16.3)])
]

def make_face(root):
    old=bpy.data.objects['FACE_continuous_cast_sculpt'];material=old.data.materials[0]
    bpy.data.objects.remove(old,do_unlink=True)
    verts=[p for _,row in ROWS for p in row];n=7
    faces=[(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i) for j in range(len(ROWS)-1) for i in range(n-1)]
    face=mesh('FACE_continuous_cast_sculpt',verts,faces,material,root,smooth=True)
    # The crease follows authored semantic edges, not a post-hoc brightness map.
    crease=face.data.attributes.new('crease_edge','FLOAT','EDGE')
    for edge in face.data.edges:
        a,b=edge.vertices;ra,ca=divmod(a,n);rb,cb=divmod(b,n)
        value=0.
        if ca==cb==2 and min(ra,rb)>=13 and max(ra,rb)<=18:value=.78
        if ra==rb and ra in (13,14) and max(ca,cb)<=2:value=.65
        if ra==rb==14 and min(ca,cb)>=3:value=.60
        crease.data[edge.index].value=value
    # Editable mirror makes the shared centre seam exact, without photograph
    # perspective or independent boundary tracing becoming geometry asymmetry.
    mirror=face.modifiers.new('symmetry about facial centre','MIRROR');mirror.use_clip=True;mirror.use_mirror_merge=True
    sub=face.modifiers.new('editable facial surface','SUBSURF');sub.levels=2;sub.render_levels=3
    solid=face.modifiers.new('face casting thickness','SOLIDIFY');solid.thickness=.65;solid.offset=-1
    # Semantic sets select real authored control vertices for subsequent edits.
    for j,(label,row) in enumerate(ROWS):
        group=face.vertex_groups.new(name=label);group.add(list(range(j*n,(j+1)*n)),1,'REPLACE')
    group=face.vertex_groups.new(name='silhouette_and_mounts')
    group.add(list(range(n))+[j*n+n-1 for j in range(len(ROWS))]+list(range((len(ROWS)-1)*n,len(ROWS)*n)),1,'REPLACE')
    face['construction']='connected semantic half cage; native Mirror + Subdivision + Solidify'
    face['control_rows']=json.dumps([label for label,_ in ROWS])
    face['reference']='original photo11 and photo13; depth controlled by planes and checked in oblique clay'
    face['stage']='C1 candidate; eyes, blue rim and shell remain pending'
    return face

def make_shared_blue(root,face):
    """Follow the actual subdivided face boundary, not a separate traced mask."""
    old=bpy.data.objects['blue chin frame'];material=old.data.materials[0]
    bpy.data.objects.remove(old,do_unlink=True)
    solid=face.modifiers['face casting thickness'];solid.show_viewport=False
    bpy.context.view_layer.update();ev=face.evaluated_get(bpy.context.evaluated_depsgraph_get());data=ev.to_mesh()
    bm=bmesh.new();bm.from_mesh(data);bm.verts.ensure_lookup_table()
    # Boundary is a single loop before Solidify. Traverse it and retain the
    # jaw arc below the eye socket; exclude the brow across the top.
    edges=[e for e in bm.edges if e.is_boundary];adj={}
    for e in edges:
        a,b=e.verts;adj.setdefault(a.index,[]).append(b.index);adj.setdefault(b.index,[]).append(a.index)
    loop=[];start=min(adj,key=lambda i:(bm.verts[i].co.x,bm.verts[i].co.z));prev=None;cur=start
    while True:
        loop.append(cur);nxt=next(v for v in adj[cur] if v!=prev)
        if nxt==start:break
        prev,cur=cur,nxt
    pts=[bm.verts[i].co.copy() for i in loop]
    # Split at the highest point then keep the one contiguous lower arc.
    cut=max(range(len(pts)),key=lambda i:pts[i].z);pts=pts[cut:]+pts[:cut]
    inner=[p for p in pts if p.z<11.94]
    if inner[0].x>0:inner.reverse()
    bm.free();ev.to_mesh_clear();solid.show_viewport=True
    width=[(3.,.75),(5.,.88),(8.,.91),(12.,.66)]
    def interp(z):
        for (a,x),(b,y) in zip(width,width[1:]):
            if z<=b:return x+(y-x)*max(0,min(1,(z-a)/(b-a)))
        return width[-1][1]
    outer=[]
    for p in inner:
        if p.z<3.55 and abs(p.x)<4.05:
            t=min(1,abs(p.x)/4.0)
            q=Vector((p.x*1.11,p.y+.04,.65+.50*t*t))
        else:
            q=Vector((p.x+(1 if p.x>=0 else -1)*interp(p.z),p.y+.04,p.z-.45))
        outer.append(q)
    count=len(inner);verts=[]
    for j in range(5):
        t=j/4
        for a,b in zip(inner,outer):verts.append(tuple(a.lerp(b,t)))
    faces=[(j*count+i,j*count+i+1,(j+1)*count+i+1,(j+1)*count+i) for j in range(4) for i in range(count-1)]
    blue=mesh('blue chin frame',verts,faces,material,root,smooth=True)
    solid=blue.modifiers.new('jaw rim thickness','SOLIDIFY');solid.thickness=.65;solid.offset=-1
    blue['construction']='exact subdivided facial boundary; symmetric continuous blue surround'
    blue['stage']='C1 adjacency; C3 contour refinement pending'
    return blue

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
    source=Path(bpy.data.filepath);sha=hashlib.sha256(source.read_bytes()).hexdigest()
    root=bpy.data.objects['HEAD_sculpture'];face=make_face(root);blue=make_shared_blue(root,face)
    bpy.context.view_layer.update()
    record={'stage':'C1','source':str(source),'source_sha256':sha,'changed_objects':[face.name,blue.name],
        'method':face['construction'],'native_control_vertices':len(face.data.vertices),
        'symmetric_about_x':0,'control_rows':ROWS,'acceptance':'pending reference and independent visual review'}
    (a.out/'construction.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'candidate.blend'))

if __name__=='__main__':main()
