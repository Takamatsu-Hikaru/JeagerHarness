"""C3 local cage edit; preserves accepted nose/eyes and all other objects."""
from pathlib import Path
import sys,json,argparse,hashlib
import bpy,bmesh
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from geometry import mesh

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--repair',action='store_true')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
    source=Path(bpy.data.filepath);face=bpy.data.objects['FACE_continuous_cast_sculpt']
    before=[tuple(v.co) for v in face.data.vertices]
    for v in face.data.vertices:
        row,col=divmod(v.index,7)
        # Cheek narrowing fades across the cheek, protecting central nose/mouth.
        amount={0:.12,1:.22,2:.32,3:.36,4:.36,5:.36,6:.36,7:.36,8:.34,9:.32,10:.30,11:.27,12:.25,13:.22,14:.18,15:.12,16:.06}.get(row,0)
        if not a.repair:
            v.co.x-=amount*max(0,(col-2)/4)
            if row==0 and col<=2:v.co.z += [.24,.15,.05][col]
        else:
            depth={13:.25,14:.55,15:.55,16:.35,17:.12}.get(row,0.)
            if col<=2:v.co.y-=depth
            if col==3 and row in (14,15,16):v.co.y+=.06
            if row==0 and col<=4:v.co.z=3.74-.415*v.co.x
    crease=face.data.attributes.get('crease_edge')
    for e in face.data.edges:
        if all(i//7==0 for i in e.vertices):crease.data[e.index].value=.80 if a.repair else .35
        if a.repair:
            ar,ac=divmod(e.vertices[0],7);br,bc=divmod(e.vertices[1],7)
            if ar==br and ar in (13,14) and max(ac,bc)<=2:crease.data[e.index].value=.90
    if a.repair:
        cv=face.data.attributes.get('crease_vert') or face.data.attributes.new('crease_vert','FLOAT','POINT')
        cv.data[0].value=.85
    # Shared evaluated inner seam; a distinct outer contour, not a parallel V.
    old=bpy.data.objects['blue chin frame'];mat=old.data.materials[0]
    bpy.data.objects.remove(old,do_unlink=True)
    solid=face.modifiers['face casting thickness'];solid.show_viewport=False
    bpy.context.view_layer.update();ev=face.evaluated_get(bpy.context.evaluated_depsgraph_get());data=ev.to_mesh()
    bm=bmesh.new();bm.from_mesh(data);bm.verts.ensure_lookup_table();adj={}
    for e in bm.edges:
        if e.is_boundary:
            x,y=e.verts;adj.setdefault(x.index,[]).append(y.index);adj.setdefault(y.index,[]).append(x.index)
    start=min(adj,key=lambda i:bm.verts[i].co.x);cur=start;prev=None;loop=[]
    while True:
        loop.append(bm.verts[cur].co.copy());nxt=next(i for i in adj[cur] if i!=prev)
        if nxt==start:break
        prev,cur=cur,nxt
    cut=max(range(len(loop)),key=lambda i:loop[i].z);loop=loop[cut:]+loop[:cut]
    inner=[v for v in loop if v.z<(11.94 if a.repair else 10.10)]
    if inner[0].x>0:inner.reverse()
    bm.free();ev.to_mesh_clear();solid.show_viewport=True
    # A continuous outline avoids an abrupt switch between bottom/side rules.
    controls=[(0,0,.65),(1.8,2.05,.66),(3.,3.5,.76),(3.8,4.45,1.12),
              (4.3,5.1,2.0),(5.,5.9,3.9),(5.8,6.65,6.05),(6.5,7.25,8.05),(7.2,7.55,10.)]
    if a.repair:
        controls=[(0,0,.84),(1.8,2.05,.65),(3.,3.5,.76),(3.8,4.45,1.12),
                  (4.3,5.1,2.),(5.,5.9,3.9),(5.8,6.65,6.05),(6.5,7.25,8.05),
                  (7.2,7.80,10.),(7.9,8.13,11.8),(8.1,8.2,12.1)]
    def curve(x,column):
        for k in range(len(controls)-1):
            a,b=controls[k:k+2]
            if x<=b[0]:
                t=max(0,(x-a[0])/(b[0]-a[0]));h=b[0]-a[0]
                if a[0]<3. and a_repair:return a[column]+t*(b[column]-a[column])
                prev=controls[max(0,k-1)];nxt=controls[min(len(controls)-1,k+2)]
                m0=(b[column]-prev[column])/(b[0]-prev[0])
                m1=(nxt[column]-a[column])/(nxt[0]-a[0])
                return (2*t**3-3*t*t+1)*a[column]+(t**3-2*t*t+t)*h*m0+(-2*t**3+3*t*t)*b[column]+(t**3-t*t)*h*m1
        return controls[-1][column]
    a_repair=a.repair
    outer=[]
    for v in inner:
        x=abs(v.x);s=-1 if v.x<0 else 1
        q=Vector((s*curve(x,1),v.y+.04,curve(x,2)))
        if a.repair and x<3.8:
            # The new low-angle photos reveal a forward ridge, not just an
            # angular silhouette. Inner seam stays exact; the outer rim has
            # paired sloping planes meeting at a real centre crest.
            q.y=-12.25+.39*x
        outer.append(q)
    n=len(inner);verts=[tuple(x.lerp(y,j/4)) for j in range(5) for x,y in zip(inner,outer)]
    faces=[(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i) for j in range(4) for i in range(n-1)]
    blue=mesh('blue chin frame',verts,faces,mat,bpy.data.objects['HEAD_sculpture'],smooth=True)
    if a.repair:
        for e in blue.data.edges:
            if all(abs(blue.data.vertices[i].co.x)<1e-5 for i in e.vertices):e.use_edge_sharp=True
    sol=blue.modifiers.new('jaw rim thickness','SOLIDIFY');sol.thickness=.65;sol.offset=-1
    blue['construction']='shared facial inner seam; separate shallow outer bottom; symmetric paired edit'
    changes=[{'vertex':i,'before':b,'after':tuple(v.co)} for i,(b,v) in enumerate(zip(before,face.data.vertices)) if tuple(v.co)!=b]
    (a.out/'edit.json').write_text(json.dumps({'source':str(source),'sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'stage':'C3','method':'paired sparse cheek cage + native crease + shared boundary','changes':changes,'acceptance':'pending'},indent=2))
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'candidate.blend'))
if __name__=='__main__':main()
