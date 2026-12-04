"""Local, measured facial relief in authoring millimetres; no outline edits."""
import math

SECTIONS=[(2.9,4.8,-10.55),(3.9,6.4,-11.40),(5.2,7.3,-12.1),(6.8,8.2,-12.25),
          (8.5,9.0,-12.15),(10.1,9.5,-12.15),(11.8,10.1,-11.20),(13.6,10.7,-10.6),(16.,11.1,-10.35)]

def lerp_profile(z,rows):
    if z<=rows[0][0]:return rows[0][1:]
    for a,b in zip(rows,rows[1:]):
        if a[0]<=z<=b[0]:
            t=(z-a[0])/(b[0]-a[0]);return tuple(x*(1-t)+y*t for x,y in zip(a[1:],b[1:]))
    return rows[-1][1:]

def bevel_profile(distance,flat,edge):
    return max(0.,min(1.,(edge-abs(distance))/(edge-flat)))

def mouth_center(x):
    # Two restrained peaks beside the philtrum; a flatter, wider lower lip.
    t=abs(x)/1.15
    return 7.12+.115*t*t*math.exp(1-t*t)-1.08*(min(abs(x),3.65)/3.65)**4

def mouth_relief(x,z):
    """Signed relief of the complete mouth; positive recess, negative lip."""
    mx=x+.41
    d=z-mouth_center(mx)
    # Frozen photo11 lip outline: restrained upper roll; lower return extends
    # down at the corners, slightly fuller on the photograph's left side.
    if d>.22:d=.22+(d-.22)/.60
    if d<-.22:
        scale=1.+.10*max(0.,min(1.,-mx/3.45))
        d=-.22+(d+.22)/scale
    # The lower lip is a broad plane; the upper lip has a restrained return.
    # Horizontal taper differs above/below the seam, so the edges do not
    # repeat the same parallel arch all the way into each mouth corner.
    spread=max(0.,min(1.,(-d-.35)/.5))
    end=bevel_profile(mx,3.0-.75*spread,3.68-.30*spread)
    nodes=[(-1.70,0),(-1.30,-.045),(-1.00,-.16),(-.72,-.16),
           (-.50,-.09),(-.22,.12),(.22,.12),(.44,-.08),
           (.64,-.12),(.88,-.055),(1.18,0)]
    if d<nodes[0][0] or d>nodes[-1][0]:total=0.
    else:total=lerp_profile(d,nodes)[0]*end
    return total


def lip_planes(x,z):
    return min(0.,mouth_relief(x,z))

def features(x,z,baseline=False):
    """Return positive nose protrusion and signed mouth depth (positive = recess)."""
    width,front=lerp_profile(z,SECTIONS);u=x/width
    if baseline:
        strengths=[0,0,0,0,1.,1.85,1.85,1.3,.8]
        strength=lerp_profile(z,[(a[0],s) for a,s in zip(SECTIONS,strengths)])[0]
        nose=strength*max(0,min(1,(.36-abs(u))/.20))
        d=z-(6.82-.037*x*x);taper=max(0,1-(abs(x)/4.65)**8)
        mouth=(.25*math.exp(-(d/.24)**2)-.20*math.exp(-((d+.47)/.28)**2))*taper
        return nose,mouth
    # One nasal slope: wider at the bridge, narrowing to a compact tip.
    # The only lower return is the bevel into the philtrum, with no ladder steps.
    half,depth=lerp_profile(z,[(8.45,.90,0),(8.72,.94,1.12),
        (9.0,.96,1.30),(13.8,1.62,.55),(15.,1.65,0)])
    if z<8.45 or z>15.0:depth=0.
    nose=depth*bevel_profile(x+.12,half*.70,half+.10)
    # Preserve the original hidden top attachment row beneath the eyebrow.
    if z>14.5:
        t=min(1.,(z-14.5)/1.5)
        nose=nose*(1-t)+features(x,z,True)[0]*t
    # Short shallow philtrum; bind it to the upper lip rather than attaching
    # another primitive. At z >= 8.45 the nose has its own lower bevel.
    t=(z-7.75)/.85
    philtrum=.075*math.sin(math.pi*t)**2*bevel_profile(x+.25,.24,.65) if 0<t<1 else 0.
    mouth=max(0.,mouth_relief(x,z))+philtrum
    return nose,mouth
