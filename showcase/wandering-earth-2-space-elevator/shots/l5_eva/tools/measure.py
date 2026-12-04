"""Read film/render region medians (source pixels) for the four principal materials."""
from pathlib import Path
import cv2,numpy as np,sys,json
P=Path(__file__).resolve().parents[1]
REGIONS=[
 (2320,'opening locker face',[(770,26),(853,23),(850,73),(767,74)]),
 (2320,'black sky',[(200,280),(405,280),(405,490),(200,490)]),
 (2340,'linen shell underside',[(404,118),(442,31),(509,40),(477,130)]),
 (2380,'near case door',[(177,311),(291,217),(307,305),(188,395)]),
 (2380,'case underside',[(208,411),(333,334),(402,340),(287,413)]),
 (2380,'lit near thigh',[(535,137),(566,136),(567,166),(536,176)]),
 (2400,'truss web',[(864,201),(900,198),(1087,289),(1068,318)]),
 (2452,'pressure hatch',[(647,92),(712,92),(712,210),(647,210)]),
 (2474,'right drive case',[(895,275),(1051,286),(1052,464),(891,465)]),
 (2474,'lower shield',[(61,381),(345,378),(351,500),(61,501)]),
 (2474,'shaft black',[(1111,184),(1232,173),(1238,314),(1114,320)])]
quality=sys.argv[1] if len(sys.argv)>1 else 'final'
out=[]
for f,part,poly in REGIONS:
    path=P/'out'/quality/f'{f}.png'
    if not path.exists():continue
    mask=np.zeros((564,1280),np.uint8)
    cv2.fillPoly(mask,[np.array(poly,np.int32)],1);mask=mask.astype(bool)
    def stat(p):
        im=cv2.resize(cv2.imread(str(p)),(1280,564))
        return np.rint(np.median(im[mask],axis=0)[::-1]).astype(int).tolist()
    ref=stat(P/'ref'/f'{f}.jpg');ours=stat(path)
    out.append([f,part,ref,ours]); print(f,part,ref,ours)
(P/'cmp'/('regions_'+quality+'.json')).write_text(json.dumps(out,indent=1))
