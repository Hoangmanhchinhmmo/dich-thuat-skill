"""Build a Japanese-voiced, bilingual, locked-shot episode on Windows."""
import argparse
from array import array
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import wave
from PIL import Image, ImageDraw

SKILL=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(SKILL/'scripts'))
from build_locked_srt import build
from validate_srt import parse_srt, validate
from film_voice import engine, fetch, speech
from film_picture import render, write_subs, plain
from film_music import mix_music, measure_encoded
from film_pacing import GapPacing

ASSETS=SKILL/'assets'
RATE=24000
FRAME=960


def load(path):
    return json.loads(Path(path).read_text('utf-8-sig'))


def dump(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')


def asset(base,name):
    p=Path(name)
    if p.is_absolute() or p.drive:
        raise ValueError(f'Project assets need portable relative paths: {name}')
    target=(base/p).resolve()
    if not target.is_relative_to(base) or not target.is_file():
        raise ValueError(f'Missing in project: {name}')
    return target


def inspect_source(args, ff, probe):
    source=args.video.resolve()
    meta=json.loads(subprocess.check_output([probe,'-v','error','-show_format','-show_streams','-of','json',str(source)]))
    x,y,w,h=args.roi
    if not (args.step>0 and min(x,y)>=0 and min(w,h)>0 and x+w<=1.000001 and y+h<=1.000001):
        raise ValueError('Expected positive sampling step and normalized ROI x y width height')
    args.out.mkdir(parents=True,exist_ok=False)
    dump(args.out/'streams.json',meta)
    args_ff=[ff,'-v','error','-nostdin','-i',str(source)]
    if args.stream is not None:
        subprocess.run(args_ff+['-map',f'0:{args.stream}','-c:s','srt',str(args.out/'source.srt')],check=True)
    overview=(x,y,w,h)==(0,0,1,1)
    width,height,rows=(360,320,4) if overview else (450,120,6)
    page=3*rows
    vf=(f'fps=1/{args.step}:start_time=0,crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},'
        f'scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2')
    with subprocess.Popen(args_ff+['-vf',vf,'-an','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE) as proc:
        index=0
        while True:
            raw=proc.stdout.read(width*height*3)
            if not raw:break
            if index%page==0:
                sheet=Image.new('RGB',(width*3,(height+22)*rows))
                draw=ImageDraw.Draw(sheet)
            pos=index%page
            px=pos%3*width
            py=pos//3*(height+22)
            sheet.paste(Image.frombytes('RGB',(width,height),raw),(px,py))
            draw.text((px+4,py+height+1),f'{index*args.step:.2f} s',fill='white')
            index+=1
            if index%page==0:
                sheet.save(args.out/f'page_{(index-1)//page+1:03}.jpg',quality=94)
        if proc.wait():raise ValueError('Source inspection failed')
        if index%page:sheet.save(args.out/f'page_{(index-1)//page+1:03}.jpg',quality=94)
        if not index:raise ValueError('No source frames')


def make_audio(project,source,base,port,cache,work,ff):
    rows=project['lines']
    speakers=project['voices']
    available={s['id']:p['name'] for p in json.loads(fetch(port,'speakers')) for s in p['styles']}
    version=json.loads(fetch(port,'version'))
    names=[]
    cues=[]
    last=current=0
    voice=array('h')
    pacing=GapPacing(project,source)
    for row,c in zip(rows,source):
        oa,ob=round(c.start/40),round(c.end/40)
        if oa<last or ob<=oa:
            raise ValueError(f'Fix overlapping or sub-frame source cue {c.ident} before dubbing')
        role=row['role']
        data=array('h')
        if role is not None:
            person=speakers[role]
            name=available.get(person['style'])
            if name!=person['name']:
                raise ValueError(f'Unknown VOICEVOX name/style: {role}, {person}')
            if name not in names:names.append(name)
            data=speech(port,version,person,row.get('reading') or row['ja'],cache)
        start=current+pacing.keep(oa-last,before=c.ident,opening=not cues)
        hold=float(row.get('min_seconds',0))
        if hold<0 or not math.isfinite(hold):raise ValueError(f'Invalid min_seconds in cue {c.ident}')
        end=start+max(ob-oa,math.ceil((len(data)+FRAME)/FRAME),math.ceil(hold*25))
        cues.append(dict(id=c.ident,ja=plain(row['ja']),vi=plain(row['vi']),role=role,
                         a=start,b=end,oa=oa,ob=ob,samples=len(data)))
        voice.extend(array('h',[0])*(start*FRAME-len(voice)))
        voice.extend(data)
        last,current=ob,end
    source_end=round(project.get('source_seconds',source[-1].end/1000)*25)
    if source_end<last:raise ValueError('source_seconds falls before the final cue')
    total=current+pacing.keep(source_end-last)
    if project.get('pacing') is not None:
        cues[-1].update(source_end=source_end,timeline_end=total)
        dump(work/'pacing-QA.json',dict(gaps=pacing.ledger,
             removed_seconds=sum(g['source_frames']-g['kept_frames'] for g in pacing.ledger)/25,
             source_frames=source_end,timeline_frames=total))
    voice.extend(array('h',[0])*(total*FRAME-len(voice)))
    peak=max(map(abs,voice),default=0)
    if peak:
        gain=min(1.45,28507/peak)
        voice=array('h',(round(v*gain) for v in voice))
    mix,music,_=mix_music(project,cues,total,voice,ASSETS,work,ff,lambda name:asset(base,name))
    return cues,total,mix,music,' / '.join('VOICEVOX:'+n for n in names)


def verify_sound(ff, movie, mix, cues, music):
    decoded=array('h')
    decoded.frombytes(subprocess.check_output([ff,'-v','error','-xerror','-i',str(movie),'-map','0:a:0','-f','s16le','-ar','24000','-ac','1','pipe:1']))
    if len(decoded)<len(mix):raise ValueError('Encoded audio is truncated')
    sections=[(c['a']*FRAME,c['a']*FRAME+c['samples']) for c in cues if c['samples']]
    sections += [(round(m['start']*RATE),round(m['end']*RATE)) for m in music]
    correlations=[]
    for lo,hi in sections:
        x=mix[lo:hi:8];y=decoded[lo:hi:8]
        x_energy=sum(v*v for v in x)
        if not x_energy:
            if y and math.sqrt(sum(v*v for v in y)/len(y))>8:
                raise ValueError(f'Unexpected sound in silent section at {lo/RATE:.2f}s')
            continue
        energy=math.sqrt(x_energy*sum(v*v for v in y))
        similarity=sum(i*j for i,j in zip(x,y))/energy if energy else 0
        if similarity<.95:
            raise ValueError(f'Audio check failed at {lo/RATE:.2f}s: {similarity:.3f}')
        correlations.append(similarity)
    return min(correlations,default=None)


def produce(args,runtime):
    manifest=args.manifest.resolve()
    base=manifest.parent
    p=load(manifest)
    if p.get('version')!=1:raise ValueError('Expected project version 1')
    source=parse_srt(asset(base,p['source_srt']))
    rows=p['lines']
    locked=build(source,rows)
    if not p.get('shots'):raise ValueError('Prepare a locked-shot edit before rendering')
    for shot in p['shots']:asset(base,shot['image'])
    for row in rows:
        plain(row['ja']);plain(row['vi'])
        if row['role'] is not None and row['role'] not in p['voices']:raise ValueError(f"Unknown role in cue {row['id']}")
    out=args.out.resolve()
    if out.exists():raise FileExistsError(f'Choose a new output directory: {out}')
    out.parent.mkdir(parents=True,exist_ok=True)
    cache=base/'.voice-cache';cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.episode-',dir=out.parent) as tmp:
        work=Path(tmp);dest=work/'deliver';dest.mkdir()
        with engine(runtime,args.port) as port:
            cues,total,mix,music,credits=make_audio(p,source,base,port,cache,work,runtime['ffmpeg'])
        (dest/'JA_source_time.srt').write_text(locked,encoding='utf8')
        write_subs(work,dest,p,cues,total,ASSETS)
        check=validate(parse_srt(dest/'JA_VI.srt'),source,allow_retime=True,max_lines=2)
        structural=[e for e in check['errors'] if e['code'] not in ('placeholder_changed','markup_changed','printf_order')]
        if structural or check['warnings']:raise ValueError(f'Bilingual SRT: {structural}, {check["warnings"]}')
        report=render(runtime['ffmpeg'],runtime['ffprobe'],work,dest,p,cues,total,ASSETS,credits,lambda n:asset(base,n))
        report.update(cues=len(cues),voiced=sum(c['samples']>0 for c in cues),music=music,credits=credits,
                      audio_similarity_min=verify_sound(runtime['ffmpeg'],dest/'Phim_JA_VI_1080p.mp4',mix,cues,music))
        report['audio_mix']=load(work/'audio_mix_qa.json')
        report['encoded_loudness']=measure_encoded(runtime['ffmpeg'],dest/'Phim_JA_VI_1080p.mp4')
        dump(dest/'music-cues.json',dict(music=music,silence=report['audio_mix']['silence']))
        if p.get('audio_stems',False):
            for name in ('Dialogue.wav','Music.wav'):
                shutil.copyfile(work/name,dest/name)
        dump(dest/'timeline.json',cues);dump(dest/'QA.json',report)
        if (work/'pacing-QA.json').exists():shutil.copyfile(work/'pacing-QA.json',dest/'pacing-QA.json')
        dest.rename(out)
        print(json.dumps(report,ensure_ascii=False,indent=2))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--port',type=int,default=50021,help='Existing local VOICEVOX port')
    sub=ap.add_subparsers(dest='action',required=True)
    sub.add_parser('doctor')
    ins=sub.add_parser('inspect')
    ins.add_argument('video',type=Path);ins.add_argument('out',type=Path)
    ins.add_argument('--roi',type=float,nargs=4,default=[0,0,1,1],metavar=('X','Y','WIDTH','HEIGHT'))
    ins.add_argument('--step',type=float,default=.4);ins.add_argument('--stream',type=int)
    pre=sub.add_parser('prepare')
    pre.add_argument('srt',type=Path);pre.add_argument('manifest',type=Path)
    prod=sub.add_parser('render')
    prod.add_argument('manifest',type=Path);prod.add_argument('out',type=Path)
    args=ap.parse_args()
    if args.action=='prepare':
        base=args.manifest.resolve().parent
        src=args.srt.resolve()
        if not src.is_relative_to(base):raise ValueError('Keep source SRT inside the project')
        cues=parse_srt(src)
        check=validate(cues)
        if check['errors']:raise ValueError(check['errors'])
        draft=dict(version=1,source_srt=src.relative_to(base).as_posix(),
                   source_seconds=cues[-1].end/1000,fiction=True,
                   voices={'Y':dict(name='四国めたん',style=2,speed=1.13,pitch=0)},
                   lines=[dict(id=c.ident,zh=' '.join(c.lines),role='Y',ja='',vi='') for c in cues],
                   shots=[],labels=[],music=[])
        with args.manifest.open('x',encoding='utf8') as f:json.dump(draft,f,ensure_ascii=False,indent=2)
        return
    config=SKILL/'windows-runtime.json' 
    runtime=load(config) if config.is_file() else {}
    for tool in ('ffmpeg','ffprobe'):
        runtime[tool]=runtime.get(tool) or shutil.which(tool)
        if not runtime[tool]:raise ValueError(f'{tool} required')
    if args.action=='inspect':
        inspect_source(args,runtime['ffmpeg'],runtime['ffprobe'])
    elif args.action=='render':
        produce(args,runtime)
    else:
        with engine(runtime,args.port) as port, tempfile.TemporaryDirectory() as tmp:
            people=json.loads(fetch(port,'speakers'))
            person=next((p for p in people if p['name']=='四国めたん'),people[0])
            samples=speech(port,json.loads(fetch(port,'version')),{'style':person['styles'][0]['id']},'こんにちは',Path(tmp))
            print(f'VOICEVOX OK: {len(people)} voices, {len(samples)} test samples')

if __name__=='__main__':
    main()
