"""Fit one oblique prismatic carriage and three fixed-length, coplanar pin spans."""
from pathlib import Path
import json
import cmath
import math
import numpy as np
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
ORDER = ["upper", "eye", "heel"]
PITCH = 4.35 * .9 / 1280
frames = json.loads((HERE/"LINES.json").read_text())["frames"]
xy = np.array([[r["anchors"][k] for k in ["wrist",*ORDER]] for r in frames.values()])
reference = xy[3,0]
travel = xy[:,0,1] - reference[1]
vectors = xy[:,1:] - xy[:,None,0]
initial = np.arctan2(vectors[:,:,1],vectors[:,:,0])
def geometry(params):
    lengths, depth_slope, x_slope = params[:3], params[3], params[4]
    ang = params[5:].reshape(-1,3)
    magnification = 1 + travel * depth_slope
    base = np.column_stack((reference[0]+travel*x_slope, reference[1]+travel))
    tips = base[:,None,:] + magnification[:,None,None]*lengths[None,:,None]*np.stack((np.cos(ang),np.sin(ang)),axis=-1)
    return np.concatenate((base[:,None,:],tips),axis=1)

fit=least_squares(lambda p:(geometry(p)-xy).ravel(),np.r_[np.linalg.norm(vectors[3],axis=1),.00015,.026,initial.ravel()])
p=fit.x
axis=np.rad2deg(p[5:].reshape(-1,3))
# Wrist vertical ordinates from independent matching of the pin face. The held-out
# samples (300,304,306,310,314,317,323) are deliberately absent here.
timing={294:170,296:170,298:175,301:214,305:283,308:329,311:346,315:335,318:343,319:345,326:340,330:340,340:340,341:340}
result=dict(unit="metres",plane="world XZ, pixel angles measured clockwise from screen right; world Z points up",
    rest_frame=330, rest_wrist_px=reference.tolist(),pitch_m=PITCH,depth_m=4.35,
    rail_dx_per_pixel=float(p[4]),perspective_scale_per_pixel=float(p[3]),
    links={k:dict(from_pin="wrist",to_pin=k,length_m=round(float(l*PITCH),7),rest_pixels=round(float(l),4)) for k,l in zip(ORDER,p[:3])},
    poses={k:dict(wrist_y_px=int(xy[i,0,1]),angles_deg=dict(zip(ORDER,axis[i].round(6).tolist()))) for i,k in enumerate(frames)},
    carriage_timing=timing, max_fit_pivot_error_px=round(float(np.linalg.norm(geometry(p)-xy,axis=2).max()),3))
# The strap disappears behind the eye clevis. Set its hidden pickup from the
# width of the traced strap end, then close the two-link return on the visible axes.
def tip(joint,pose):
    return result["links"][joint]["length_m"]*cmath.exp(1j*math.radians(pose["angles_deg"][joint]))

rest=result["poses"]["330"]
k0,e0=tip("heel",rest),tip("eye",rest)
pickup=PITCH*complex(955-740,290-340)
rest_alignment=cmath.phase(e0-k0)-cmath.phase(complex(990-793,211-477))
strap=abs(pickup-k0)
clevis=abs(k0+(pickup-k0)*cmath.exp(1j*rest_alignment)-e0)
result["inferred_return_links"]={"assumption":"Pickup occluded beneath the eye at nominal pixel (955,290).",
    "heel_to_pickup_m":round(strap,7),"eye_to_pickup_m":round(clevis,7)}
for pose in result["poses"].values():
    k,e=tip("heel",pose),tip("eye",pose)
    span=abs(e-k)
    bend=math.acos(max(-1,min(1,(span**2+strap**2-clevis**2)/(2*span*strap))))
    tie=cmath.phase(e-k)+bend
    q=k+strap*cmath.exp(1j*tie)
    ram_end=PITCH*complex(1435-740,-55-340)*cmath.exp(1j*math.radians(pose["angles_deg"]["upper"]-rest["angles_deg"]["upper"]))
    pose["closed_chain_absolute_deg"]={"heel_to_pickup":round(math.degrees(tie),5),
        "eye_to_pickup":round(math.degrees(cmath.phase(q-e)),5),
        "eye_to_ram_trunnion":round(math.degrees(cmath.phase(ram_end-e)),5)}
(HERE/"MECH.json").write_text(json.dumps(result,indent=2),encoding="utf8")
print(json.dumps(result,indent=2))

