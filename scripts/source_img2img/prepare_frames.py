from pathlib import Path
import cv2, hashlib, json, math, subprocess, time
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw
from rapidocr import RapidOCR

B = Path(__file__).resolve().parent
C=json.loads((B/'pipeline-config.json').read_text('utf8'))
VIDEO=Path(C['source_video'])
FF=C['ffmpeg']
MODEL=Path(C['transnet_model'])

def write(name, value): (B/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),'utf8')
for name in ['source-frames','clean-frames','masks','art','contacts']:(B/name).mkdir(exist_ok=True)
start=time.monotonic()
if not (B/'transnet-predictions.npz').exists():
    raw=subprocess.check_output([FF,'-hide_banner','-loglevel','error','-threads','2','-i',str(VIDEO),'-vf','fps=25,scale=48:27','-f','rawvideo','-pix_fmt','rgb24','pipe:1'])
    frames=np.frombuffer(raw,np.uint8).reshape(-1,27,48,3)
    opt=ort.SessionOptions();opt.intra_op_num_threads=4;opt.inter_op_num_threads=1
    model=ort.InferenceSession(str(MODEL),sess_options=opt,providers=['CPUExecutionProvider'])
    padend=25+(50-len(frames)%50)%50
    padded=np.concatenate([np.repeat(frames[:1],25,axis=0),frames,np.repeat(frames[-1:],padend,axis=0)])
    predictions=[]
    for i in range(0,len(padded)-99,50):
        y=model.run(None,{'input':padded[i:i+100][None].astype(np.float32)})[0][0,25:75,0]
        predictions.append(y)
        if i%1000==0:print('TRANSNET',i,'/',len(frames),flush=True)
    logits=np.concatenate(predictions)[:len(frames)]
    prob=1/(1+np.exp(-np.clip(logits,-60,60))) if logits.min()<0 or logits.max()>1 else logits
    np.savez_compressed(B/'transnet-predictions.npz',frames=frames,prob=prob,raw=logits)
else:
    z=np.load(B/'transnet-predictions.npz');frames=z['frames'];prob=z['prob']
n=len(frames);duration=n/25
# Group contiguous positive model predictions and keep their strongest boundary.
active=np.flatnonzero(prob>=.5);clusters=np.split(active,np.where(np.diff(active)>1)[0]+1) if len(active) else []
cuts=[0]
for group in clusters:
    if not len(group):continue
    frame=int(group[np.argmax(prob[group])])+1
    if frame-cuts[-1]>=10 and n-frame>=10:cuts.append(frame)
cuts.append(n)
shots=[]
for scene,(a,b) in enumerate(zip(cuts,cuts[1:])):
    # More images within a long shot only after meaningful visual change or a 4s hold.
    boundaries=[a];anchor=cv2.cvtColor(frames[a],cv2.COLOR_RGB2GRAY).astype(float)
    for f in range(a+35,b-12,5):
        now=cv2.cvtColor(frames[f],cv2.COLOR_RGB2GRAY).astype(float)
        diff=float(np.mean(np.abs(now-anchor)))/255
        if (f-boundaries[-1]>=35 and diff>.115) or f-boundaries[-1]>=100:
            boundaries.append(f);anchor=now
    if len(boundaries)>1 and b-boundaries[-1]<20:boundaries.pop()
    for x,y in zip(boundaries,boundaries[1:]+[b]):
        shots.append({'id':f'S{len(shots)+1:03d}','scene':scene+1,'start_frame':x,'end_frame':y,'at':x/25,'end':y/25,
                      'boundary':'transnet' if x==a else 'within-shot-change-or-hold', 'cut_probability':float(prob[max(0,x-1)])})
ocr=RapidOCR(params={'EngineConfig.onnxruntime.intra_op_num_threads':2,'EngineConfig.onnxruntime.inter_op_num_threads':1,'Global.use_cls':False,'Det.limit_type':'max','Det.limit_side_len':736,'Global.log_level':'error'})
cap=cv2.VideoCapture(str(VIDEO))
for i,row in enumerate(shots):
    candidates=[]
    a=row['start_frame'];b=row['end_frame']
    for frac in [.25,.5,.75]:
        f=round(a+(b-a-1)*frac)
        # Pick clear interior frames, never a blended boundary frame.
        gray=cv2.cvtColor(frames[f],cv2.COLOR_RGB2GRAY)
        quality=float(cv2.Laplacian(gray,cv2.CV_64F).var())*(1-float(prob[f]))
        candidates.append((quality,f))
    _,selected=max(candidates)
    cap.set(cv2.CAP_PROP_POS_MSEC,selected*40);ok,image=cap.read()
    if not ok:raise RuntimeError('Failed frame extraction '+row['id'])
    image=cv2.resize(image,(576,1024),interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(B/'source-frames'/f"{row['id']}.png"),image)
    result=ocr(image);mask=np.zeros(image.shape[:2],np.uint8);removed=[];rejected=[]
    if result.txts:
        for box,txt,score in zip(result.boxes,result.txts,result.scores):
            if float(score)<.55:continue
            # Burned captions/namecards/watermarks: text only, never a whole horizontal strip.
            pts=np.asarray(box,dtype=np.int32)
            _,_,bw,bh=cv2.boundingRect(pts)
            if cv2.contourArea(pts)/mask.size>.08 or bh/image.shape[0]>.18:
                rejected.append({'text':txt,'score':float(score),'box':pts.tolist(),'reason':'oversized OCR box'});continue
            cv2.fillPoly(mask,[pts],255)
            removed.append({'text':txt,'score':float(score),'box':pts.tolist()})
    if np.mean(mask>0)>.12:mask[:]=0;rejected.extend(removed);removed=[]
    if mask.any():
        mask=cv2.dilate(mask,np.ones((5,5),np.uint8),iterations=1)
        cleaned=cv2.inpaint(image,mask,5,cv2.INPAINT_TELEA)
    else:cleaned=image
    cv2.imwrite(str(B/'clean-frames'/f"{row['id']}.png"),cleaned);cv2.imwrite(str(B/'masks'/f"{row['id']}.png"),mask)
    row.update(source_time=selected/25,source_frame=selected,source_file=f"source-frames/{row['id']}.png",init_file=f"clean-frames/{row['id']}.png",image=f"art/{row['id']}.png",ocr_removed=removed,ocr_rejected=rejected,mask_ratio=float(np.mean(mask>0)))
    if i%10==0:print('EXTRACT',i+1,'/',len(shots),flush=True)
cap.release()
for page in range(math.ceil(len(shots)/12)):
    batch=shots[page*12:(page+1)*12];sheet=Image.new('RGB',(960,math.ceil(len(batch)/6)*316),'#20252b');draw=ImageDraw.Draw(sheet)
    for j,row in enumerate(batch):
        im=Image.open(B/row['init_file']);im.thumbnail((156,278));x=(j%6)*160;y=(j//6)*316;sheet.paste(im,(x,y));draw.text((x+2,y+280),f"{row['id']} {row['at']:.2f}-{row['end']:.2f}",fill='white')
    sheet.save(B/'contacts'/f'source-{page+1:02d}.jpg')
write('frames-manifest.json',{'source':str(VIDEO),'source_seconds':duration,'fps':25,'model':'TransNetV2 ONNX community conversion of original model','model_source':'https://huggingface.co/elya5/transnetv2','model_sha256':hashlib.sha256(MODEL.read_bytes()).hexdigest(),'detected_scenes':len(cuts)-1,'selected_images':len(shots),'threshold':.5,'elapsed_seconds':time.monotonic()-start,'shots':shots})
print(json.dumps({'detected_scenes':len(cuts)-1,'selected_images':len(shots),'source_seconds':duration,'seconds':round(time.monotonic()-start,2)}),flush=True)
