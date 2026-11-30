"""Resumable local img2img queue. No LLM requests and no video rendering."""
from pathlib import Path
import argparse,base64,hashlib,json,math,time,urllib.request,re
import cv2
import numpy as np
from PIL import Image,ImageDraw,ImageFilter,ImageEnhance
from rapidocr import RapidOCR

B=Path(__file__).resolve().parent
C=json.loads((B/'pipeline-config.json').read_text('utf8'))
def read(p):return json.loads(Path(p).read_text('utf8'))
def write(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
parser=argparse.ArgumentParser();parser.add_argument('--limit',type=int,default=0);parser.add_argument('--ids',default='');a=parser.parse_args()
m=read(B/'frames-manifest.json')
style='一幅完整的彩色手绘插画。清晰自然的墨线轮廓，平涂色块，赛璐璐阴影，细腻水粉画笔触，轻微纸张纹理，写实的比例和自然的形状。忠实表现参考图的可见内容、颜色、材质、光照和取景。画面没有字幕或水印。'
for folder in ['prepared','art-raw','art','canvas','reports']:(B/folder).mkdir(exist_ok=True)
ocr=RapidOCR(params={'EngineConfig.onnxruntime.intra_op_num_threads':2,'EngineConfig.onnxruntime.inter_op_num_threads':1,'Global.use_cls':False,'Det.limit_type':'max','Det.limit_side_len':736,'Global.log_level':'error'})
all_reports=[]
for ix,row in enumerate(m['shots']):
    if a.limit and ix>=a.limit:break
    sid=row['id'];target=B/'art'/f'{sid}.png';reportfile=B/'reports'/f'{sid}.json'
    if a.ids and sid not in a.ids.split(','):continue
    cap=read(B/'captions'/f'{sid}.json')
    sentences=re.split(r'(?<=[.!?])\s+',cap['caption'])
    caption=' '.join(s for s in sentences if not re.search(r'Chinese characters|calligraph|overlaid|meaning |subtitles|logos|no objects|not split-screen|not a split-screen|no split-screen|dark border|black bars|no people.*(?:car|outside)',s,re.I))
    caption=re.sub(r'\bthe same (woman|man|person)\b',r'a \1',caption,flags=re.I)
    caption=re.sub(r'^No people are visible[^.]*\.\s*','',caption,flags=re.I)
    prompt=style+'\nVisible scene: '+caption
    override=C.get('frame_overrides',{}).get(sid,{})
    prompt=override.get('prompt',prompt);seed=override.get('seed',C['seed'])
    fingerprint=hashlib.sha256((digest(B/row['init_file'])+prompt+json.dumps([C['strength'],C['steps'],seed,C['image_model'],C.get('title_masks',{}).get(sid)])+'|guarded-prep3').encode()).hexdigest()
    if target.exists() and reportfile.exists():
        old=read(reportfile)
        if old['fingerprint']!=fingerprint:raise RuntimeError('Changed input: choose new output version '+sid)
        all_reports.append(old);continue
    im=cv2.imread(str(B/row['init_file']))
    # Explicit two title-card exceptions missed by OCR; content remains source-derived.
    title_mask=np.zeros(im.shape[:2],np.uint8)
    rect=C.get('title_masks',{}).get(sid)
    if rect:cv2.rectangle(title_mask,tuple(rect[:2]),tuple(rect[2:]),255,-1)
    if title_mask.any():im=cv2.inpaint(im,title_mask,5,cv2.INPAINT_TELEA)
    gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    black=np.mean(gray<10,axis=1)>.985
    top=0;bottom=len(im)
    while top<len(im)//4 and black[top]:top+=1
    while bottom>len(im)*3//4 and black[bottom-1]:bottom-=1
    if top<8:top=0
    if len(im)-bottom<8:bottom=len(im)
    cropped=im[top:bottom]
    width=576;height=max(320,round(cropped.shape[0]/64)*64)
    init=cv2.resize(cropped,(width,height),interpolation=cv2.INTER_AREA)
    prepared=B/'prepared'/f'{sid}.png';cv2.imwrite(str(prepared),init)
    payload={'prompt':prompt,'init_images':[base64.b64encode(prepared.read_bytes()).decode()],
             'width':width,'height':height,'steps':C['steps'],'cfg_scale':1,'seed':seed,
             'denoising_strength':C['strength'],'sampler_name':'Euler','batch_size':1}
    begin=time.monotonic()
    req=urllib.request.Request(C['image_server_url'].rstrip('/')+'/sdapi/v1/img2img',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=300) as f:response=json.load(f)
    if len(response.get('images',[]))!=1:raise RuntimeError('Expected one generated image')
    raw=B/'art-raw'/f'{sid}.png';raw.write_bytes(base64.b64decode(response['images'][0].split(',')[-1]))
    seconds=time.monotonic()-begin
    generated=cv2.imread(str(raw))
    if generated is None or generated.shape[:2]!=(height,width):raise RuntimeError('Invalid generated output '+sid)
    result=ocr(generated);mask=np.zeros((height,width),np.uint8);removed=[];rejected=[]
    if result.txts:
        for box,txt,score in zip(result.boxes,result.txts,result.scores):
            if float(score)<.6:continue
            pts=np.asarray(box,np.int32)
            _,_,bw,bh=cv2.boundingRect(pts)
            if cv2.contourArea(pts)/mask.size>.08 or bh/height>.18:
                rejected.append({'text':txt,'score':float(score),'box':pts.tolist(),'reason':'oversized OCR box'});continue
            cv2.fillPoly(mask,[pts],255);removed.append({'text':txt,'score':float(score),'box':pts.tolist()})
    if np.mean(mask>0)>.12:mask[:]=0;rejected.extend(removed);removed=[]
    if mask.any():
        mask=cv2.dilate(mask,np.ones((5,5),np.uint8));generated=cv2.inpaint(generated,mask,4,cv2.INPAINT_TELEA)
    cv2.imwrite(str(target),generated)
    # Retain the complete portrait/active picture; fill widescreen edges with a soft derived backdrop.
    fg=Image.open(target).convert('RGB');factor=max(1920/fg.width,1080/fg.height)
    bg=fg.resize((round(fg.width*factor),round(fg.height*factor)),Image.Resampling.LANCZOS)
    x=(bg.width-1920)//2;y=(bg.height-1080)//2;bg=bg.crop((x,y,x+1920,y+1080)).filter(ImageFilter.GaussianBlur(55))
    bg=ImageEnhance.Brightness(bg).enhance(.52)
    fg.thumbnail((1920,1080),Image.Resampling.LANCZOS)
    # Scale up to full canvas height, retaining source aspect.
    fg=Image.open(target).convert('RGB').resize((round(width*1080/height),1080),Image.Resampling.LANCZOS)
    bg.paste(fg,((1920-fg.width)//2,0));bg.save(B/'canvas'/f'{sid}.png')
    report={'id':sid,'fingerprint':fingerprint,'source_time':row['source_time'],'source_interval':[row['at'],row['end']],
            'init_sha256':digest(prepared),'raw_sha256':digest(raw),'output_sha256':digest(target),
            'strength':C['strength'],'seed':seed,'steps':C['steps'],'size':[width,height],'crop_black_bars':[top,bottom],
            'generation_seconds':round(seconds,3),'output_ocr_removed':removed,'output_ocr_rejected':rejected,'source_mask_ratio':row['mask_ratio'],
            'manual_title_mask':bool(title_mask.any()),'semantic_review':'pending','api':'local sd-server img2img'}
    report['local_caption']=caption;report['prompt']=prompt;report['caption_model']=cap['model']
    write(reportfile,report);all_reports.append(report)
    write(B/'conversion-progress.json',{'complete':len(all_reports),'total':len(m['shots']),'last':sid,'reports':all_reports})
    print(json.dumps({'complete':len(all_reports),'total':len(m['shots']),'id':sid,'seconds':round(seconds,2)},ensure_ascii=False),flush=True)
    if (ix+1)%12==0 or ix+1==len(m['shots']):
        page=ix//12;rows=m['shots'][page*12:(page+1)*12]
        sheet=Image.new('RGB',(960,math.ceil(len(rows)/6)*316),'#20252b');draw=ImageDraw.Draw(sheet)
        for j,r in enumerate(rows):
            p=B/'art'/f"{r['id']}.png"
            if not p.exists():continue
            pic=Image.open(p);pic.thumbnail((156,278));x=(j%6)*160;y=(j//6)*316;sheet.paste(pic,(x,y));draw.text((x+2,y+280),f"{r['id']} {r['at']:.2f}",fill='white')
        sheet.save(B/'contacts'/f'art-{page+1:02d}.jpg')
print('CONVERSION_BATCH_COMPLETE',len(all_reports),flush=True)
