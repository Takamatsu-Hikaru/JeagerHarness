"""Check the opposite quarter-turn against the actual axle, swivel disc and all middle-car castings."""
from pathlib import Path
import json
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"nose3/triple"))
import verify


def test(path, arm, direction):
    parts = {g["id"]:g["pieces"] for g in verify.read(path/"scene.json")["parts"]}
    nose = [verify.stl_piece(path,arm+"_nose_car",p) for p in parts[arm+"_nose_car"]]
    mid = [verify.stl_piece(path,arm+"_mid_car",p) for p in parts[arm+"_mid_car"]]
    axis = np.array([51.9,0.,22.])
    angles = np.linspace(0,90*direction,181)
    # Rotation about X leaves the two X bounds exactly unchanged. Apart from
    # the bearing pin all parts are axially separated or share an end plane.
    candidates = [(a,b) for a in nose for b in mid if a.b[1,0] > b.b[0,0]+1.e-6
                  and b.b[1,0] > a.b[0,0]+1.e-6]
    hits = []
    best = .6
    for a,b in candidates:
        x0 = max(a.b[0,0],b.b[0,0])-.001
        x1 = min(a.b[1,0],b.b[1,0])+.001
        cut = verify.M.cube((x1-x0,100.,100.)).translate((x0,-50.,-25.))
        sample = a.shape ^ cut
        peer = b.shape ^ cut
        if sample.is_empty() or peer.is_empty():
            continue
        for deg in angles:
            trial = sample.translate(-axis).rotate((float(deg),0.,0.)).translate(axis)
            gap = trial.min_gap(peer,.6)
            best = min(best,gap)
            if gap <= 1.e-5:
                vol = float((trial^peer).volume())
                if vol>.001:
                    hits.append([a.name,b.name,float(deg),vol])
    return dict(groups=[len(nose),len(mid)],samples=len(angles),angle_deg=[0,90*direction],
                axial_overlap_candidates=[[a.name,b.name] for a,b in candidates],
                minimum_axle_radial_clearance_mm=best,positive_overlaps=hits)


if __name__ == "__main__":
    live=ROOT.parent/"toq-oh/export"
    result={arm:test(live/path,arm,d) for arm,path,d in
            [("p","scene_green_pink_C5",1),("y","scene_blue_yellow_B1",-1)]}
    output=ROOT/"notes/five/checks/wrist.json"
    verify.write(output,result)
    print(json.dumps(result,indent=1))
    if any(v["positive_overlaps"] for v in result.values()):
        raise SystemExit(1)
