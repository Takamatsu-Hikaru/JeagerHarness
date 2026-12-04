import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import json
import random
from slabs import Section, SHOT, palette, run_in


def build():
    lines = json.loads((SHOT/"LINES.json").read_text())["frames"]["2889"]["lines"]
    material = palette()
    rng = random.Random(481)
    # The port flange passes in front of the outer end of the station's arm.
    # The outer panel and its return are farther away and slide more slowly.
    for index,(edge,end,depth) in enumerate([
            ("bulkhead.port_flange","bulkhead.recess",58),
            ("bulkhead.recess","bulkhead.outer_fold",68),
            ("bulkhead.outer_fold",None,87)]):
        line = lines[edge]["pts"]
        x = line[1][0]
        width = lines[end]["pts"][1][0]-x if end else 115
        c = x+width/2
        s = Section("Spine return / fluted web "+str(index+1),2889,(c,282),depth)
        head, foot = -460, 800
        s.box(x+4,head+18,width-2,foot-head-18,0,-26,"black",ch=13)
        s.box(x+8,head+52,width-10,foot-head-75,3,-12,"iron",ch=9)
        for k in range(5):
            y=head+k*251
            s.box(x+16,y+8,width*.67,240,5,2,"panel2" if k%3==2 else "shaft",ch=8)
            s.box(x+width*.79,y+16,width*.15,217,4,0,"iron",ch=5)
            s.box(x+23,y+21,width*.38,56,6,5,"shaft",ch=4)
            for j in range(5):
                xx=x+rng.uniform(25,width*.82)
                yy=y+rng.uniform(18,211)
                s.box(xx,yy,rng.uniform(1,4),rng.uniform(4,31),6.6,4,"panel2")
            s.bar((x+width*.28,y+227),(x+width*.55,y+226),2,8,4,"panel")
        for j in range(6):
            xx=x+j*2.6
            s.bar((xx-9,head),(xx+11,foot),2.2 if j%2 else 3.5,11-j*.5,0,
                  "panel2" if j in (0,4) else "iron")
        s.seam(line,3,14,"shaft")
        path = [(2866,1710,-35,.86),(2873,1420,8,.92),(2881,1312,175,.98),
                (2889,c,282,1),(2895,c-49,302,1.08),(2901,c-81,415,1.13),
                (2905,c-107,502,1.17),(2909,c-156,910,1.20),
                (2913,c-215,1385,1.24),(2917,c-274,1670,1.29),(2922,c-324,1970,1.36)]
        # Keep all three edges on their distinct tracks as the bank enters frame.
        for j in range(3):
            f,xx,y,scale=path[j]
            path[j]=(f,xx+index*width*.78,y,scale)
        run_in(s.finish(material,path),2866)
