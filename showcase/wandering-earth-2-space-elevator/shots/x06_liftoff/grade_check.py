"""Patch comparison on smoke, sky, hard surfaces and fire in final-size checks."""
from pathlib import Path
import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
BOXES = {
    700: {"sky":[666,4,694,30],"port cap":[75,110,136,171],"port fold":[242,180,282,230],
          "cradle shadow":[281,293,374,357],"right cap":[942,189,1036,269],
          "lower bank west":[100,450,350,514],"lower bank east":[1000,432,1250,492],
          "left jaw":[447,207,475,256],"belly":[620,109,702,160],"right flame":[733,100,751,146]},
    746: {"sky":[634,301,686,370],"right tower":[822,69,908,241],"west bay":[372,138,436,303],
          "belly":[641,118,690,168],"right flame":[703,100,724,125]},
}
def main():
    rows=["frame,region,film_R,film_G,film_B,render_R,render_G,render_B,film_L10,film_L90,render_L10,render_L90"]
    for f,regions in BOXES.items():
        ims=[cv2.imread(str(x))[:,:,::-1] for x in (HERE/'ref'/f'{f:04d}.jpg',HERE/'out/final'/f'{f:04d}.png')]
        for region,(x,y,xx,yy) in regions.items():
            patches=[im[y:yy,x:xx] for im in ims]
            means=[round(float(c),1) for patch in patches for c in patch.mean((0,1))]
            quantiles=[round(float(v),1) for patch in patches for v in np.percentile(cv2.cvtColor(patch,cv2.COLOR_RGB2GRAY),(10,90))]
            rows.append(",".join(map(str,[f,region,*means,*quantiles])))
    print("\n".join(rows))
    (HERE/"cmp/patches.csv").write_text("\n".join(rows)+"\n")

if __name__=="__main__":
    main()

