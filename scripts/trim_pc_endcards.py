"""Remove terminal standalone continuation cards with ripple across all native tracks.
Preserves the input draft; writes a new version. Does not render or export video.
"""
from pathlib import Path
import argparse,copy,json,hashlib,math,re,shutil,subprocess,uuid
SK=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def put(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def is_card(text):
 return re.sub(r'[\s.!…。！]+','',text).casefold() in {'còntiếp','つづく','続く','未完待续','未完待續','tobecontinued'}
def trim(d,chapters):
 original=copy.deepcopy(d);texts={m['id']:json.loads(m['content']).get('text','') for m in d['materials']['texts']};cuts=[];card_ids=set();events=[]
 for chapter in chapters:
  lo=chapter['start_us'];hi=lo+chapter['duration_us'];cards=[]
  for track in d['tracks']:
   if track['type']!='text':continue
   for s in track['segments']:
    t=s['target_timerange']
    if lo<=t['start']<hi and is_card(texts.get(s['material_id'],'')):
     # Do not remove a standalone phrase in the middle of an episode.
     if t['start']>=hi-10000000:cards.append(s);card_ids.add(s['id'])
  explicit=chapter.get('endcard_start_us')
  if not cards and explicit is None:continue
  candidates=[s['target_timerange']['start'] for s in cards]
  if explicit is not None:
   if not max(lo,hi-10000000)<=explicit<hi:raise ValueError('Detected endcard outside terminal window')
   candidates.append(explicit)
  begin=min(candidates)
  voiced=[s['target_timerange'] for t in d['tracks'] if t['name'].startswith('VOICE') for s in t['segments'] if lo<=s['target_timerange']['start']<hi]
  last_voice=max([t['start']+t['duration'] for t in voiced],default=lo)
  begin=max(begin,math.ceil(last_voice/40000)*40000)
  if begin<hi:cuts.append((begin,hi))
  events.append({'episode':chapter['episode'],'removed_card_clips':len(cards),'from_us':begin,'to_us':hi,'last_voice_end_us':last_voice})
 def mapped(t):return t-sum(max(0,min(t,b)-a) for a,b in cuts if t>a)
 for track in d['tracks']:
  kept=[]
  for s in track['segments']:
   if s['id'] in card_ids:continue
   t=s['target_timerange'];a=t['start'];b=a+t['duration'];parts=[(a,b)]
   for ca,cb in cuts:
    parts=[v for x,y in parts for v in [(x,min(y,ca)),(max(x,cb),y)] if v[1]>v[0]]
   for j,(x,y) in enumerate(parts):
    segment=copy.deepcopy(s)
    if (x,y)!=(a,b):
     if s.get('common_keyframes') or s.get('keyframe_refs'):raise ValueError('Cut crosses animation; preserve it explicitly before trimming')
     source=segment.get('source_timerange')
     if source:
      ratio=source['duration']/(b-a);segment['source_timerange']={'start':source['start']+round((x-a)*ratio),'duration':round((y-x)*ratio)}
     if j:segment['id']=uuid.uuid4().hex
    segment['target_timerange']={'start':mapped(x),'duration':y-x};kept.append(segment)
  track['segments']=kept
 d['duration']=mapped(d['duration']);d['config']['export_range']=None
 used={s['material_id'] for t in d['tracks'] for s in t['segments']}
 d['materials']['texts']=[m for m in d['materials']['texts'] if m['id'] in used]
 newchapters=copy.deepcopy(chapters)
 for c in newchapters:
  start=c['start_us'];end=start+c['duration_us'];c['start_us']=mapped(start);c['end_us']=mapped(end);c['duration_us']=c['end_us']-c['start_us']
 # All spoken clips survive with byte-identical sources, volume and speed.
 oldvoice={s['id']:s for t in original['tracks'] if t['name'].startswith('VOICE') for s in t['segments']}
 newvoice={s['id']:s for t in d['tracks'] if t['name'].startswith('VOICE') for s in t['segments']};assert oldvoice.keys()==newvoice.keys()
 for sid,s in oldvoice.items():
  expected=copy.deepcopy(s);expected['target_timerange']['start']=mapped(s['target_timerange']['start']);assert expected==newvoice[sid]
 cursor=0
 for s in sorted([s for t in d['tracks'] if t['name'].startswith('01 ·') for s in t['segments']],key=lambda s:s['target_timerange']['start']):
  assert s['target_timerange']['start']==cursor;cursor+=s['target_timerange']['duration']
 assert cursor==d['duration']
 for t in d['tracks']:
  for s in t['segments']:assert 0<=s['target_timerange']['start']<s['target_timerange']['start']+s['target_timerange']['duration']<=d['duration']
 return d,newchapters,{'removed_us':original['duration']-d['duration'],'cuts':events,'spoken_clips_preserved':len(oldvoice),'no_render':True}
def main():
 p=argparse.ArgumentParser();p.add_argument('ledger',type=Path);p.add_argument('output',type=Path);p.add_argument('--name',required=True);p.add_argument('--deploy',action='store_true');a=p.parse_args();cfg=read(SK/'windows-runtime.json')['capcut_pc']
 ledger=read(a.ledger);source=Path(ledger['native_project']);before=sha(source/'draft_content.json');d=read(source/'draft_content.json');mirrors=list((source/'Timelines').glob('*/draft_content.json'))
 if before!=ledger['native_content_sha256']:raise ValueError('Master edited: reconcile ledger first')
 if len(mirrors)!=1 or read(mirrors[0])!=d:raise ValueError('Native mirror differs')
 if any(d.get(k) for k in ['group_container','relationships','time_marks','lyrics_effects']):raise ValueError('Advanced linked layout requires explicit preservation')
 out=a.output.resolve();native=Path(cfg['draft_root'])/a.name
 if out.exists() or native.exists():raise FileExistsError('Choose a new version')
 out.mkdir(parents=True);snap=out/'source-snapshot';snap.mkdir();shutil.copy2(source/'draft_content.json',snap/'draft_content.json');shutil.copy2(source/'draft_meta_info.json',snap/'draft_meta_info.json');shutil.copy2(a.ledger,snap/'master-ledger.json')
 d,chapters,report=trim(d,ledger['chapters']);d.update(id=str(uuid.uuid4()),name=a.name);meta=read(source/'draft_meta_info.json');meta['draft_id']=str(uuid.uuid4()).upper()
 put(out/'draft_content.json',d);put(out/'draft_meta_info.json',meta)
 if sha(source/'draft_content.json')!=before:raise ValueError('Source master changed during preparation')
 if a.deploy:
  subprocess.run([cfg['deployer'],'--root',cfg['draft_root'],'--name',a.name,'--input',str(out)],check=True)
  actual=read(native/'draft_content.json');assert actual['tracks']==d['tracks'] and actual['duration']==d['duration']
  entry=next(x for x in read(native.parent/'root_meta_info.json')['all_draft_store'] if x['draft_name']==a.name)
  actualmeta=read(native/'draft_meta_info.json');actualmeta['draft_id']=entry['draft_id'];put(native/'draft_meta_info.json',actualmeta)
 put(out/'master-ledger.json',{'name':a.name,'native_project':str(native) if a.deploy else str(out),'native_content_sha256':sha((native if a.deploy else out)/'draft_content.json'),'chapters':chapters,'duration_us':d['duration'],'continuation_cards_removed':True})
 report.update(project=a.name,duration_seconds=d['duration']/1e6,source_project=str(source),source_hash=before,ui_review='pending');put(out/'endcard-qa.json',report);print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
