"""Compare movement inside the early smoke bank and the late tower flanks."""
from pathlib import Path
import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
REGIONS = [
    ("port crown",660,719,(27,46,156,137)),
    ("starboard crown",660,719,(438,72,544,145)),
    ("foreground wash",660,719,(100,212,575,262)),
    ("rising tower flanks",725,741,None),
]
def read(frame,source):
    file=HERE/"ref"/f"{frame:04d}.jpg" if source else HERE/"out/preview"/f"{frame:04d}.png"
    return cv2.resize(cv2.imread(str(file),cv2.IMREAD_GRAYSCALE),(640,282),interpolation=cv2.INTER_AREA)
def evaluate(name,first,last,box,source):
    # At half-resolution the high-speed tilt produces displacements up to
    # 15 pixels per frame. Give the pyramid enough neighbourhood support.
    movement=[]
    prev=read(first,source)
    for f in range(first+1,last+1):
        cur=read(f,source)
        flow=cv2.calcOpticalFlowFarneback(prev,cur,None,.5,4,21,4,7,1.35,0)
        if box:
            x,y,xx,yy=box
            flow=flow[y:yy,x:xx].reshape(-1,2)
        else:
            flow=np.concatenate([flow[15:150,171:243].reshape(-1,2),flow[15:150,429:500].reshape(-1,2)])
        movement.append(2*np.median(flow,axis=0))
        prev=cur
    return np.array(movement)
def main():
    rows=["region,first,last,reference_dx,reference_dy,render_dx,render_dy,median_vector_error"]
    for name,first,last,box in REGIONS:
        a,b=[evaluate(name,first,last,box,source) for source in (True,False)]
        numbers=[*np.median(a,axis=0),*np.median(b,axis=0),np.median(np.linalg.norm(a-b,axis=1))]
        rows.append(",".join([name,str(first),str(last),*[f"{v:.3f}" for v in numbers]]))
    # Smooth steam has few point features. Six-frame luminance change measures
    # the visible amount of rolling and coverage change without estimating flow.
    changes=[]
    for source in (True,False):
        stack=np.stack([read(f,source) for f in range(660,721)]).astype(np.float32)
        diff=np.abs(stack[6:]-stack[:-6])
        changes.append([diff[:,y:yy,x:xx].mean() for x,y,xx,yy in
                        ((12,30,154,171),(435,31,581,182),(59,210,583,263))])
    bank_rows=["region,film_6frame_luma_delta,preview_6frame_luma_delta"]
    for name,ref,render in zip(("port","starboard","foreground"),*changes):
        bank_rows.append(f"{name},{ref:.2f},{render:.2f}")
    (HERE/"cmp/bank_motion.csv").write_text("\n".join(bank_rows)+"\n")
    print("\n".join(bank_rows))
    print("\n".join(rows))
    (HERE/"cmp/motion_regions.csv").write_text("\n".join(rows)+"\n")
if __name__=="__main__":
    main()

