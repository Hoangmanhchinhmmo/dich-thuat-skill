"""Local source-video -> colored stills -> editable CapCut trial. Never renders video.

The 25fps portrait preset is deliberate. Source descriptions are local Qwen3-VL,
not Codex requests. GPU stages run sequentially, with owned child processes only.
"""
from pathlib import Path
import argparse,contextlib,hashlib,json,os,shutil,socket,subprocess,sys,time,urllib.request,urllib.parse
SKILL=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def write(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
    return h.hexdigest()
def endpoint(url):
    u=urllib.parse.urlsplit(url)
    if u.scheme!='http' or u.hostname!='127.0.0.1' or not u.port or u.username:raise ValueError('Use explicit loopback HTTP with a port')
    return u.hostname,u.port
def run(c,*args):subprocess.run([c['python'],'-X','utf8',*map(str,args)],check=True)
@contextlib.contextmanager
def server(c,kind,b):
    host,port=endpoint(c[kind+'_server_url'])
    with socket.socket() as sock:
        if sock.connect_ex((host,port))==0:raise RuntimeError(f'Port {port} is occupied; do not start a duplicate model worker')
    if kind=='vlm':
        cmd=[c['vlm_server'],'-m',c['vlm_model'],'--mmproj',c['vlm_projector'],'--host',host,'--port',str(port),'--ctx-size','4096','--parallel','1','--n-gpu-layers','99','--flash-attn','on','--image-max-tokens','768','--threads','6','--alias','qwen3-vl-local']
        health=c['vlm_server_url']+'/health'
    else:
        cmd=[c['image_server'],'--diffusion-model',c['image_model'],'--llm',c['text_encoder'],'--vae',c['vae'],'--listen-ip',host,'--listen-port',str(port),'--offload-to-cpu','--max-vram','6','--flash-attn','on','--vae-tiling','--threads','8','--cfg-scale','1','--steps',str(c['steps']),'--sampling-method','euler','--conditioning-cache-size','4']
        health=c['image_server_url']+'/sdapi/v1/options'
    env=os.environ.copy();env['PATH']=c.get('vlm_cuda_dir','')+os.pathsep+env.get('PATH','')
    with (b/(kind+'-worker.log')).open('ab') as log:
        proc=subprocess.Popen(cmd,stdout=log,stderr=log,cwd=b,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        write(b/(kind+'-worker.json'),{'pid':proc.pid,'command':cmd,'owned_by':'run_source_img2img'})
        try:
            ready=False
            for attempt in range(180):
                if proc.poll() is not None:raise RuntimeError(f'{kind} worker exited: {proc.returncode}; inspect log')
                try:
                    with urllib.request.urlopen(health,timeout=2) as r:ready=r.status==200
                except Exception:pass
                if ready:break
                if attempt%15==0:print('WAITING_FOR_MODEL',kind,attempt,flush=True)
                time.sleep(1)
            if not ready:raise TimeoutError('Local model did not become ready')
            yield
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=15)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
def make_episode(c,b):
    source=Path(c['source_episode']);e=read(source);m=read(b/'frames-manifest.json')
    folder=b/source.parent.name;folder.mkdir(exist_ok=True)
    e['shots']=[{'at':r['at'],'image':'../canvas/'+r['id']+'.png','crop':[0,0,1],
                 'purpose':f"Source frame {r['id']} at {r['source_time']:.2f}s; {r['boundary']}"} for r in m['shots']]
    write(folder/'episode.json',e)
    if (source.parent/'source.zh.srt').exists():shutil.copy2(source.parent/'source.zh.srt',folder/'source.zh.srt')
    write(folder/'open-review.json',{'visual_mode':c['visual_mode'],'trial':True,'ui_review':'pending','identity_lock':'not guaranteed by img2img','review_file':str(b/'visual-review.json')})
    return folder
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('config',type=Path);p.add_argument('--stage',choices=['preflight','prepare','caption','convert','build','all'],default='preflight')
    p.add_argument('--deploy',action='store_true',help='Deploy a new version to CapCut PC; never export')
    a=p.parse_args();c=read(a.config);b=Path(c['output']).resolve()
    if c.get('mode')!='timeline_only':raise ValueError('Only timeline_only is supported')
    for k in ['source_video','source_episode','audio_package','python','ffmpeg','transnet_model','image_server','image_model','text_encoder','vae','vlm_server','vlm_model','vlm_projector']:
        if not Path(c[k]).is_file():raise FileNotFoundError(k+': '+c[k])
    endpoint(c['vlm_server_url']);endpoint(c['image_server_url'])
    # Keep the tested portrait preset explicit instead of stretching landscape input.
    probe=subprocess.check_output([c['python'],'-c','import cv2,sys,json;v=cv2.VideoCapture(sys.argv[1]);print(json.dumps([v.get(3),v.get(4)]))',c['source_video']],text=True)
    w,h=json.loads(probe)
    if not w or not h or abs(w/h-9/16)>.025:raise ValueError('This preset accepts portrait 9:16 source only')
    if a.stage=='preflight':print(json.dumps({'status':'preflight_passed','output':str(b),'mode':'timeline_only'}));return
    b.mkdir(parents=True,exist_ok=True)
    identity={'source_sha256':sha(c['source_video']),'transnet_sha256':sha(c['transnet_model']),
              'config_sha256':hashlib.sha256(json.dumps(c,sort_keys=True).encode()).hexdigest()}
    lock=b/'pipeline-inputs.json'
    if lock.exists() and read(lock)!=identity:raise ValueError('Inputs/settings changed: use a new version directory')
    if not lock.exists() and (b/'frames-manifest.json').exists():raise ValueError('Existing legacy trial: preserve it; choose a new output directory')
    write(lock,identity);write(b/'pipeline-config.json',c)
    for name in ['prepare_frames.py','caption_frames.py','convert_frames.py']:shutil.copy2(SKILL/'scripts/source_img2img'/name,b/name)
    stages=['prepare','caption','convert','build'] if a.stage=='all' else [a.stage]
    for stage in stages:
        print('STAGE',stage,flush=True)
        if stage=='prepare':
            if not (b/'frames-manifest.json').exists():run(c,b/'prepare_frames.py')
        elif stage in ('caption','convert'):
            with server(c,'vlm' if stage=='caption' else 'image',b):run(c,b/('caption_frames.py' if stage=='caption' else 'convert_frames.py'))
        else:
            folder=make_episode(c,b)
            run(c,SKILL/'scripts/build_pc_timeline.py',folder,c['audio_package'],'--check-only')
            review=b/'visual-review.json'
            if not review.exists() or read(review).get('status')!='reviewed_for_trial':
                print('IMAGES_READY: review contact sheets and record visual-review.json before native build.',flush=True);return
            args=[SKILL/'scripts/build_pc_timeline.py',folder,c['audio_package'],'--project-prefix',c['project_prefix'],'--version',c['version']]
            if a.deploy:args.append('--deploy')
            run(c,*args)
        write(b/'pipeline-status.json',{'last_completed':stage,'mode':'timeline_only','video_rendered':False})
if __name__=='__main__':main()
