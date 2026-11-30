"""Render locked wide shots, bilingual ASS and verify the decoded movie."""
from pathlib import Path
from PIL import Image, ImageChops, ImageFont, ImageStat
import json
import shutil
import subprocess


def timestamp(frame, srt=False):
    whole, ms = divmod(frame * 40, 1000)
    h, rest = divmod(whole, 3600)
    m, s = divmod(rest, 60)
    if srt:
        return f'{h:02}:{m:02}:{s:02},{ms:03}'
    return f'{h}:{m:02}:{s:02}.{ms//10:02}'


def warp(frame, cues):
    delta = 0
    for c in cues:
        if frame < c['oa']:
            break
        if frame < c['ob']:
            return c['a'] + round((frame-c['oa'])*(c['b']-c['a'])/(c['ob']-c['oa']))
        delta = c['b'] - c['ob']
    return frame + delta


def plain(value):
    if not isinstance(value,str) or not value.strip() or any(c in value for c in '{}\\\r\n'):
        raise ValueError(f'Expected one plain subtitle line: {value!r}')
    return value.strip()


def write_subs(work, dest, project, cues, total, assets):
    header = (assets/'landscape.ass').read_text(encoding='utf-8-sig')
    font = assets/'fonts/NotoSerifCJKjp-Bold.otf'
    events, blocks = [], []
    def add(a,b,layer,style,text):
        if not 0 <= a < b <= total:
            raise ValueError(f'Caption time {a}..{b} outside film')
        events.append(f'Dialogue: {layer},{timestamp(a)},{timestamp(b)},{style},,0,0,0,,{text}')
    for c in cues:
        a,b = c['a'],c['b']
        blocks.append(f"{c['id']}\n{timestamp(a,True)} --> {timestamp(b,True)}\n{c['ja']}\n{c['vi']}")
        for key,y,size,style in [('ja',876,64,'Current'),('vi',949,46,'Vietnamese')]:
            text = plain(c[key])
            while size > 25 and ImageFont.truetype(str(font),size).getlength(text)>1730:
                size -= 1
            if size <= 25:
                raise ValueError(f"Shorten {key} subtitle {c['id']} for two-line layout")
            add(a,b,1,style,r'{\an5\pos(960,'+str(y)+r')\q2\fs'+str(size)+'}'+text)
    for label in project.get('labels',[]):
        a,b = [warp(round(label[k]*25),cues) for k in ('from','to')]
        add(a,b,2,'Current',r'{\an7\pos(62,52)\fs42\bord3\c&HFFFFFF&}'+plain(label['ja'])+r'\N{\fs32}'+plain(label['vi']))
    if project.get('fiction'):
        add(0,total,2,'Vietnamese',r'{\an2\pos(960,1060)\fs23\c&HFFFFFF&\bord2}本作はフィクションです。\NĐây là câu chuyện hư cấu.')
    (dest/'JA_VI.srt').write_text('\n\n'.join(blocks)+'\n',encoding='utf8')
    (work/'captions.ass').write_text(header.rstrip()+'\n'+'\n'.join(events)+'\n',encoding='utf-8-sig')
    shutil.copyfile(work/'captions.ass',dest/'JA_VI.ass')
    (work/'fonts').mkdir()
    shutil.copyfile(font,work/'fonts/mincho.otf')


def render(ff, probe, work, dest, project, cues, total, assets, credits, resolve):
    shots = project['shots']
    starts = [warp(round(s['at']*25),cues) for s in shots]
    ends = starts[1:]+[total]
    if not starts or starts[0]!=0 or any(a>=b for a,b in zip(starts,ends)):
        raise ValueError('Shots must begin at 0 and increase strictly within the episode')
    concat = ['ffconcat version 1.0']
    reference = []
    for i,(shot,a,b) in enumerate(zip(shots,starts,ends)):
        x,y,z = shot.get('crop',[0,0,1])
        if not (0<z<=1 and 0<=x<=1-z+1e-7 and 0<=y<=1-z+1e-7):
            raise ValueError(f'Invalid 16:9 crop in shot {i+1}')
        with Image.open(resolve(shot['image'])) as im:
            if getattr(im,'n_frames',1)!=1:
                raise ValueError('Shots must use still artwork')
            iw,ih=im.size
            width=min(iw,ih*16/9)
            h=width*9/16
            left=(iw-width)/2+x*width
            top=(ih-h)/2+y*h
            pic=im.convert('RGB').resize((1920,1080),Image.Resampling.LANCZOS,
                    box=(left,top,min(iw,left+z*width),min(ih,top+z*h)))
        filename=f'shot{i:04}.png'
        pic.save(work/filename,compress_level=2)
        reference.append(pic.convert('L').resize((96,54),Image.Resampling.BOX).crop((4,12,92,35)))
        concat.extend([f"file '{filename}'",f'duration {(b-a)/25:.2f}'])
    concat.append(f"file '{filename}'")
    (work/'cuts.txt').write_text('\n'.join(concat)+'\n',encoding='ascii')
    movie=dest/'Phim_JA_VI_1080p.mp4'
    # Trim in the filter so the audio encoder can flush the full final packet.
    vf=f'[0:v]fps=25,trim=end_frame={total},setsar=1,format=yuv420p[v];[v][1:v]overlay,ass=captions.ass:fontsdir=fonts[out]'
    subprocess.run([ff,'-nostdin','-v','error','-f','concat','-safe','1','-i','cuts.txt',
        '-i',str(assets/'scrim.png'),'-i','mix.wav','-filter_complex',vf,'-map','[out]','-map','2:a:0',
        '-metadata:s:a:0','language=jpn','-metadata','comment='+credits,'-c:v','libx264','-threads','8',
        '-preset','veryfast','-tune','stillimage','-crf','17','-pix_fmt','yuv420p','-c:a','aac',
        '-b:a','144k','-movflags','+faststart',str(movie)],cwd=work,check=True)
    meta=json.loads(subprocess.check_output([probe,'-v','error','-show_streams','-show_format','-of','json',str(movie)]))
    v,a=meta['streams']
    if ((v['width'],v['height'],v['r_frame_rate'],int(v['nb_frames']),v['display_aspect_ratio'])!=(1920,1080,'25/1',total,'16:9')
        or a['tags'].get('language')!='jpn' or abs(float(a['duration'])-total/25)>.04
        or (credits and meta['format']['tags'].get('comment')!=credits)):
        raise ValueError('Encoded stream dimensions, timing or credits failed verification')
    drift=0.0
    mismatch=0.0
    with subprocess.Popen([ff,'-v','error','-xerror','-i',str(movie),'-an','-vf','scale=96:54:flags=area,format=gray',
         '-f','rawvideo','pipe:1'],stdout=subprocess.PIPE) as proc:
        for i,(lo,hi) in enumerate(zip(starts,ends)):
            for n in range(lo,hi):
                data=proc.stdout.read(96*54)
                if len(data)!=96*54:raise ValueError(f'Incomplete video at frame {n}')
                region=Image.frombytes('L',(96,54),data).crop((4,12,92,35))
                if n==lo:first=region
                drift=max(drift,ImageStat.Stat(ImageChops.difference(first,region)).mean[0])
                mismatch=max(mismatch,ImageStat.Stat(ImageChops.difference(reference[i],region)).mean[0])
        if proc.stdout.read(1) or proc.wait():raise ValueError('Video decode or frame count failed')
    if drift>2 or mismatch>7:
        raise ValueError(f'Cut or still-frame check failed: drift={drift}, reference={mismatch}')
    return dict(frames=total,seconds=total/25,shots=len(shots),mean_drift_max=drift,mean_reference_error_max=mismatch)
