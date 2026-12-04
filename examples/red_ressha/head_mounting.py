"""Reference-shaped lower helmet covers and curved, incised silver castings."""
import math
from geometry import mesh
from face_refinement import fair_profile,smoothstep

def following_panel(name,root,sign,z0,z1,sections,material,depth,slots=False):
    """Closed surface from width/depth sections; grooves displace its own skin.

    Each section is (height, width, front). The cross section wraps around the
    side of the face. Collars are wider sections of this same casting.
    """
    nx,nz=81,193;front=[]
    for j in range(nz):
        z=z0+(z1-z0)*j/(nz-1)
        width=fair_profile(z,[(r[0],r[1]) for r in sections])
        y=fair_profile(z,[(r[0],r[2]) for r in sections])
        for i in range(nx):
            u=i/(nx-1)
            x=sign*(11.65+(u-.5)*width)
            wrap=fair_profile(u,[(0,.40),(.15,.03),(.42,0),(.72,.43),(1,1.85)])
            recess=0.
            if slots:
                vertical=smoothstep((z-3.6)/.35)*(1-smoothstep((z-6.55)/.35))
                neck=smoothstep((z-8.65)/.24)*(1-smoothstep((z-10.05)/.24))
                for center in (.22,.43,.64,.82):
                    q=abs(u-center)/.038
                    recess+=.25*(1-smoothstep(q))*vertical+.14*(1-smoothstep(q))*neck
            front.append((x,y+wrap+recess,z))
    count=len(front);verts=front+[(x,y+depth,z) for x,y,z in front];faces=[]
    for j in range(nz-1):
        for i in range(nx-1):
            q=(j*nx+i,j*nx+i+1,(j+1)*nx+i+1,(j+1)*nx+i)
            faces.extend([q,tuple(v+count for v in reversed(q))])
    rim=list(range(nx))+[j*nx+nx-1 for j in range(1,nz)]+list(range((nz-1)*nx+nx-2,(nz-1)*nx-1,-1))+[j*nx for j in range(nz-2,0,-1)]
    for i,k in enumerate(rim):
        n=rim[(i+1)%len(rim)];faces.append((k,n,n+count,k+count))
    o=mesh(name,verts,faces,material,root,bevel=.08,smooth=True)
    o['construction']='closed curved casting; collar sections and recessed grooves are native geometry'
    o['reference']='photo11 sidepiece_reference: red ends near y804; silver neck, upper collar, slots, lower collar'
    return o

def lower_helmet(root):
    for sign in (-1,1):
        following_panel(f'temple red cheek {sign}',root,sign,1.5,17.9,
            [(1.5,5.5,-9.15),(2.2,6.7,-9.4),(7,6.9,-9.55),
             (10.5,6.6,-10.05),(15.8,6.2,-10.0),(17.4,5.9,-9.7),(17.9,5.4,-9.2)],'scarlet',6.5)
        following_panel(f'temple silver casting {sign}',root,sign,1.65,10.5,
            [(1.65,5.2,-10.1),(1.95,5.8,-10.75),(2.8,5.9,-10.85),
             (3.35,5.55,-10.65),(3.7,5.15,-10.2),(6.6,5.15,-10.2),
             (7.0,5.8,-10.7),(7.9,5.9,-10.8),(8.3,5.7,-10.6),
             (8.65,4.3,-10.1),(10.2,4.2,-10.1),(10.5,3.8,-9.95)],'silver_paint',1.2,slots=True)

def finish_face_materials(root):
    """Head-local paint/optics; no changes to the train's shared materials."""
    face=next(o for o in root.children if o.name.split('.')[0]=='FACE_continuous_cast_sculpt')
    mat=face.data.materials[0].copy();mat.name='HEAD flake silver enamel';face.data.materials.clear();face.data.materials.append(mat)
    bs=mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Metallic'].default_value=.88;bs.inputs['Roughness'].default_value=.245
    bs.inputs['Coat Weight'].default_value=.12
    for n in mat.node_tree.nodes:
        if n.type=='BUMP':n.inputs['Distance'].default_value=.0015;n.inputs['Strength'].default_value=.06
        if n.type=='TEX_NOISE':n.inputs['Scale'].default_value=240
    for o in root.children:
        if o.name.startswith('gold eye window'):
            m=o.data.materials[0].copy();m.name='HEAD amber behind smoke lens'
            bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Emission Strength'].default_value=.18
            bs.inputs['Emission Color'].default_value=bs.inputs['Base Color'].default_value
            bs.inputs['Metallic'].default_value=.12;bs.inputs['Roughness'].default_value=.36
            o.data.materials.clear();o.data.materials.append(m)
            o['lighting']='restrained amber paint behind smoke lens; emission 0.18'

EDIT_PREFIXES=('FACE_continuous_cast_sculpt','blue chin frame','blue solid jaw backing',
    'temple red cheek','temple silver casting','temple vertical recessed groove',
    'temple upper silver collar','temple lower silver collar','gold eye window')
def editable(name):return name.startswith(EDIT_PREFIXES)
