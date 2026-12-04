"""Digitised features in film pixels. Re-express repeated rigid outlines in their pin frames."""
import json
import math
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
NAMES = ("upper", "wrist", "eye", "heel")
POINTS = {
    296: [(718,32),(735,170),(986,57),(787,305)],
    305: [(720,141),(738,283),(988,157),(791,420)],
    318: [(721,196),(739,343),(990,215),(792,480)],
    330: [(722,193),(740,340),(990,211),(793,477)],
    340: [(722,193),(740,340),(990,211),(793,477)],
}
# Frame 330. Each path bounds a different solid, a stepped facing or the route of a pipe.
PROFILES = {
    "rocker.cheek": ("upper","wrist",[(685,186),(692,171),(715,147),(724,148),(771,181),(775,195),(838,230),(843,248),(769,352),(735,369),(705,347),(742,288),(751,282),(692,217),(685,206)]),
    "rocker.rail": ("upper","wrist",[(726,151),(743,102),(785,39),(814,-5),(969,-7),(947,55),(901,126),(861,173),(810,218),(775,200)]),
    "drawbar.cheek": ("wrist","eye",[(706,332),(714,317),(747,286),(829,249),(938,203),(959,179),(975,162),(995,156),(1018,161),(1037,179),(1043,199),(1041,220),(1031,242),(1009,260),(963,284),(851,333),(776,370),(752,386),(737,386),(722,378),(709,362)]),
    "drawbar.facing": ("wrist","eye",[(708,338),(716,320),(750,286),(936,203),(942,206),(958,243),(777,360),(751,374),(735,377),(720,369),(711,358)]),
    "heel.cast": ("wrist","heel",[(710,327),(742,312),(826,310),(850,329),(812,406),(786,451),(816,468),(812,495),(792,506),(767,484),(708,454),(685,440),(680,424),(687,394)]),
    "heel.pad": ("wrist","heel",[(686,403),(711,337),(743,327),(825,315),(793,388),(759,429),(743,444),(723,452),(709,452),(690,444),(680,428)]),
    "tie.strap": ("heel","eye",[(776,468),(785,446),(855,343),(898,298),(938,271),(960,278),(967,292),(952,311),(913,345),(839,469),(815,495),(804,501),(790,499),(778,491)]),
    "tie.slot": ("heel","eye",[(917,331),(923,317),(944,300),(957,300),(964,307),(956,319),(934,338),(921,341)]),
    "key.spine": ("wrist","eye",[(651,297),(694,282),(701,277),(741,269),(751,281),(734,308),(700,334),(682,338),(665,330),(649,318)]),
}
# Housing aft of the eye, along the upper right ram. Paths are corner, gland, rod and outer clevis.
RAM = {
    296: [(986,57),(1052,14),(1118,-8),(1223,-57)],
    305: [(988,157),(1053,118),(1127,79),(1224,24)],
    318: [(990,215),(1057,175),(1130,132),(1234,67)],
    330: [(990,211),(1057,171),(1130,128),(1234,63)],
    340: [(990,211),(1057,171),(1130,128),(1234,63)],
}
# Visible centrelines. The first end of each hose dives into a ferruled port.
HOSES = {
    296: [[(838,84),(861,46),(890,-9)],[(851,88),(898,42),(944,-5)],[(851,268),(924,220),(1028,161),(1152,110),(1228,95),(1277,94)]],
    305: [[(836,176),(876,114),(916,51),(942,-6)],[(849,187),(919,103),(974,60),(1044,9),(1069,-5)],[(855,383),(930,319),(1029,251),(1136,196),(1229,169),(1275,164)]],
    318: [[(836,233),(886,157),(928,84),(948,28),(960,-6)],[(850,248),(909,174),(974,119),(1042,65),(1091,22),(1112,-5)],[(855,436),(929,382),(1031,309),(1135,255),(1229,223),(1277,216)]],
    330: [[(836,230),(885,155),(927,82),(947,27),(959,-6)],[(850,244),(908,172),(974,115),(1041,61),(1090,19),(1112,-6)],[(855,431),(929,377),(1032,305),(1134,250),(1227,219),(1277,211)]],
}
HOSES[340] = HOSES[330]
SOCKET = [(615,307),(621,291),(640,285),(658,286),(674,299),(690,307),(694,326),(711,332),(726,330),(729,342),(715,349),(713,377),(726,375),(730,386),(721,391),(687,393),(674,398),(622,396),(612,383)]
PARTS = {
    "rocker":"Fork on upper carriage pin to wrist. Fat rear guide and paired upper yoke.",
    "drawbar":"Nearest dogbone, wrist to hydraulic eye, with shallow forged facing.",
    "heel":"Broad lower knuckle, wrist to heel. Dark inner web and pale outer toe.",
    "tie":"Rear return link from heel to a concealed pickup beneath hydraulic eye.",
    "key":"Sliding steel key on wrist approaches the open crown of the hull receiver.",
    "ram":"Swivel clevis, gland, exposed chrome rod and barrel, on eye axis.",
    "lines":"Two small pressure hoses behind yoke and a large black ferruled return at heel.",
    "socket":"Stationary car-side receiver. Open at top and right with two short guide ears.",
    "pins":"Concentric cap steps on upper, wrist, eye and heel axes.",
}

def transformed(path,a,b,new_a,new_b):
    def c(p): return complex(*p)
    z=(c(new_b)-c(new_a))/(c(b)-c(a))
    pp=[c(new_a)+(c(p)-c(a))*z for p in path]
    return [[round(p.real),round(p.imag)] for p in pp]

def circle(c,rx,ry):
    return [[round(c[0]+rx*math.cos(t)),round(c[1]+ry*math.sin(t))] for t in np.linspace(0,2*math.pi,33)]

def generate():
    frames={}
    table=[]
    base=dict(zip(NAMES,POINTS[330]))
    for f,ps in POINTS.items():
        anchors=dict(zip(NAMES,ps))
        anchors["socket"]=(711,342)
        lines={}
        def add(n,kind,p,closed=False):
            p=list(p)
            lines[n]=dict(kind=kind,pts=p+[p[0]] if closed else p)
        for name,(a,b,pts) in PROFILES.items():
            p=transformed(pts,base[a],base[b],anchors[a],anchors[b])
            if name=="key.spine":
                # Jaw extends horizontally into the receiver after the broad head has landed.
                left={296:650,305:652,318:653,330:632,340:643}[f]
                for v in p:
                    v[0]+=round((left-min(q[0] for q in pts))*max(0,min(1,(747-v[0])/95)))
            add(name,"step" if name.endswith(("pad","facing","slot")) else "silhouette",p,True)
        for name,rx,ry in [("upper",19,22),("wrist",18,21),("eye",27,31),("heel",15,18)]:
            add("pins."+name,"step",circle(anchors[name],rx,ry))
        p=np.array(RAM[f],float)
        axis=p[-1]-p[0]; axis/=np.linalg.norm(axis)
        normal=np.array([-axis[1],axis[0]])
        for n,i,j,wi,wj in [("clevis",0,1,43,40),("gland",1,2,39,36),("chrome",2,3,27,27),("barrel",3,3,43,45)]:
            end=p[j] if n!="barrel" else p[j]+180*axis
            start=p[i]
            add("ram."+n,"silhouette",np.rint([start-normal*wi,end-normal*wj,end+normal*wj,start+normal*wi]).astype(int).tolist(),True)
        for i,p in enumerate(HOSES[f]):
            add("lines."+["feed","pilot","return"][i],"centreline",p)
        # Sleeves start/end on the hose. Gold section on large hose sits close to the heel.
        for name,pair in zip(["feed_cuff","pilot_cuff","return_cuff"],
            [[(927,85),(945,39)],[(974,118),(1009,86)],[(873,414),(930,374)]]):
            offset={"feed_cuff":(0,-(193-ps[0][1])*.83),"pilot_cuff":(0,-(193-ps[0][1])*.80),
                    "return_cuff":(ps[3][0]-793,ps[3][1]-477)}[name]
            add("lines."+name,"step",[[round(x+offset[0]),round(y+offset[1])] for x,y in pair])
        add("socket.body","silhouette",SOCKET,True)
        add("socket.throat","step",[(688,316),(698,318),(699,382),(712,383),(713,346)])
        add("socket.crosspin","step",[(621,338),(654,328),(680,334),(688,349),(680,368),(652,376),(620,376)])
        # The hull collar closes after the arm lands. The bronze journal rides on the jaw.
        end={296:632,305:632,318:648,330:693,340:700}[f]
        add("socket.lock_hood","silhouette",[(619,305),(end-6,294),(end,298),(end+1,379),(end-7,391),(622,395)],True)
        for i,(x,top,bot) in enumerate([(630,289,390),(643,289,392),(655,296,393),(668,302,393),(679,308,392),(690,314,390),(703,330,386)]):
            if f==296 or x>=end-1:
                add("socket.rib"+str(i),"step",[(x-3,top+4),(x,top),(x+4,top+2),(x+5,bot)])
        head_shift=ps[1][1]-340
        add("key.journal","silhouette",[(x+ps[1][0]-740,y+head_shift) for x,y in
              [(653,298),(697,282),(727,277),(738,286),(727,340),(698,351),(658,362),(650,354)]],True)
        frames[str(f)]=dict(anchors=anchors,lines=lines)
        cols=[str(f)]
        for a,b in [("upper","wrist"),("wrist","eye"),("wrist","heel")]:
            dx,dy=np.array(anchors[b])-anchors[a]
            cols.append(f"{math.hypot(dx,dy):.1f} / {math.degrees(math.atan2(dy,dx)):.1f}")
        table.append("| "+" | ".join(cols)+" |")
    (HERE/"LINES.json").write_text(json.dumps(dict(shot="x04_clamp",frames=frames,parts=PARTS),indent=1),encoding="utf8")
    return table

if __name__=="__main__":
    table=generate()
    (HERE/"LINES.md").write_text("""# x04 hydraulic head, frames 296–340

Film coordinates are 1280 × 564, y downward. The receiver stays on the hull. Four visible pin centres and the top receiver ear are independently identified. The pickup at the far end of the heel strap disappears under the eye. Its centre and the depth of the whole assembly are inferred. Covered sections on the overlays continue the visible flanks underneath the foreground pieces.

Front to back, the recessed pin faces cap the raised drawbar cheek, which hides the overlap between the rocker and the heel casting. A return strap sits below the drawbar. The guide, the cylinder clevis and the black lines pass behind. The clevis rim faces catch light from the upper right. The upper yoke and lower casting have broad uninterrupted flanks. Only their edges roll into the darker sidewalls.

| Frame | Upper → wrist, px / ° | Wrist → eye, px / ° | Wrist → heel, px / ° |
|---|---|---|---|
"""+ "\n".join(table)+"\n\n"+"\n".join(f"- **{k}** — {v}" for k,v in PARTS.items())+"""

The outlines delimit separate forged cheek solids. The facing and pad bound shallow extrusions. The strap slot bounds its dark recessed centre. Pin ellipses set the sizes of the stepped caps. Ram outlines define turning stations and sleeve shoulders. The hose traces describe the bent centrelines and cuff intervals. The throat and crosspin set the opening in the fixed receiver. The seated stroke also contains a short horizontal key travel visible between 318 and 340.
""",encoding="utf8")

