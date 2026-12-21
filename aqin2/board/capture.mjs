/* Gather actual output samples from the same offline origin used for L2 validation. */
import fs from 'node:fs';
import {launch, sandbox} from '../audit.mjs';

const {files,canvas,frames,selectors}=JSON.parse(fs.readFileSync(0,'utf8'));
const blobs=new Map(Object.entries(files).map(([name,value])=>[name,Buffer.from(value,'base64')]));
const errors=new Set(), browser=await launch();
try{
  const host=await sandbox(browser,blobs,'demos/sequence.html',canvas,errors);
  try{
    const page=host.page;
    await page.evaluate(()=>window.motionDemo.ready);
    const events=await page.evaluate(async()=>{
      const result=[];
      for(const unit of window.motionUnits){
        await window.renderAt(unit.start/60);
        for(const {t,type,g,p,d} of window.SFX)
          result.push({time:t+unit.start/60,type,g,p,d,sceneId:unit.id,status:'authored'});
      }
      return result;
    });
    const samples={}, images=[];
    const capture=new Set(frames);
    const duration=await page.evaluate(()=>window.motionDemo.duration);
    const steps=Array.from({length:Math.ceil(duration*4)},(_,i)=>i*15);
    for(const frame of [...new Set([...frames,...steps])].sort((a,b)=>a-b)){
      const boxes=await page.evaluate(async({frame,selectors})=>{
        await window.motionDemo.renderAt(frame/60,true);
        const found={},root=document.getElementById('host').shadowRoot;
        for(const [id,selector] of Object.entries(selectors)){
          const node=[...root.querySelectorAll(selector)].find(el=>
            el.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}));
          if(!node)continue;
          const {x,y,width,height}=node.getBoundingClientRect();
          if(width>0&&height>0) found[id]=[x+width/2,y+height/2].map(n=>+n.toFixed(2));
        }
        return found;
      },{frame,selectors});
      for(const [id,xy] of Object.entries(boxes)) (samples[id]??=[]).push([frame/60,xy]);
      if(capture.has(frame))images.push({frame,jpeg:(await page.screenshot({type:'jpeg',quality:86})).toString('base64')});
    }
    if(errors.size)throw Error([...errors].join(', '));
    process.stdout.write(JSON.stringify({samples,events,images}));
  }finally{await host.close()}
}finally{await browser.close()}
