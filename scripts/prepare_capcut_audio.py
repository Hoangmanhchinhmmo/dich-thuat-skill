"""Prepare dry VOICEVOX dialogue and subtitle timings; never render video."""
import argparse, json, sys, shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from episode import make_audio, load
from film_voice import engine
from film_picture import write_subs
from validate_srt import parse_srt

def main():
    p=argparse.ArgumentParser()
    p.add_argument('manifest',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--cache',type=Path);p.add_argument('--port',type=int,default=50021)
    a=p.parse_args();base=a.manifest.resolve().parent
    project=load(a.manifest);project['music']=[];project['audio_stems']=True
    skill=Path(__file__).resolve().parents[1];runtime=load(skill/'windows-runtime.json')
    a.output.mkdir(parents=True,exist_ok=False)
    cache=a.cache or base/'.voice-cache';cache.mkdir(parents=True,exist_ok=True)
    source=parse_srt(base/project['source_srt'])
    with engine(runtime,a.port) as port:
        cues,total,mix,music,credits=make_audio(project,source,base,port,cache,a.output,runtime['ffmpeg'])
    # Reuse only the subtitle writer. No call to film_picture.render or episode.produce.
    work=a.output/'subtitle-work';work.mkdir()
    write_subs(work,a.output,project,cues,total,skill/'assets')
    for name,value in [('timeline.json',cues),('audio-preparation.json',{'frames':total,'seconds':total/25,'fps':25,'credits':credits,'voiced':sum(c['samples']>0 for c in cues),'source_manifest':str(a.manifest.resolve()),'mode':'dry audio preparation only; no final video rendered'})]:
        (a.output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({'output':str(a.output),'seconds':total/25,'cues':len(cues)}))
if __name__=='__main__':main()
