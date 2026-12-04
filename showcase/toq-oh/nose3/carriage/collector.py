"""Folded collector seen in 708/710, using the original top shoes and their spacing."""
import manifold3d as md
import numpy as np

M=md.Manifold
C=md.CrossSection

def section(points,lo,hi,radius=0):
    profile=C([np.asarray(points,dtype=float)])
    if profile.is_empty():profile=C([np.asarray(points[::-1],dtype=float)])
    if radius:profile=profile.offset(-radius).offset(radius,circular_segments=24)
    return profile.extrude(hi-lo).rotate((90,0,0)).translate((0,hi,0))

def link(a,b,radius,lo,hi):
    disk=C.circle(radius,28)
    return (disk.translate(a)+disk.translate(b)).hull().extrude(hi-lo).rotate((90,0,0)).translate((0,hi,0))

def rounded_mask(bounds):
    lo,hi=np.array(bounds).reshape(2,3)
    r=min(.53,float(min(hi-lo))*.28)
    block=M.cube(tuple(hi-lo-2*r)).translate(tuple(lo+r))
    return block.minkowski_sum(M.sphere(r,20))

def build(original,body):
    # The two collector shoes, curled tips and stamped top cap are the topmost shells in S4.
    top=[p for p in original.decompose() if p.bounding_box()[2]>50.5]
    # Seen from below, each shoe has a rolled lower corner while the contact face is flat.
    shoes=[]
    for piece in top:
        box=piece.bounding_box()
        if box[1]>-10 and box[4]<10:
            shoes.append(piece ^ rounded_mask(box))
        if box[4]-box[1]<30:continue
        runner=piece;mask=rounded_mask(box)
        for tip in top:
            t=list(tip.bounding_box())
            if abs(box[0]-t[0])>.02 or t[4]-t[1]>4:continue
            runner+=tip;t[5]=box[5];mask+=rounded_mask(t)
        shoes.append(runner ^ mask)
    upper=M.batch_boolean(shoes,md.OpType.Add)
    hub=(114.0,41.72);head=(120.5,46.2);foot=(122.8,37.1)
    core=section([(119.65,36.60),(125.18,36.60),(124.70,45.98),(120.07,45.98)],-3.10,3.10,.28)
    roots=[core,section([(119.68,36.24),(125.55,36.24),(125.30,37.37),(120.05,37.37)],-6.95,6.95,.25)]
    for sign in (-1,1):
        interval=lambda a,b:tuple(sorted((sign*a,sign*b)))
        # The two short outer cheeks catch the light around each pin. The open V shows the ribbed foot.
        roots.extend([link(hub,foot,.56,*interval(4.46,5.43)),link(hub,head,.57,*interval(5.38,6.42)),
                      link((112.77,41.72),(115.62,41.72),.79,*interval(4.35,6.52)),
                      link(head,head,.84,*interval(3.04,6.57)),link(foot,foot,.77,*interval(3.02,5.56))])
        for x in (112.93,115.39):
            roots.append(link((x,41.72),(x,41.72),.47,*interval(6.38,6.75)))
        for z in (37.85,38.64,39.43,40.22,41.01,41.80,42.59,43.38):
            roots.append(section([(119.91,z-.10),(124.64,z-.10),(124.64,z+.13),(119.91,z+.13)],
                                 *interval(3.05,3.26),.06))
    frame=M.batch_boolean(roots,md.OpType.Add).scale((1.16,1,1.16))
    # Trim the metal at the draft of the actual green plinth, on both sides.
    # Keep the mating surfaces distinct through the independent float32 STL exports.
    return (upper+frame)-(body+body.translate((0,0,.0003)))
