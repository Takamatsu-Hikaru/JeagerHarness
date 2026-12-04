"""Head sculpture from photos 3, 11, 12, 13 and the supplementary side view."""
import math
import bpy
from geometry import *
from face_features import features,lip_planes
from head_surface_details import crown_details,conform_eyes_to_visor
import door_mechanism as dm

def head(parent):
    root=empty('HEAD_sculpture',parent)
    # Helmet is a continuous shaped shell, broad at the temples, rounded above.
    rings=[]
    for z,rx,ry,cy in [(19.5,14.5,10.7,0),(20.1,14.8,10.8,0),(23,14.1,10.6,.25),
                       (28,12.9,9.9,.6),(32,11.5,9.5,1),(34,10.3,9.2,1),(35,10.1,9.1,1)]:
        ringpts=[]
        for i in range(64):
            a=2*math.pi*i/64
            # Mildly squared ellipse gives the flatter cast front and rounded rear.
            u=math.cos(a);v=math.sin(a)
            ringpts.append((rx*math.copysign(abs(u)**.88,u),cy+ry*math.copysign(abs(v)**.88,v),z))
        rings.append(ringpts)
    helmet=sweep_rings('helmet shaped red crown',rings,'scarlet',root)
    sub=helmet.modifiers.new('smooth crown control cage','SUBSURF');sub.levels=1;sub.render_levels=2
    slot=box('carrier swept slot cutter',(0,(-16+dm.SLOT_BACK)/2,(dm.SLOT_BOTTOM+dm.SLOT_TOP)/2),
             (34,dm.SLOT_BACK+16,dm.SLOT_TOP-dm.SLOT_BOTTOM),None,root,0)
    boolean_cut(helmet,slot)
    helmet['reference']='photos 11,12,13: broad lower helmet and rounded rear'
    # Back and side pieces leave a true recessed socket around the face.
    box('head back casting',(0,3.2,9.5),(23,9,18),'scarlet',root,1.1)
    from head_mounting import lower_helmet
    lower_helmet(root)

    # The black side carriers move with the doors, through the real helmet slot.
    # Only the narrow centre pedestal remains fixed behind the red upright.
    box('brow centre pedestal',(0,-11.5,20.3),(2.5,1.0,3.0),'black_plastic',root,.15)
    box('central brow red upright',(0,-12.1,19.9),(2.6,1.35,4.7),'scarlet',root,.27)
    profile('lower ivory eyebrow',[(-11.0,15.8),(-11.15,17.5),(-8.3,17.8),(8.3,17.8),(11.15,17.5),(11.0,15.8)],
            -13.0,-10.8,'white_paint',root,plane='XZ',bevel=.30)

    # A real curved, closed transparent goggle shell over a complete silver face.
    # The eye windows lie behind it; the dark appearance comes from transmission
    # and absorption, not an opaque black panel replacing the upper face.
    front=[];nu=25;nv=6
    for j in range(nv):
        v=j/(nv-1)
        for i in range(nu):
            u=-1+2*i/(nu-1)
            from face_features import lerp_profile
            lower=lerp_profile(abs(u),[(0,12.1),(.2,12.5),(.5,11.85),(.85,10.8),(1,11.0)])[0]
            z=lower*(1-v)+16.4*v-.48;x=u*(7.7*(1-v)+10.2*v)
            y=-13.45+2.3*abs(u)**1.7+.15*v
            front.append((x,y,z))
    vv=front+[(x,y+.30,z) for x,y,z in front];ff=[];count=len(front)
    for j in range(nv-1):
        for i in range(nu-1):
            q=(j*nu+i,j*nu+i+1,(j+1)*nu+i+1,(j+1)*nu+i)
            ff.append(q);ff.append(tuple(k+count for k in reversed(q)))
    border_idx=list(range(nu))+[j*nu+nu-1 for j in range(1,nv)]+list(range((nv-1)*nu+nu-2,(nv-1)*nu-1,-1))+[j*nu for j in range(nv-2,0,-1)]
    for j,k in enumerate(border_idx):
        nxt=border_idx[(j+1)%len(border_idx)];ff.append((k,nxt,nxt+count,k+count))
    visor=mesh('smoke transparent curved goggles',vv,ff,'smoke_glass',root,smooth=True)
    visor['reference']='user correction: one complete face, external transparent black goggles'
    for sign in (-1,1):
        box('goggle temple retaining tab',(sign*11.3,-10.9,14.6),(1.0,1.4,3.0),'black_plastic',root,.3)
    eyes=[]
    for sign in (-1,1):
        eye_outline=[(sign*3.4,14.82),(sign*8.5,14.82),(sign*8.65,14.37),
                     (sign*8.3,13.47),(sign*3.65,13.37),(sign*3.3,13.92)]
        eyes.append(profile(f'gold eye window {sign}',eye_outline,-12.03,-11.87,'eyes',root,plane='XZ',bevel=.25))
    conform_eyes_to_visor(visor,eyes)
    # Optional toy illumination requested by the user. Preserve real depth ordering.
    eye_light=MATS['eyes'].copy();eye_light.name='HEAD amber illuminated eyes'
    bs=eye_light.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Emission Color'].default_value=bs.inputs['Base Color'].default_value
    bs.inputs['Emission Strength'].default_value=.65
    for eye in eyes:
        eye.data.materials.clear();eye.data.materials.append(eye_light)
        eye['lighting']='user-requested soft amber self illumination, strength 0.65'

    # A single closed, editable facial mesh. Each row carries cheek planes,
    # muzzle projection and the centre nose, rather than intersecting boxes.
    rows=[(1.7,3.35,-10.55),(3.9,4.7,-11.40),(5.2,5.5,-12.1),(6.8,6.3,-12.25),
          (8.5,6.9,-12.15),(10.1,7.8,-12.15),(11.8,8.6,-11.20),
          (13.6,9.5,-10.6),(16.0,10.2,-10.35)]
    # Interpolate the coarse design sections into an editable continuous surface.
    # Lip relief is evaluated on that surface, avoiding Boolean triangles and
    # detached tube-like lips. The outline remains prescribed by the same rows.
    coarse=rows
    # Monotone Hermite depth removes horizontal shading bands between sections.
    # The cheek widths and sculpted nose/mouth relief remain independent controls.
    slopes=[(b[2]-a[2])/(b[0]-a[0]) for a,b in zip(coarse,coarse[1:])]
    tangents=[slopes[0]]+[0 if a*b<=0 else 2*a*b/(a+b) for a,b in zip(slopes,slopes[1:])]+[slopes[-1]]
    width_slopes=[(b[1]-a[1])/(b[0]-a[0]) for a,b in zip(coarse,coarse[1:])]
    width_tangents=[width_slopes[0]]+[2*a*b/(a+b) for a,b in zip(width_slopes,width_slopes[1:])]+[width_slopes[-1]]
    def section(z):
        for j in range(len(coarse)-1):
            a,b=coarse[j],coarse[j+1]
            if a[0]<=z<=b[0]:
                h=b[0]-a[0];f=(z-a[0])/h
                depth=(2*f**3-3*f*f+1)*a[2]+(f**3-2*f*f+f)*h*tangents[j]+(-2*f**3+3*f*f)*b[2]+(f**3-f*f)*h*tangents[j+1]
                width=(2*f**3-3*f*f+1)*a[1]+(f**3-2*f*f+f)*h*width_tangents[j]+(-2*f**3+3*f*f)*b[1]+(f**3-f*f)*h*width_tangents[j+1]
                return (z,width,depth,j+f)
        return (*coarse[-1],len(coarse)-1)
    rows=[section(coarse[0][0]+(coarse[-1][0]-coarse[0][0])*j/320) for j in range(321)]
    fractions=[-1+2*i/192 for i in range(193)]
    verts=[]
    for row,(z,width,front,index) in enumerate(rows):
        for u in fractions:
            cheek_return=2.45*abs(u)**1.4
            chin_rise=1.1*(1-abs(u))*max(0,1-(z-coarse[0][0])/1.5)
            x=u*width;nose,lip=features(x,z)
            verts.append((x,front+cheek_return-nose+lip+lip_planes(x,z),z+chin_rise))
    n=len(fractions);faces=[]
    for j in range(len(rows)-1):
        for i in range(n-1):
            faces.append((j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i))
    perimeter=list(range(n))+[j*n+n-1 for j in range(1,len(rows))]+list(range((len(rows)-1)*n+n-2,(len(rows)-1)*n-1,-1))+[j*n for j in range(len(rows)-2,0,-1)]
    backidx=[]
    for idx in perimeter:
        x,y,z=verts[idx];backidx.append(len(verts));verts.append((x,-6.4,z))
    for j,idx in enumerate(perimeter):
        k=(j+1)%len(perimeter);faces.append((idx,perimeter[k],backidx[k],backidx[j]))
    faces.append(tuple(reversed(backidx)))
    face=mesh('FACE_continuous_cast_sculpt',verts,faces,'face_silver',root,0,smooth=True)
    face['front_grid_vertex_count']=len(rows)*n
    face['reference']='photo11 front: angular cheeks, protruding nose, recessed mouth, narrow chin'
    border=face.vertex_groups.new(name='silhouette_and_mounts')
    border.add(perimeter+backidx,1,'REPLACE')
    cheeks=face.vertex_groups.new(name='cheek_region')
    cheeks.add([j*n+i for j in range(40,240) for i in range(n) if .35<abs(fractions[i])<.85],1,'REPLACE')
    face['mouth_method']='continuous face: 0.10 mm upper lip, broad 0.19 mm lower plane, smoothly tapered corners and engraved seam'
    # Blue jaw surround follows the 3D cheek edge and wraps beneath the chin.
    jaw=[(-9.4,-8.85,11.9),(-8.0,-9.2,8.5),(-6.4,-9.55,5.9),(-4.0,-9.35,1.3),
         (-2.0,-10.15,.8),(0,-10.6,1.3),(2.0,-10.15,.8),(4.0,-9.35,1.3),
         (6.4,-9.55,5.9),(8.0,-9.2,8.5),(9.4,-8.85,11.9)]
    pipe('blue chin frame',jaw,.48,'blue_trim',root)
    profile('blue solid jaw backing',[(x,z) for x,y,z in jaw],-9.4,-6.8,'blue_trim',root,bevel=.3)
    from face_refinement import refine_face
    refine_face(root,face)
    from head_mounting import finish_face_materials
    finish_face_materials(root)
    # Nose and cheek planes are part of the continuous face control mesh.

    # Forehead open trapezoidal badge, raised rim and a recessed red centre.
    outer=[(-5.5,24.4),(5.5,24.4),(3.6,31.4),(-3.6,31.4)]
    inner=[(-2.8,26.25),(2.8,26.25),(1.5,29.3),(-1.5,29.3)]
    badge=profile('forehead ivory trapezoid open rim',outer,-10.55,-8.5,'white_paint',root,bevel=.85)
    hole=profile('badge opening cutter',inner,-11.5,-7.5,'scarlet',root,bevel=.42)
    boolean_cut(badge,hole)
    crown_details(root,helmet)

    doors=[]
    for sign in (-1,1):
        carrier=empty(f'HEAD_door_{"L" if sign<0 else "R"}',root,(sign*dm.PIVOT_X,dm.PIVOT_Y,0))
        carrier['mechanism']='internal vertical pin -> rigid black carrier -> grey door; video c437 14-20 s'
        carrier['closed_degrees']=-sign*dm.CLOSED_DEGREES
        outline_arm=[(sign*(x-dm.PIVOT_X),y-dm.PIVOT_Y) for x,y in dm.ARM_OUTLINE]
        arm=profile(f'black rotating door carrier {sign}',outline_arm,dm.ARM_BOTTOM,dm.ARM_TOP,'black_plastic',carrier,plane='XY',bevel=.14)
        bore=cylinder('carrier bore cutter',(0,0,20.7),dm.BORE_RADIUS,7,None,carrier,bevel=0)
        boolean_cut(arm,bore)
        cylinder(f'door fixed internal pivot {sign}',(sign*dm.PIVOT_X,dm.PIVOT_Y,20.35),dm.PIN_RADIUS,5.8,'screw',root,bevel=.05)
        door=empty(f'DOOR_panel_frame_{sign}',carrier,(sign*(22-dm.PIVOT_X),-13.7-dm.PIVOT_Y,1))
        door.scale.y=.87
        door.rotation_euler.z=math.radians(sign*10)
        # In the open state the broad silver face lies along depth, with a
        # bevelled leading edge visible from the front photograph.
        outline=[(0,2),(18.5,2),(19.2,29),(14.9,34.3),(2.2,35.0),(0,32)]
        profile(f'door moulded silver {sign}',outline,-1.45,1.45,'gray_plastic',door,plane='YZ',bevel=.55)
        # Large slightly recessed textured panel on the outside face.
        outside=sign*1.52
        profile(f'door upper recessed field {sign}',[(3.1,18),(15.6,18),(15.6,29.3),(12.8,31.7),(3.1,31.7)],
                outside-sign*.1,outside+sign*.12,'silver_paint',door,plane='YZ',bevel=.32)
        for y in (2.5,16.0):
            box(f'door raised border {sign} {y}',(outside,y,24.7),(.3,.6,13.9),'gray_plastic',door,.18)
        box(f'door lower field {sign}',(outside,9,9.5),(.3,13,9.6),'gray_plastic',door,.30)
        for j in range(4):
            box(f'door leading mould rib {sign} {j}',(0,-.15,5.0+j*1.4),(3.3,1.0,.58),'gray_plastic',door,.20)
        cylinder(f'door front recessed fastener {sign}',(0,-.60,27.7),.52,.16,'gunmetal',door,axis=(0,1,0),segments=20)
        doors.append(carrier)
    return root,doors,face
