"""Generate original procedural temp-score motifs locally, not a music AI model.

Use to audition cue placement when a licensed/approved score is unavailable.
Replace the WAV with a finished score for production without changing the mixer.
"""
import argparse
from array import array
import json
import math
from pathlib import Path
import random
import wave

RATE=24000
MOODS=('comedy','magic','mystery','discovery','threat','plan','suspicion','fragile','sting','outro')


def compose(mood, seconds, seed=102):
    audio=array('f',[0])*(round(seconds*RATE));rng=random.Random(seed)
    def note(at,midi,duration,amp=.12,timbre='pluck'):
        start=round(at*RATE);count=min(round(duration*RATE),len(audio)-start)
        f=440*2**((midi-69)/12);w=2*math.pi*f
        if start<0 or count<1:return
        for i in range(count):
            t=i/RATE;remaining=(count-1-i)/RATE
            if timbre=='pad':
                env=min(1,t/.85,remaining/.8)*(.93+.07*math.sin(2*math.pi*.17*t))
                value=.65*math.sin(w*t)+.2*math.sin(w*1.003*t)+.1*math.sin(2*w*t)
            elif timbre=='bell':
                env=min(1,t/.007,remaining/.07)
                value=math.exp(-1.9*t)*math.sin(w*t)+.24*math.exp(-3.6*t)*math.sin(w*2.01*t)+.08*math.exp(-5*t)*math.sin(w*3.98*t)
            elif timbre=='pulse':
                env=min(1,t/.006,remaining/.04)*math.exp(-9*t)
                value=.9*math.sin(w*t)+.1*rng.uniform(-1,1)*math.exp(-60*t)
            else:
                env=min(1,t/.004,remaining/.05)*math.exp(-4.5*t)
                value=math.sin(w*t)+.28*math.sin(2*w*t)+.1*math.sin(3*w*t)
            audio[start+i]+=amp*max(0,env)*value
    if mood in ('comedy','suspicion','outro'):
        beat=60/({'comedy':88,'suspicion':72,'outro':80}[mood])
        phrase=[(0,62),(1.5,65),(2.5,69),(4,64),(5,65),(6.5,62)]
        for bar in range(math.ceil(seconds/(beat*8))):
            start=bar*beat*8
            for pos,pitch in phrase:
                if mood=='suspicion' and pos in (1.5,5):continue
                note(start+pos*beat,pitch,.9,.11,'pluck')
            note(start,38,1.2,.09);note(start+4*beat,45,.9,.065)
    elif mood in ('magic','discovery'):
        beat=60/64
        notes=[62,69,76,77,81,76,69,65] if mood=='magic' else [65,69,72,79,77,72,69,67]
        for i in range(math.ceil(seconds/beat)):
            note(i*beat,notes[i%len(notes)],2.5,.085 if i%2 else .11,'bell')
        for at in range(0,math.ceil(seconds),8):
            for midi in ([50,57,64] if mood=='magic' else [53,60,69]):note(at,midi,9,.035,'pad')
    elif mood in ('mystery','threat','fragile'):
        for at in range(0,math.ceil(seconds),7):
            for midi in ([38,45,51] if mood=='threat' else [50,57,64]):
                note(at,midi,8,.055 if mood=='threat' else .035,'pad')
        if mood=='threat':
            beat=60/62
            for i in range(math.ceil(seconds/beat)):
                note(i*beat,38,.65,.17 if i%2==0 else .07,'pulse')
        else:
            for i,at in enumerate(range(1,math.ceil(seconds),4)):
                note(at,[74,69,76,65][i%4],3,.045,'bell')
    elif mood=='plan':
        beat=60/82
        for i in range(math.ceil(seconds/beat)):
            note(i*beat,[50,57,60,57,62,57,65,64][i%8],.8,.105,'pluck')
            if i%4==0:note(i*beat,38,.5,.055,'pulse')
    elif mood=='sting':
        for at,midi,amp in [(0,50,.16),(.08,57,.13),(.16,62,.12),(.42,38,.12)]:note(at,midi,1.3,amp)
    # A short diffuse tail. Read from dry audio so the echo does not feed back.
    dry=audio[:]
    for delay,gain in ((.073,.10),(.113,.09),(.181,.07),(.277,.05)):
        off=round(delay*RATE)
        for i in range(off,len(audio)):audio[i]+=dry[i-off]*gain
    peak=max(map(abs,audio),default=1);scale=.65/max(peak,1e-9)
    fade=min(round(.15*RATE),len(audio)//4)
    return array('h',(round(x*scale*32767*min(1,i/max(1,fade),(len(audio)-1-i)/max(1,fade))) for i,x in enumerate(audio)))


def generate(path,mood,seconds,seed=102):
    if mood not in MOODS:raise ValueError(f'Unknown mood: {mood}')
    if not math.isfinite(seconds) or not .5<=seconds<=600:raise ValueError('Expected 0.5..600 seconds')
    if path.exists():raise FileExistsError(f'Choose a new score path: {path}')
    path.parent.mkdir(parents=True,exist_ok=True)
    pcm=compose(mood,seconds,seed)
    with wave.open(str(path),'wb') as f:
        f.setparams((1,2,RATE,0,'NONE','not compressed'));f.writeframes(pcm.tobytes())
    path.with_suffix('.json').write_text(json.dumps(dict(generator='dich-thuat/score_sketch.py',
        type='original procedural temp score; no pretrained music model',mood=mood,seconds=seconds,seed=seed,
        sample_rate=RATE,channels=1,license_note='Synthesized oscillators and authored motifs; no external recordings or quoted songs.'),indent=2),encoding='utf8')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mood',choices=MOODS);ap.add_argument('output',type=Path)
    ap.add_argument('--seconds',type=float,required=True);ap.add_argument('--seed',type=int,default=102)
    args=ap.parse_args();generate(args.output,args.mood,args.seconds,args.seed)
