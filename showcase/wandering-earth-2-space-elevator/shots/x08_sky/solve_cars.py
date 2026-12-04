import math
CAMZ=6.0
# pitch = atan((Zmain-6)/120), Zmain from CAR_DIST
main={1069:152,1080:170,1090:195,1100:235,1110:292,1120:355,1130:440,1140:555,1146:660}
def pitch(f):
    d=main[f]; z=CAMZ+math.sqrt(d*d-120*120)
    return math.degrees(math.atan((z-CAMZ)/120))
hfv=2*math.atan(36/2/32); vfv=2*math.atan((36*564/1280)/2/32)
th=math.tan(hfv/2); tv=math.tan(vfv/2)
print('hfov',math.degrees(hfv),'vfov',math.degrees(vfv))
for f in main: print(f,'pitch %.1f'%pitch(f))
def solve(f, fx, fy, dist):
    """fx,fy = screen fractions from top-left -> world pos."""
    th_=math.radians(pitch(f))
    xz=(fx-0.5)*2*th
    yz=(0.5-fy)*2*tv
    u=(0,-math.sin(th_),math.cos(th_))
    v=(0,math.cos(th_),math.sin(th_))
    p=(xz, yz*u[1]+v[1], yz*u[2]+v[2])
    n=math.sqrt(sum(c*c for c in p))
    p=tuple(c/n for c in p)
    e=math.degrees(math.asin(p[2])); b=math.degrees(math.atan2(p[0],p[1]))
    return (p[0]*dist, p[1]*dist, CAMZ+p[2]*dist, e, b)
B={1110:(0.593,0.230,706),1130:(0.775,0.435,706),1146:(0.832,0.799,534)}
C={1120:(0.647,0.598,589),1130:(0.70,0.86,488),1146:(0.76,0.93,450)}
print('B')
for f,(x,y,d) in B.items():
    print(f, ['%.1f'%v for v in solve(f,x,y,d)])
print('C')
for f,(x,y,d) in C.items():
    print(f, ['%.1f'%v for v in solve(f,x,y,d)])
# main car screen check
for f,d in main.items():
    z=CAMZ+math.sqrt(d*d-120*120)
    # screen y of car: direction (0,120,z-6)
    th_=math.radians(pitch(f)); v=(0,math.cos(th_),math.sin(th_)); u=(0,-math.sin(th_),math.cos(th_))
    p=(0,120,z-CAMZ); n=math.sqrt(p[1]**2+p[2]**2)
    yc=(p[1]*u[1]+p[2]*u[2])/n; zc=(p[1]*v[1]+p[2]*v[2])/n
    fy=0.5-0.5*(yc/zc)/tv
    print('main',f,'screen y %.3f'%fy,'Z %.0f'%z)
