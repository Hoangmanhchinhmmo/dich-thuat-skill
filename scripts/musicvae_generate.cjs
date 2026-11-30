/* Local checkpoint inference. Requires @magenta/music 1.23.1 and Node >=18.
   Usage: node musicvae_generate.cjs runtime_dir checkpoint_dir output.json [seed] [count]
   No external server, cloud inference, or synthesized stand-in melody. */
'use strict';
const fs=require('fs'), path=require('path'), http=require('http'), crypto=require('crypto');
const {createRequire}=require('module');
const [runtime,checkpoint,output,seedArg='20261129',countArg='16']=process.argv.slice(2);
if(!runtime||!checkpoint||!output) throw Error('runtime checkpoint output [seed] [count] required');
if(fs.existsSync(output)) throw Error('Output exists: reuse it or choose a new version');
const req=createRequire(path.resolve(runtime,'package.json'));
const {MusicVAE}=req('@magenta/music/node/music_vae');
const tf=req('@tensorflow/tfjs');
const manifest=JSON.parse(fs.readFileSync(path.join(checkpoint,'weights_manifest.json'),'utf8'));
const allowed=new Set(['config.json','weights_manifest.json',...manifest.flatMap(g=>g.paths)]);
for(const f of allowed) if(path.basename(f)!==f) throw Error('Unsupported checkpoint path');
const hashes=Object.fromEntries([...allowed].map(f=>[f,crypto.createHash('sha256').update(fs.readFileSync(path.join(checkpoint,f))).digest('hex')]));
const seed=Number(seedArg), count=Number(countArg);
if(!Number.isInteger(count)||count<1||count>64) throw Error('count must be 1..64');
let state=seed>>>0;
Math.random=()=>{state+=0x6D2B79F5;let t=state;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return ((t^(t>>>14))>>>0)/4294967296;};
const server=http.createServer((request,response)=>{
  const file=decodeURIComponent(new URL(request.url,'http://localhost').pathname.slice(1));
  if(!allowed.has(file)){response.writeHead(404);response.end();return;}
  response.setHeader('Content-Type',file.endsWith('.json')?'application/json':'application/octet-stream');
  fs.createReadStream(path.join(checkpoint,file)).pipe(response);
});
(async()=>{
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  let model;
  try {
    await tf.setBackend('cpu'); await tf.ready();
    model=new MusicVAE(`http://127.0.0.1:${server.address().port}`);
    await model.initialize();
    const sequences=[];
    for(let i=0;i<count;i++){
      const z=tf.randomNormal([1,model.zDims],0,1,'float32',seed+i);
      try{sequences.push((await model.decode(z,0.55))[0]);}finally{z.dispose();}
      console.log(`MusicVAE inference ${i+1}/${count}`);
    }
    if(sequences.some(s=>!s.notes||!s.notes.length)) throw Error('Empty model output');
    const result={engine:'MusicVAE',package:'@magenta/music@1.23.1',backend:tf.getBackend(),checkpoint:path.resolve(checkpoint),checkpoint_sha256:hashes,seed,temperature:0.55,created_at:new Date().toISOString(),description:'Actual two-bar monophonic checkpoint inference; arrangement is a separate stage. Raw sequences are the reproducibility artifact.',sequences};
    fs.mkdirSync(path.dirname(path.resolve(output)),{recursive:true});
    fs.writeFileSync(output,JSON.stringify(result,null,2));
    console.log(JSON.stringify({output,sequences:sequences.length,notes:sequences.map(s=>s.notes.length)}));
  } finally {if(model)model.dispose();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1;server.close();});
