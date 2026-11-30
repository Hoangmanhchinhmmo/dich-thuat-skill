"""Narrative music cues on the retimed film, with dialogue protection (stdlib)."""
from array import array
import json
import math
import subprocess
import wave
from film_picture import warp

RATE = 24000
FRAME = 960
BLOCK = 240  # 10 ms envelope grid; interpolate gains at sample rate.


def number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'{name} must be a finite number')
    v = float(value)
    if not math.isfinite(v) or not low <= v <= high:
        raise ValueError(f'{name} must be in {low}..{high}')
    return v


def rms(data):
    return math.sqrt(sum(float(x)*x for x in data)/len(data)) if data else 0.0


def db(value):
    return 20*math.log10(value) if value > 0 else None


def save_wave(path, data):
    with wave.open(str(path), 'wb') as f:
        f.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        f.writeframes(data.tobytes())


def measure_encoded(ff, movie):
    # Analyze input_* only. loudnorm's processed output goes to null, not the movie.
    run = subprocess.run([ff,'-nostdin','-hide_banner','-i',str(movie),'-map','0:a:0',
        '-af','loudnorm=print_format=json','-f','null','-'],capture_output=True,check=True)
    log=run.stderr.decode('utf8',errors='replace')
    start=log.rfind('{');end=log.rfind('}')
    if start<0 or end<start:raise ValueError('Missing encoded loudness analysis')
    values=json.loads(log[start:end+1])
    result={}
    for key,out in [('input_i','integrated_lufs'),('input_tp','true_peak_dbtp'),('input_lra','loudness_range_lu')]:
        v=float(values[key]);result[out]=v if math.isfinite(v) else None
    if result['true_peak_dbtp'] is not None and result['true_peak_dbtp']>0:
        raise ValueError(f'Encoded audio true peak exceeds 0 dBTP: {result}')
    result['warnings']=['Encoded true peak above -1 dBTP; consider more headroom.'] if result['true_peak_dbtp'] is not None and result['true_peak_dbtp']>-1 else []
    result['measurement']='FFmpeg loudnorm input analysis; original channel layout, no dual-mono correction'
    return result


def decode(ff, path, seconds, offset=0):
    raw = subprocess.check_output([ff, '-nostdin', '-v', 'error', '-ss', str(offset),
        '-i', str(path), '-t', str(seconds), '-ar', str(RATE), '-ac', '1',
        '-f', 's16le', 'pipe:1'])
    result = array('h'); result.frombytes(raw)
    if not result or not any(result):
        raise ValueError(f'Empty or silent music: {path}')
    return result


def source_interval(row, project, cues, total):
    end = project.get('source_seconds', cues[-1]['ob']/25 if cues else total/25)
    a = number(row['from'], 'from', 0, end)
    b = number(row['to'], 'to', 0, end)
    lo, hi = (warp(round(v*25), cues)*FRAME for v in (a, b))
    if not 0 <= lo < hi <= total*FRAME:
        raise ValueError(f'Invalid music source interval {a}..{b}')
    return lo, hi


def envelope(n, regions, attack, release):
    """Min of smooth gain dips; overlapping dialogue does not raise the music."""
    result = array('f', [1.0])*(math.ceil(n/BLOCK)+1)
    attack, release = round(attack*RATE), round(release*RATE)
    for lo, hi, gain in regions:
        for k in range(max(0, (lo-attack)//BLOCK), min(len(result), math.ceil((hi+release)/BLOCK)+1)):
            at = k*BLOCK
            if at < lo:
                t = min(1.0, max(0.0, (at-lo+attack)/max(1, attack)))
            elif at <= hi:
                t = 1.0
            else:
                t = min(1.0, max(0.0, (hi+release-at)/max(1, release)))
            t = t*t*(3-2*t)
            result[k] = min(result[k], 1-(1-gain)*t)
    return result


def apply_envelope(data, env):
    for start in range(0, len(data), BLOCK):
        a, b = env[start//BLOCK:start//BLOCK+2]
        for j in range(start, min(start+BLOCK, len(data))):
            data[j] *= a+(b-a)*(j-start)/BLOCK


def extend_loop(data, count, crossfade):
    """Repeat with an equal-power join; never silently time-stretch music."""
    result = array('f', data)
    overlap = min(round(crossfade*RATE), len(data)//4)
    if overlap < 1 or len(data) < RATE//10:
        raise ValueError('Music too short for a crossfaded loop')
    while len(result) < count:
        at = len(result)-overlap
        for k in range(overlap):
            t = k/max(1, overlap-1)*math.pi/2
            result[at+k] = result[at+k]*math.cos(t)+data[k]*math.sin(t)
        result.extend(array('f', data[overlap:]))
    return result[:count]


def mix_music(project, cues, total, voice, assets, work, ff, resolve):
    n = total*FRAME
    bg = array('f', [0])*n
    entries, silences, occupied, ids = [], [], set(), set()
    library = {'piano1': assets/'music/Piano_01.wav', 'piano2': assets/'music/Piano_02.wav'}
    voiced = [c for c in cues if c['samples'] > 0]
    by_id = {c['id']: i for i,c in enumerate(cues)}
    for index, m in enumerate(project.get('music', []), 1):
        ident = m.get('id', f'music-{index:02}')
        if not isinstance(ident, str) or not ident or ident in ids:
            raise ValueError(f'Invalid or duplicate music id: {ident}')
        ids.add(ident)
        legacy = 'after' in m
        if legacy and ('from' in m or 'to' in m):
            raise ValueError('Choose after OR from/to for music timing')
        if ('preset' in m) == ('file' in m):
            raise ValueError('Choose exactly one music file or preset')
        path = library.get(m.get('preset')) if 'preset' in m else resolve(m['file'])
        if path is None: raise ValueError('Unknown music preset')
        if legacy:
            if m['after'] not in by_id: raise ValueError(f"Unknown cue: {m['after']}")
            i = by_id[m['after']]
            if i in occupied: raise ValueError('Overlapping legacy music in one gap')
            occupied.add(i)
            lo = cues[i]['b']*FRAME+3360
            hi = (cues[i+1]['a'] if i+1 < len(cues) else total)*FRAME-3360
            if hi <= lo: raise ValueError(f"No pause after cue {m['after']}")
            seg = decode(ff, path, (hi-lo)/RATE)
            count = min(hi-lo, len(seg)); lo += (hi-lo-count)//2; hi = lo+count
            gain = number(m.get('gain', 1), 'gain', .000001, 1)
            fade_in = fade_out = max(1, min(6000, count//3))
            duck = None
        else:
            if 'from' not in m or 'to' not in m:
                raise ValueError('Music needs from/to source seconds or after cue ID')
            if 'gain' in m: raise ValueError('Scene music uses gain_db, not legacy gain')
            if not isinstance(m.get('purpose'), str) or not m['purpose'].strip():
                raise ValueError('Scene music needs a narrative purpose')
            lo, hi = source_interval(m, project, cues, total); count = hi-lo
            offset = number(m.get('offset', 0), 'offset', 0, 86400)
            seg = decode(ff, path, count/RATE, offset)
            if not isinstance(m.get('loop', False), bool): raise ValueError('loop must be boolean')
            if len(seg) < count:
                if not m.get('loop', False):
                    raise ValueError(f'Music {ident} shorter than retimed scene; supply longer audio or loop:true')
                seg = extend_loop(seg, count, number(m.get('loop_crossfade', .3), 'loop_crossfade', .01, 10))
            else: seg = seg[:count]
            target = number(m.get('target_rms_dbfs', -28), 'target_rms_dbfs', -60, -10)
            gain_db = number(m.get('gain_db', 0), 'gain_db', -36, 12)
            # Cap normalisation boost; don't amplify nearly silent noise without limit.
            gain = min(10**(24/20), 32768*10**(target/20)/rms(seg))*10**(gain_db/20)
            fade_in = round(number(m.get('fade_in', .7), 'fade_in', .01, 30)*RATE)
            fade_out = round(number(m.get('fade_out', 1.2), 'fade_out', .01, 30)*RATE)
            duck_db = number(m.get('duck_db', -12), 'duck_db', -36, 0)
            attack = number(m.get('duck_attack', .12), 'duck_attack', .01, 2)
            release = number(m.get('duck_release', .65), 'duck_release', .01, 5)
            duck = envelope(n, [(c['a']*FRAME, c['a']*FRAME+c['samples'], 10**(duck_db/20)) for c in voiced], attack, release)
        for j in range(count):
            at = lo+j
            if legacy:
                fade = min(1, j/fade_in, (count-1-j)/fade_out)
            else:
                fade = math.sin(min(1, j/max(1, fade_in))*math.pi/2)**2
                fade *= math.sin(min(1, (count-1-j)/max(1, fade_out))*math.pi/2)**2
            dg = 1
            if duck is not None:
                k, part = divmod(at, BLOCK)
                dg = duck[k]+(duck[k+1]-duck[k])*part/BLOCK
            bg[at] += float(seg[j])*gain*fade*dg
        entries.append(dict(id=ident, start=lo/RATE, end=hi/RATE,
            source={k:m[k] for k in ('after','from','to') if k in m},
            file=m.get('file', m.get('preset')), purpose=m.get('purpose', 'Legacy gap cue'),
            mood=m.get('mood'), kind=m.get('kind', 'bed'),
            duck_db=None if legacy else duck_db, **({'after':m['after']} if legacy else {})))

    for s in project.get('music_silence', []):
        if not s.get('purpose'): raise ValueError('Music silence needs a narrative purpose')
        lo,hi = source_interval(s, project, cues, total)
        # Fade OUTSIDE the requested silence. The whole requested interval stays silent.
        env = envelope(n, [(lo,hi,0)], .12, .3)
        apply_envelope(bg, env)
        bg[lo:hi] = array('f', [0])*(hi-lo)
        silences.append(dict(start=lo/RATE,end=hi/RATE,purpose=s['purpose']))

    # A second, measured guard protects quiet voices and crossfades with multiple beds.
    margin = number(project.get('music_dialogue_margin_db', 10), 'music_dialogue_margin_db', 6, 30)
    protection = []
    for c in voiced:
        lo = c['a']*FRAME; hi = lo+c['samples']
        vr, mr = rms(voice[lo:hi]), rms(bg[lo:hi])
        if vr and mr:
            cap = vr/(mr*10**(margin/20))
            if cap < 1: protection.append((lo,hi,cap))
    if protection: apply_envelope(bg, envelope(n, protection, .12, .7))
    # Export a bounded PCM mix without sample clipping; scale all stems together.
    peak = max(max((abs(v+m) for v,m in zip(voice,bg)), default=0),
               max(map(abs,voice),default=0),max(map(abs,bg),default=0))
    ceiling_db = number(project.get('mix_peak_dbfs', -2), 'mix_peak_dbfs', -12, -1)
    headroom = min(1.0, 32767*10**(ceiling_db/20)/peak) if peak else 1.0
    speech_pcm = array('h', (round(v*headroom) for v in voice))
    music_pcm = array('h', (round(v*headroom) for v in bg))
    mix = array('h', (round((v+m)*headroom) for v,m in zip(voice,bg)))
    margins = []
    for c in voiced:
        lo=c['a']*FRAME; hi=lo+c['samples']
        vr,mr = rms(speech_pcm[lo:hi]),rms(music_pcm[lo:hi])
        if vr and mr: margins.append(dict(cue=c['id'],voice_over_music_db=round(20*math.log10(vr/mr),3)))
    report = dict(sample_rate=RATE, channels=1, peak_dbfs=db(max(map(abs,mix), default=0)/32768),
        master_gain_db=db(headroom), clipped_samples=sum(abs(v)>=32767 for v in mix),
        dialogue_margin_target_db=margin, dialogue_margin_min_db=min((m['voice_over_music_db'] for m in margins),default=None),
        per_cue_margin=margins, extra_ducking_cues=len(protection),
        silence=silences, music_cues=len(entries),
        notes=['RMS and sample peak checks do not establish perceptual mix quality or encoded true peak.'])
    save_wave(work/'mix.wav',mix)
    if project.get('audio_stems', False):
        save_wave(work/'Dialogue.wav',speech_pcm); save_wave(work/'Music.wav',music_pcm)
    (work/'audio_mix_qa.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    return mix, entries, report
