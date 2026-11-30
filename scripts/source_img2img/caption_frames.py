"""Describe source frames locally; never call a cloud LLM."""
from pathlib import Path
import base64,hashlib,json,time,urllib.request
B=Path(__file__).resolve().parent
C=json.loads((B/'pipeline-config.json').read_text('utf8'))
rows=json.loads((B/'frames-manifest.json').read_text('utf8'))['shots'];out=B/'captions';out.mkdir(exist_ok=True)
instruction='Describe only what is visibly present in this image for an illustrator. State the number of visible people, their apparent adult/child age, clothing colors and materials, pose, objects, location, framing and lighting. If no people are visible, explicitly say no people. Distinguish a person inside a car from a person outside it. Mention split-screen layout if present. Ignore all text, subtitles and logos. Do not invent unseen objects or infer a story. Use one concise English paragraph, at most 85 words.'
reports=[]
for i,row in enumerate(rows):
    target=out/(row['id']+'.json');source=B/row['init_file'];digest=hashlib.sha256(source.read_bytes()).hexdigest()
    if target.exists():
        old=json.loads(target.read_text('utf8'))
        if old['input_sha256']!=digest:raise RuntimeError('Caption cache is stale')
        reports.append(old);continue
    payload={'model':'qwen3-vl-local','messages':[{'role':'user','content':[{'type':'text','text':instruction},{'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(source.read_bytes()).decode()}}]}],'temperature':0,'max_tokens':180,'stream':False}
    started=time.monotonic();req=urllib.request.Request(C['vlm_server_url'].rstrip('/')+'/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=180) as f:result=json.load(f)
    caption=result['choices'][0]['message']['content'].strip()
    if not caption:raise RuntimeError('Empty local caption')
    report={'id':row['id'],'caption':caption,'input_sha256':digest,'seconds':round(time.monotonic()-started,3),'model':'Qwen3-VL-2B-Instruct-Q4_K_M + Q8 projector local','usage':result.get('usage'),'finish_reason':result['choices'][0].get('finish_reason'),'review':'automatic description, not semantic ground truth'}
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');reports.append(report)
    if i<3:print(row['id'],caption,flush=True)
    elif (i+1)%10==0:print('CAPTIONED',i+1,'/',len(rows),flush=True)
    (B/'caption-progress.json').write_text(json.dumps({'completed':len(reports),'total':len(rows)},indent=2),'utf8')
(B/'captions.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2),'utf8')
print('CAPTION_BATCH_COMPLETE',len(reports),flush=True)
