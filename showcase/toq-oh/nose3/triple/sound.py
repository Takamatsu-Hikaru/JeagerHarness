"""Original short score and mechanical accents, synchronised to assembly events."""
from pathlib import Path
import json, sys
import numpy as np
from scipy import signal
from scipy.io.wavfile import write

project=Path(__file__).resolve().parents[2]
five="five" in sys.argv
root=project/("notes/five/media" if five else "notes/triple/media")
rate=44100
duration=(json.loads((project.parent/"toq-oh/export/scene_five_ToQOh/animation.json").read_text(encoding="utf8"))["frame_count"] if five else 464)/24
mix=np.zeros((round(rate*duration),2));rng=np.random.default_rng(3145)
def add(at,wave,gain=.3,pan=0):
    start=int(at*rate)
    wave=np.asarray(wave)[:max(0,len(mix)-start)]
    ang=(pan+1)*np.pi/4
    mix[start:start+len(wave)]+=gain*wave[:,None]*[np.cos(ang),np.sin(ang)]
def times(d):return np.arange(int(d*rate))/rate
def noise(t,lo,hi):
    v=signal.sosfilt(signal.butter(3,[lo,hi],btype="bandpass",fs=rate,output="sos"),rng.normal(size=len(t)))
    return v/max(np.std(v),.00001)
def note(m):return 440*2**((m-69)/12)
def pad(start,duration,notes,volume,pan):
    t=times(duration)
    env=np.minimum(1,t/.47)*np.minimum(1,(duration-t)/.52)
    w=np.zeros(len(t))
    for j,m in enumerate(notes):
        hz=note(m);osc=np.zeros(len(t))
        for h,amp in enumerate((.86,.41,.24,.12,.065,.032),1):
            osc+=amp*np.sin(2*np.pi*hz*h*t+.17*j)
            osc+=.33*amp*np.sin(2*np.pi*(hz+.35)*h*t-.13*j)
        w+=osc
    add(start,w*env/len(notes),volume,pan)
def sweep(start,duration,pan):
    t=times(duration);env=np.sin(np.pi*t/duration)**1.7
    air=noise(t,350,2700)*.37
    phase=2*np.pi*(78*t+32*t*t/duration)
    add(start,env*(air+.34*np.sin(phase)+.15*np.sin(phase*3.03)),.22,pan)
def latch(frame,pan):
    at=frame/24
    for offset,d,f,amp in [(0,.22,175,.53),(.044,.12,920,.26),(.072,.085,2020,.13)]:
        t=times(d)
        w=np.exp(-t/(d/6))*(np.sin(2*np.pi*f*t)+.43*np.sin(2*np.pi*f*2.61*t)+.41*noise(t,700,5500))
        add(at+offset,w,amp,pan)
def beat(at,bass,volume):
    t=times(.44)
    th=2*np.pi*(bass*t+33*.036*(1-np.exp(-t/.036)))
    add(at,np.sin(th)*np.exp(-t/.116),volume)
def phrase(at,notes,step,pan):
    for j,m in enumerate(notes):
        t=times(step*1.7);hz=note(m)
        env=(1-np.exp(-t/.034))*np.exp(-t/(step*.65))
        w=np.sin(2*np.pi*hz*t)+.33*np.sin(4*np.pi*hz*t)+.12*np.sin(6*np.pi*hz*t)
        add(at+j*step,w*env,.16,pan)
if not five:
    for s,d,notes in [(0,4.1,[38,45,53]),(3.55,3.75,[34,41,50]),(6.9,3.45,[36,43,52]),
                      (10.05,3.45,[38,45,53]),(13.1,3.05,[34,41,53]),(15.8,2.0,[36,43,55]),
                      (17.35,1.95,[38,45,54,62])]:
        pad(s,d,notes,.50,-.28);pad(s+.018,d-.028,[n+12 for n in notes],.17,.44)
    for i,at in enumerate(np.arange(.28,16.75,.50)):
        beat(at,48 if i%4 else 36,.25 if i%2 else .42)
        t=times(.105);add(at+.235,noise(t,1800,6100)*np.exp(-t/.026),.035+.035*(i%4==3),(-1)**i*.36)
    for at,ns in [(3.6,[57,60,62,65]),(6.9,[55,60,64,67]),(10.2,[57,62,65,69]),(13.4,[58,62,65,70]),(17.45,[62,69,74])]:
        phrase(at,ns,.36,.17)
    for start,d,p in [(0,1.7,-.22),(2.1,1.8,.1),(5.2,1.6,-.25),(7.2,.7,.25),
                      (8.85,1.22,.55),(11.66,1.18,-.55),(13.5,1.72,0),(16.8,.56,0)]:
        sweep(start,d,p)
    for f,p in ((215,.49),(247,.51),(283,-.50),(315,-.51),(395,.05),(423,0)):latch(f,p)
    beat(423/24,37,.68)
else:
    # One rising phrase per vehicle, with the full chord on the face reveal.
    progression=[(0,[38,45,53]),(3.8,[34,41,50]),(7.5,[36,43,52]),
                 (10.4,[38,45,53]),(13.2,[34,41,53]),(16.48,[36,43,55]),
                 (19.18,[38,45,53]),(21.85,[33,40,52]),(23.62,[38,45,54,62])]
    for j,(at,chord) in enumerate(progression):
        end=progression[j+1][0]+.18 if j+1<len(progression) else duration
        d=end-at
        pad(at,d,chord,.48,-.25)
        pad(at+.026,d-.03,[n+12 for n in chord],.17,.42)
    for j,at in enumerate(np.arange(.25,23.38,.48)):
        beat(at,36 if j%4==0 else 48,.41 if j%2==0 else .25)
        t=times(.10);add(at+.24,noise(t,2200,6800)*np.exp(-t/.022),.057,(-1)**j*.34)
    for at,notes,pan in [(3.65,[57,60,62,65],-.15),(7.33,[55,60,64,67],.24),
                         (10.2,[57,62,65,69],-.26),(13.24,[58,62,65,70],.55),
                         (16.52,[60,64,67,72],-.55),(19.45,[62,65,69,74],0),
                         (23.67,[62,69,74,78],0)]:
        phrase(at,notes,.31,pan)
    for start,length,pan in [(0,1.65,-.2),(2.4,1.4,0),(5.3,1.25,-.23),(8.8,1.18,.52),
                             (11.65,1.14,-.55),(13.45,1.37,.48),(15.5,.89,.58),
                             (17.25,1.15,-.54),(18.53,.6,-.58),(20,1.7,0),(22.73,.65,0)]:
        sweep(start,length,pan)
    for f,pan in [(215,.45),(247,.52),(283,-.43),(315,-.51),(341,.57),(395,.61),
                  (405,-.51),(459,-.6),(541,.06),(567,0)]:
        latch(f,pan)
    beat(567/24,36,.78)
# Short room reflections keep the metallic impacts in the same space as the score.
dry=mix.copy()
for delay,g in ((.043,.08),(.093,.068),(.163,.042),(.246,.031)):
    n=int(delay*rate);mix[n:]+=dry[:-n,::-1]*g
fade=int(.22*rate);mix[-fade:]*=np.linspace(1,0,fade)[:,None]
mix=np.tanh(mix*.94);mix*=.87/np.max(np.abs(mix))
write(root/"assembly-score.wav",rate,(mix*32767).astype(np.int16))
