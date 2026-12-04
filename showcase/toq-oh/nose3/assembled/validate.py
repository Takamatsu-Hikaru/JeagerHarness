"""Interference on the published train motion, with the individual moulds retained."""
from itertools import product
import json
import numpy as np
import manifold3d as md
from geometry import M, PIN, box, cylinder_y
import assembly_io as io

def corners(bounds):
    b=np.array(bounds).reshape(2,3)
    return np.array(list(product(*b.T)))

def transformed_bounds(points,matrix):
    cloud=points@matrix[:3,:3].T+matrix[:3,3]
    return cloud.min(axis=0),cloud.max(axis=0)

def nearby(a,b,limit):
    return np.all(a[0]<=b[1]+limit) and np.all(b[0]<=a[1]+limit)

def stl_bounds(path):
    data=np.memmap(path,dtype=[("normal","<f4",3),("v","<f4",(3,3)),("a","<u2")],mode="r",offset=84)
    pts=data["v"].reshape(-1,3)
    return np.array([pts.min(axis=0),pts.max(axis=0)])

def main():
    scene=json.loads((io.LIVE/"scene.json").read_text(encoding="utf8"))
    anim=json.loads((io.LIVE/"animation.json").read_text())
    assert (io.LIVE/"animation.json").read_bytes()==(io.BASE/"animation.json").read_bytes()
    revision=scene["source"]["revision"]
    local=io.OUT/"solids"; solids={}; pieces={}
    for rec in json.loads((local/"parts.json").read_text()):
        name=rec["name"];d=np.load(local/(name+".npz"))
        s=M(md.Mesh(d["v"],d["f"]))
        assert s.status()==md.Error.NoError and s.volume()>0,name
        solids[name]=s;pieces[name]=corners(s.bounding_box())
    assert {"sole_fork","cab_L","cab_R","toe_cap_L","toe_cap_R","pivot_recess_bushing"}<=solids.keys()
    connected={name:[float(s.volume()) for s in solid.decompose()] for name,solid in solids.items()}
    assert all(len(v)==1 or k.startswith("white_wedge_") for k,v in connected.items()),connected
    limits=np.vstack(list(pieces.values()));env=corners([limits.min(0),limits.max(0)])
    track={k:np.array(v).reshape(-1,4,4) for k,v in anim["tracks"].items()}
    f=track["f_nose"];lower=track["lower"]
    rel=np.linalg.inv(lower)@f
    angles=np.degrees(np.arctan2(rel[:,0,2],rel[:,0,0]))
    axis_error=np.linalg.norm(rel@np.r_[PIN,1]-np.r_[PIN,1],axis=1).max()
    assert axis_error<.0001 and abs(angles[55]-90)<.001 and abs(angles[391])<.001
    fixed={};unique={};bounds={}
    for group in scene["parts"]:
        if group["id"]=="f_nose":continue
        poses=np.linalg.inv(track[group["id"]])@f
        # For each peer this bounds every point in every actual intervening frame.
        for peer in group["pieces"]:
            name=peer["name"];path=io.LIVE/peer["mesh"];b=stl_bounds(path);bounds[name]=b
            for frame,mat in enumerate(poses):
                bb=transformed_bounds(env,mat)
                if not nearby(bb,b,.35):continue
                key=(name,tuple(mat.round(5).ravel()))
                unique.setdefault(key,(frame,mat))
                if name not in fixed:fixed[name]=io.from_stl(path)
    prox={};pose_pairs=0;collisions=[];min_clearance={};limit=.32
    for (name,_),(frame,mat) in unique.items():
        if name not in prox:
            # A/B material STL includes the entire car. Only intersect its mesh inside
            # the envelope reached at any retained pose. The extra millimetre keeps
            # the numerical cut faces beyond the distance search.
            bb=np.array([transformed_bounds(env,m) for (n,_),(_,m) in unique.items() if n==name])
            prox[name]=fixed[name]^box(bb[:,0].min(axis=0)-1,bb[:,1].max(axis=0)+1)
        stationary=prox[name]
        if stationary.is_empty():continue
        for leaf,s in solids.items():
            if not nearby(transformed_bounds(pieces[leaf],mat),bounds[name],limit):continue
            moving=s.transform(mat[:3,:]);pose_pairs+=1
            gap=moving.min_gap(stationary,limit)
            if gap<limit and (name not in min_clearance or gap<min_clearance[name]["gap_mm"]):
                min_clearance[name]=dict(gap_mm=gap,frame=frame,part=leaf)
            if gap<1.e-5:
                vol=(moving^stationary).volume()
                if vol>1.e-6:collisions.append(dict(frame=frame,part=leaf,peer=name,volume_mm3=vol))
    # A solid plug replacing the real bore crosses the actual fixed shaft at rest.
    shaft=fixed["foot_pin__pin"]
    witness=(shaft^cylinder_y(PIN[0],PIN[2],2.,17.,18.)).volume()
    assert witness>1.
    record=dict(revision=revision,base="E5 green 1.16",units="mm",frames=len(f),
                frame_pose={str(k):float(angles[k]) for k in [0,25,40,55,336,351,366,391]},
                fixed_axis_max_error_mm=float(axis_error),peer_meshes_total=len(bounds),
                peers_reaching_head=sorted(fixed),candidate_pose_pairs=pose_pairs,
                clearance_search_mm=limit,closest_per_peer=min_clearance,
                interference=collisions,plug_positive_control_mm3=witness,
                mould_objects=len(solids),shell_components={k:len(v) for k,v in connected.items() if len(v)>1})
    io.write_json(io.OUT/revision/"checks.json",record)
    print(json.dumps(record,indent=1))
    assert not collisions,"Published geometry interferes on the actual parent-relative motion"

if __name__=="__main__":main()
