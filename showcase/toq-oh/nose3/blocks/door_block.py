"""Block 1 of the foot nose: the door zone, 0-29 % of the nose length, extruded straight from the car body's
cross-section, with the seam to the car cut in. Frame: X forward from the 0 % point, Y across, Z up from the rail;
final millimetres (the master section is in survey units: Y final, Z x 1.16)."""
from build123d import *
K=1.16
H=34*K                      # rail to roof crown
NOSE=1.67*H                 # nose length: 1.67 x car height (n02, n03 side views)
X1=.29*NOSE                 # front jamb of the forward door
X0=-.22*NOSE                # room behind the seam for the lower part
STRIPE_TOP=17.5*K
# seam arc through three places read on n03: it meets the top at about 8 %, passes the 0 % point at window-mid height,
# and reaches the stripe top about 5 % behind 0 %
A=(.08*NOSE,.96*H); B=(0.0,28.8); C=(-.047*NOSE,STRIPE_TOP)
def circle(a,b,c):
    (ax,ay),(bx,by),(cx,cy)=a,b,c
    d=2*(ax*(by-cy)+bx*(cy-ay)+cx*(ay-by))
    ux=((ax*ax+ay*ay)*(by-cy)+(bx*bx+by*by)*(cy-ay)+(cx*cx+cy*cy)*(ay-by))/d
    uy=((ax*ax+ay*ay)*(cx-bx)+(bx*bx+by*by)*(ax-cx)+(cx*cx+cy*cy)*(bx-ax))/d
    return (ux,uy),((ax-ux)**2+(ay-uy)**2)**.5
PIN,R=circle(A,B,C)          # (centre of the seam arc, radius)
# car body cross-section, outer outline (Y, Z): black sill, stripe/grey band, green wall and roof
# the stripe / grey band are filled out flush with the wall (user: no inset on the sides)
half=[(20.5,3.4*K),(20.5,14.8*K),(19.5,14.8*K),(19.5,31.5*K),
      (17.6,32.8*K),(10.0,33.7*K),(0.0,34.0*K)]
outline=half+[(-y,z) for y,z in reversed(half[:-1])]
with BuildPart() as bp:
    with BuildSketch(Plane.YZ.offset(X0)):
        Polygon(*outline,align=None)
    extrude(amount=X1-X0)
body=bp.part
# trim at the seam. Upper part (above the knee): keep what lies inside the seam arc. Lower part (n03, n02): below
# the knee - about half the car height, a little above the stripe top, about 4 % behind 0 % - the body runs on
# rearward; its top edge slopes down rearward (about 16 deg) to the stripe top about 17 % behind 0 %, and from there
# it is cut straight down.
Z_KNEE=STRIPE_TOP+.23*(28.8-STRIPE_TOP)   # about a quarter of the way from the stripe top up to the green/grey line
X_KNEE=PIN[0]-(R*R-(Z_KNEE-PIN[1])**2)**.5      # on the seam arc
X_S=-.169*NOSE
upper=Cylinder(R,60,rotation=(90,0,0)).moved(Location((PIN[0],0,PIN[1])))&      Box(X1-X0+20,60,60,align=(Align.MIN,Align.CENTER,Align.MIN)).moved(Location((X0-10,0,Z_KNEE)))
with BuildPart() as lp:
    with BuildSketch(Plane.XZ):
        Polygon((X_KNEE,Z_KNEE),(X_S,STRIPE_TOP),(X_S,-5),(X1+5,-5),(X1+5,Z_KNEE),align=None)
    extrude(amount=40,both=True)
lower=lp.part
body=body&(upper+lower)
export_stl(body,"D:/Temp/claude/door_block.stl")
print(f"nose length {NOSE:.1f}, block 0..{X1:.1f}, arc centre {PIN[0]:.1f},{PIN[1]:.1f}, seam radius {R:.1f}, solids {len(body.solids())}")
