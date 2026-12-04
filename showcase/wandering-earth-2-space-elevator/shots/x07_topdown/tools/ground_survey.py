"""Survey the launch installation in the original ground SfM gauge. Run with Python -P."""
from pathlib import Path
import json
import cv2
import numpy as np

SHOT=Path(__file__).resolve().parents[1]
ASSET=SHOT.parents[1]/'assets/x07_launch_island'
CAM={k['f']:k for k in json.loads((SHOT/'sfm/keys_0.json').read_text())}
FRAMES=(829,841,853,865,881,899,917,930)
FPX=37.02*1280/36
# z = A*x+B*y+C for the water. Its normal is independent of the upward cable axis.
A,B,C=.01264,-.53931,-1.5
def mat(f):
 a,b,c=np.deg2rad(CAM[f]['rot']); sx,sy,sz=np.sin([a,b,c]);cx,cy,cz=np.cos([a,b,c])
 return np.array([[cz*cy,cz*sy*sx-sz*cx,cz*sy*cx+sz*sx],[sz*cy,sz*sy*sx+cz*cx,sz*sy*cx-cz*sx],[-sy,cy*sx,cy*cx]])
def ray(f,px):
 d=mat(f)@np.array([(px[0]-640)/FPX,(282-px[1])/FPX,-1]);return np.array(CAM[f]['loc']),d/np.linalg.norm(d)
def at(f,uv,h):
 c,d=ray(f,uv);t=(A*c[0]+B*c[1]+C+h-c[2])/(d[2]-A*d[0]-B*d[1]);return c+d*t
def project(f,p):
 t=mat(f).T@(np.array(p)-CAM[f]['loc']);return np.array([640-FPX*t[0]/t[2],282+FPX*t[1]/t[2]])
def tri(obs):
 bs=[];rhs=[]
 for f,uv in obs.items():
  c,d=ray(f,uv);b=np.eye(3)-np.outer(d,d);bs.append(b);rhs.extend(b@c)
 return np.linalg.lstsq(np.vstack(bs),rhs,rcond=None)[0]
def planeoff(p):
 return p[2]-A*p[0]-B*p[1]-C
def pxi(v):return [int(round(x)) for x in v]
frames={str(f):{'anchors':{},'lines':{}} for f in FRAMES}
anchors={}; structures={}
def point(name,observations):
 p=tri(observations);anchors[name]=list(p)
 for f,uv in observations.items():
  if f in FRAMES:frames[str(f)]['anchors'][name]=list(uv)
 print(name,'height',round(planeoff(p),2),'max err',round(max(np.linalg.norm(project(f,p)-uv) for f,uv in observations.items()),2))
 return p
# Coordinates follow the same physical vertices across frames. Each independently determines relief.
mast=point('apron.mast_tip',{865:(1147,519),869:(1079,510),881:(944,491),899:(842,477),917:(792,470),930:(769,467)})
quay=point('berth.se_corner',{853:(1176,95),865:(1030,192),869:(992,215)})
roof=point('terminal.ne_corner',{899:(1017,34),901:(1002,51),917:(945,117),930:(902,150)})
wall=point('breakwater.outer_tip',{899:(1175,495),917:(1044,484),930:(988,480)})
def trace(name,f,pts,h,kind):
 world=[at(f,pt,h).tolist() for pt in pts]
 structures[name]={'world':world,'height':h,'kind':kind}
 frames[str(f)]['lines'][name]={'kind':kind,'pts':[list(x) for x in pts]}
 return np.array(world)
trace('berth.inner_west',865,[(750,55),(803,68),(956,114),(962,91),(772,36)],planeoff(quay),'step')
trace('berth.seawall',865,[(792,106),(1031,192),(1048,127)],planeoff(quay),'silhouette')
trace('terminal.roof',917,[(732,68),(757,65),(804,73),(943,115),(930,164),(911,182),(772,137)],planeoff(roof),'fold')
trace('terminal.quay',899,[(731,69),(775,50),(939,102),(962,132)],planeoff(roof)-.55,'silhouette')
trace('breakwater.wall',930,[(988,480),(1009,478),(1016,503),(1026,564),(1001,564)],planeoff(wall),'silhouette')
trace('coast.waterline',930,[(290,279),(263,329),(226,379),(201,448),(176,512),(165,564)],.10,'silhouette')
trace('apron.east_wall',853,[(829,80),(911,121),(977,172),(1029,228),(1067,292),(1090,341)],3.55,'silhouette')
trace('apron.west_wall',881,[(251,345),(223,389),(197,445),(177,498),(161,550)],3.55,'silhouette')
trace('apron.lane',829,[(1042,4),(1009,33),(965,67),(935,95),(910,117),(876,143)],3.56,'paint')
trace('apron.lane_return',829,[(1048,144),(1067,121),(1099,107),(1136,102),(1163,108),(1193,125)],3.56,'paint')
trace('apron.outer_lane',841,[(1069,375),(1088,365),(1109,361),(1129,362),(1154,373)],3.56,'paint')
trace('apron.mast',899,[(806,483),(842,477)],planeoff(mast),'silhouette')
# Use measured ring arcs in the water-plane metric, accounting for foreshortening of world Y.
arc=np.r_[structures['apron.east_wall']['world'],structures['apron.west_wall']['world']]
xy=arc[:,:2]*[1,np.sqrt(1+B*B)]
xc,yc,k=np.linalg.lstsq(np.c_[2*xy,np.ones(len(xy))],(xy*xy).sum(axis=1),rcond=None)[0]
print('ring',xc,yc, np.sqrt(k+xc*xc+yc*yc))
data={'plane':[A,B,C],'ring':[xc,yc/np.sqrt(1+B*B),np.sqrt(k+xc*xc+yc*yc)],'anchors':anchors,'structures':structures}
(ASSET/'survey.json').write_text(json.dumps(data,indent=2))
(SHOT/'ground_lines.json').write_text(json.dumps({'shot':'x07_topdown','frames':frames,'parts':{'apron':{'shape':'open annular launch apron with radial hoists'},'berth':{'shape':'piled quay around two water slips'},'terminal':{'shape':'notched quay with a long shed roof'},'breakwater':{'shape':'paved narrow pier'},'coast':{'shape':'curved beach face and low-rise port'}},'ratios':['Frame 865: eastern berth face spans 239 horizontal pixels (19% of frame width).']},indent=2))

