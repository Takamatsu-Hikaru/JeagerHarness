import math
hfv=2*math.atan(18/32); vfv=2*math.atan((36*564/1280)/2/32)
th=math.tan(hfv/2); tv=math.tan(vfv/2)
def solve(theta_deg, fx, fy):
    t=math.radians(theta_deg)
    xz=(fx-0.5)*2*th
    yz=(0.5-fy)*2*tv
    u=(0,-math.sin(t),math.cos(t)); v=(0,math.cos(t),math.sin(t))
    p=(xz, yz*u[1]+v[1], yz*u[2]+v[2]); n=math.sqrt(sum(c*c for c in p)); p=[c/n for c in p]
    e=math.degrees(math.asin(p[2])); b=math.degrees(math.atan2(p[0],p[1]))
    return e,b
# (theta, fx, fy, frac_width, dist, tex, haze, nsub)
spec=[
 (37.9,0.78,0.62,0.55,2200,0,0.10,2),
 (37.9,0.93,0.82,0.40,2600,1,0.15,2),
 (37.9,0.20,0.14,0.20,2400,2,0.06,1),
 (37.9,0.10,0.88,0.34,2800,3,0.16,1),
 (37.9,0.38,0.78,0.35,3000,1,0.16,2),
 (37.9,0.98,0.10,0.20,3200,0,0.18,1),
 (65.8,0.12,0.45,0.55,2400,2,0.12,2),
 (65.8,0.22,0.08,0.35,2600,0,0.08,2),
 (65.8,0.88,0.80,0.40,2600,3,0.10,2),
 (65.8,0.55,0.96,0.30,2200,1,0.10,1),
 (65.8,0.75,0.03,0.25,2800,2,0.14,1),
 (79.5,0.16,0.28,0.45,2000,0,0.06,2),
 (79.5,0.18,0.74,0.40,2400,2,0.10,2),
 (79.5,0.70,0.10,0.45,2200,3,0.09,2),
 (79.5,0.86,0.52,0.35,2600,1,0.12,1),
 (79.5,0.62,0.90,0.30,2300,0,0.10,1),
]
out=[]
for i,(theta,fx,fy,fw,dist,tex,haze,nsub) in enumerate(spec):
    e,b=solve(theta,fx,fy)
    width=2*dist*fw*th
    out.append((round(b,1),round(e,1),float(dist),round(width),tex,haze,nsub))
    print((round(b,1),round(e,1),float(dist),round(width),tex,haze,nsub), ' # frame-theta',theta,'screen',fx,fy)
