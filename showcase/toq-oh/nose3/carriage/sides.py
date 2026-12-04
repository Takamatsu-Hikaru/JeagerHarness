"""Refine photographed side tooling in E5 survey coordinates (F towards S)."""
from pathlib import Path
import json
import numpy as np
import manifold3d as md

ROOT=Path(__file__).resolve().parents[2]
F=json.loads((ROOT.parent/"toq-oh-wt-E5/cad_bg/features.json").read_text(encoding="utf8"))["features"]
M=md.Manifold
C=md.CrossSection
S=1.16

def union(shapes):return M.batch_boolean(shapes,md.OpType.Add) if shapes else M()
def rect(a,b,c,d,r=0.0):
    outline=C.square((b-a-2*r,d-c-2*r)).translate((a+r,c+r))
    return outline.offset(r,circular_segments=20) if r else outline
def polygon(points):
    p=np.array(points,dtype=float)
    area=np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1))
    return C([p if area>0 else p[::-1].copy()])
def wall(cs,side,lo,hi,scale=(1.,1.)):
    a,c,b,d=cs.bounds();x,z=.5*(a+b),.5*(c+d)
    prism=cs.translate((-x,-z)).extrude(hi-lo,scale_top=scale).translate((x,z,0))
    # Positive extrusion grows outwards; X and Z use the photographic survey scale.
    return prism.transform(((S,0,0,0),(0,0,side,side*lo),(0,S,0,0)))
def relief(cs,side,lo,break_depth,hi,shrink):
    a,c,b,d=cs.bounds()
    return wall(cs,side,lo,break_depth)+wall(cs,side,break_depth,hi,
                (max(.6,1-2*shrink/(b-a)),max(.48,1-2*shrink/(d-c))))
def frame(cs,inset):return cs-cs.offset(-inset,circular_segments=16)

def skirt(car,old):
    pieces=[old];cuts=[];new=[];fine=[];holes=[]
    extent={"a":(51.3,110.3),"b":(118.6,170.6),"c":(183.1,206.5),"d":(214.6,305.8)}
    for side,word in [(-1,"left"),(1,"right")]:
        rows=[x for x in F if x["car"]==car and x["plane"]==word]
        prefix=car+"_"+word+"_"
        # The toe of each narrow panel has material behind it even below the main casting.
        l,r=extent[car]
        skirt_edge=[(l,4.25),(l+.38,2.35),(l+.85,2.08),(r-.74,2.08),
                    (r-.25,2.42),(r,4.51),(r,8.33),(l,8.33)]
        pieces.append(relief(polygon(skirt_edge),side,18.91,20.22,20.46,.16))
        for f in rows:
            label=f["id"].removeprefix(prefix)
            if label.startswith("shoe"):
                points=np.array(f["poly"]);a,c=points.min(axis=0);b,d=points.max(axis=0)
                # Face, lower step, latch and corner pegs were drawn in the same photo.
                # Cut the traces out of the front of the old skirt and form a backed box.
                mask=rect(a-.12,b+.12,max(0,c-.18),8.35)
                cuts.append(wall(mask,side,20.29,22))
                outline=polygon([(a+.18,3.25),(a+1.20,2.45),(b-1.36,2.38),
                    (b-.24,3.14),(b-.40,7.49),(b-1.12,8.34),(a+1.20,8.34),(a+.39,7.59)])
                new.append(relief(outline,side,19.84,20.72,20.94,.24))
                toe=polygon(points)
                new.append(relief(toe,side,19.86,20.77,21.45,.52))
                # A short folded ridge below the catch, with inclined returns at both ends.
                catch=next((q for q in rows if q["id"].startswith(prefix+"handle") and
                            a<np.mean(q["poly"],axis=0)[0]<b),None)
                if catch:
                    px=np.array(catch["poly"])[:,0];x0,x1=px.min()-.64,px.max()+.53
                    ridge=polygon([(x0,6.22),(x0+.68,6.89),(x1-.80,6.93),(x1,6.32),
                                   (x1-.66,6.50),(x0+.72,6.48)])
                    new.append(relief(ridge,side,20.87,21.06,21.24,.055))
                for q in rows:
                    tag=q["id"].removeprefix(prefix)
                    if tag.startswith("stud") and a+.75<q["circle"][0]<b-.75:
                        x,z,radius=q["circle"]
                        if 4.55<z<7.93:
                            disk=C.circle(radius*.92,14).translate((x,z))
                            new.append(relief(disk,side,20.85,21.015,21.10,.038))
            elif label.startswith("frame"):
                if "rect" in f:a,b,c,d=f["rect"]
                else:
                    p=np.asarray(f.get("poly",f.get("path")));a,c=p.min(0);b,d=p.max(0)
                # In 709 the four vertical marks sit in a grille that continues down to the sill.
                if car=="d" and side<0:c=2.75
                outer=rect(a-.035,b+.035,c,d,.20)
                cuts.append(wall(outer.offset(.075),side,19.96,22.0))
                new.append(relief(outer,side,19.54,20.70,20.99,.15))
                nx=3 if b-a<6.9 else 5
                dx=(b-a-.68)/nx;dz=(d-c-.53)/3
                for j in range(3):
                    for i in range(nx):
                        x=a+.34+dx*i;z=c+.265+dz*j
                        aperture=rect(x+.09,x+dx-.09,z+.085,z+dz-.085,.115)
                        # Widen the mouth. A shallow return, web and common dark floor read in raking light.
                        fine.append(wall(aperture,side,20.16,21.16,(1.24,1.27)))
            elif label.startswith("panel") and "path" in f:
                p=np.array(f["path"]);x,z=p.mean(axis=0)
                if np.ptp(p[:,1])>2. and l+.35<x<r-.35:
                    # Beside the raised fold is a narrow reveal; stop before the outer sill.
                    lo=max(2.35,min(p[:,1]));hi=min(8.40,max(p[:,1]))
                    if hi>lo+.15:
                        fine.append(wall(rect(x+.19,x+.33,lo,hi,.04),side,20.14,20.76))
            elif label.endswith("screw_well") and "circle" in f:
                x,z,rad=f["circle"];holes.append(wall(C.circle(rad+.035,72).translate((x,z)),side,17.35,22.3))
            elif label.startswith("tab") and "rect" in f:
                a,b,c,d=f["rect"]
                if b-a>4 and c<=7.4 and d<8.3:
                    # The B rear service hatches have a shadow below the tiny clasp.
                    mount=rect(a-.68,b+.68,c-1.24,d+.62,.24)
                    new.append(relief(mount,side,20.24,20.56,20.76,.15))
                    fine.append(wall(rect(a+.45,b-.45,c-.33,c-.14,.055),side,20.57,20.89))
    mould=(union(pieces)-union(cuts)+union(new))-union(fine+holes)
    if car=="b":
        # The inboard return passes the knee trunnion as B spreads; retain its original clearance here.
        keepout=M.cube((7.1,2.7,11.4)).translate((194.35,-20.39,-.3))
        mould-=keepout-old
    if car=="a":
        for x in (64.6,88.0):
            clear=wall(rect(x-4.65,x+4.65,19.25,28.35,.22),-1,13.732,17.1)
            mould-=clear
            for x0 in (x-2.46,x+2.46):
                heel=wall(rect(x0-.62,x0+.62,19.90,21.16,.19),-1,13.709,15.99)
                finger=relief(rect(x0-.69,x0+.69,19.95,27.37,.35),-1,15.52,16.26,16.59,.15)
                mould+=heel+finger
    return mould

PANE_DROP=.285
def windows(car,pieces):
    seat=[];edge_trim=[];door_edge=[];old_door=[]
    for f in F:
        if f["car"]!=car or f["plane"] not in ("right","left"):continue
        sign=1 if f["plane"]=="right" else -1
        if f["id"].endswith("_door_bead"):
            a,b,c,d=f["rect"]
            rim=rect(a-.07,b+.07,c-.065,d+.065,.31)
            door_edge.append(wall(frame(rim,.22),sign,18.78,20.1))
            edge_trim.append(wall(frame(rim.offset(.17),.74),sign,19.0,20.1))
            for lo,hi in [(c-.2,17.49),(27.101,d+.14)]:
                old_door.append(wall(rect(a-.2,b+.2,lo,hi),sign,18.90,20.14))
        if f["kind"]!="pad" or "rect" not in f:continue
        a,b,c,d=f["rect"];base=f["base"];r=f.get("r",.20)
        plate=rect(a,b,c,d,r)
        # Recess the existing grit insert. The side of the mould tapers into its perimeter.
        opening=plate.offset(.045,circular_segments=20)
        seat.append(wall(opening,sign,base-.025-PANE_DROP-.003,base+.52,
                         (1+.38/(b-a),1+.38/(d-c))))
        edge_trim.append(wall(plate.offset(.58,circular_segments=20),sign,base,base+.64))
    seams=union(door_edge);pockets=union(seat)
    grey=pieces[car+"__grey"]-union(edge_trim+old_door)-pockets-seams
    if car=="d":
        # The grey window band terminates against the actual shoulder-guide boss.
        grey-=pieces["rail_plate_boss__grey"]
    body=pieces[car+"__body"]-pockets-seams
    white=pieces[car+"__white"]-seams
    pane=pieces[car+"__grey_pebble"]
    pad=union([m.translate((0,-PANE_DROP*(1 if m.bounding_box()[1]>0 else -1),0)) for m in pane.decompose()])
    # Old pad bottoms and crests must sit on the same translated seat.
    grain=window_grain(pieces[car+"_texture__grey_pebble"])-grey-body
    return {car+"__grey":grey,car+"__body":body,car+"__white":white,
            car+"__grey_pebble":pad,car+"_texture__grey_pebble":grain}

def window_grain(shape):
    fine=[]
    for part in shape.decompose():
        a,b,c,x1,y1,z1=part.bounding_box();sign=1 if b>0 else -1
        back=min(sign*b,sign*y1)
        def face(v):
            x,y,z=v.T;h=y*sign-back
            border=np.minimum.reduce((x-a,x1-x,z-c,z1-z))
            taper=np.clip((border-.09)/.21,0,1)
            # Reuse the mould's dense triangle grid. Keep its planar underside and periphery exact.
            grain=(.018+.008*np.sin(19.7*x+12.9*z)+.007*np.sin(12.1*x-22.4*z)+.004*np.cos(28.2*z+8.7*x))
            top=.003+np.maximum(h-.003,0)*.16+taper*grain
            v[:,1]=sign*(back+np.where(h>.0019,top,h)-PANE_DROP)
            return v
        fine.append(part.warp_batch(face))
    return union(fine)

def build(group,pieces):
    answer={}
    for car in ("ab" if group=="lower" else "cd"):
        name=car+"__black";answer[name]=skirt(car,pieces[name])
        answer.update(windows(car,pieces))
    return answer
