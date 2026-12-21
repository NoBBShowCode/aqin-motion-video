// Run after python -m aqin2.specimen --all. Never uses the desktop session.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {createHash} from 'node:crypto';
import {audit,launch,sandbox} from '../audit.mjs';

const workspace=process.argv[2]||path.join(os.homedir(),'Aqin');
const root=path.resolve(workspace,'library/motions/builtin-1.0-bridge/boards');
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const links=[...html.matchAll(/href="([0-9]{2}-[A-Z]\/(?:portrait|landscape)\/[a-f0-9]{16}\/series)\/preview\.html"/g)];
assert.equal(links.length,21);
const counts={portrait:0,landscape:0};
let changed=0,fields=0,examples=0,comparisons=0;
const browser=await launch();
async function verify(folder){
  const dir=path.join(root,folder);
  const m=JSON.parse(fs.readFileSync(path.join(dir,'manifest.json')));
  const layout=m.provenance.layout;
  assert.equal(m.schema,'motion-package-v1');
  assert.equal(m.visualGuide.layout,'specimen-board-v1');
  assert.equal(m.units.length+1,m.demos.length);
  assert.equal(m.assets.length,m.units.length*3);
  counts[layout]+=m.units.length;
  const files=new Map();
  for(const {path:name,sha256,bytes} of m.files){
    const src=path.resolve(dir,name);
    assert.ok(src.startsWith(dir+path.sep));
    const file=fs.readFileSync(src);
    assert.equal(bytes,file.length);
    assert.equal(sha256,createHash('sha256').update(file).digest('hex'));
    if(name.startsWith('demos/'))files.set(name,file);
  }
  // Verify even transient values such as status.done, which are recreated after mounting.
  const errors=new Set(), host=await sandbox(browser,files,m.demos[0].src,m.canvas,errors);
  try{
    const result=await host.page.evaluate(async()=>{
      const demo=window.motionDemo;
      await demo.ready;
      let count=0;
      for(const u of window.motionUnits){
        const slots=u.params.filter(p=>p.type==='text');
        const values=Object.fromEntries(slots.map((p,i)=>[p.key,String.fromCharCode(0x5f10+i)]));
        demo.setParams({...values,accent:'#B12BC8'});
        const seen=new Set();
        for(let i=0;i<21;i++){
          await demo.renderAt((u.start+u.frameCount*i/21)/60,true);
          const tree=document.querySelector('#host').shadowRoot.getElementById('stage');
          if(/AQINFIELD\w+?END/.test(tree.innerHTML))throw Error('unbound marker in '+u.id);
          for(const [key,v] of Object.entries(values))if(tree.textContent.includes(v))seen.add(key);
        }
        for(const p of slots)if(!seen.has(p.key))throw Error('missing '+u.id+':'+p.key);
        count+=seen.size;
      }
      return count;
    });
    fields+=result;
    assert.deepEqual([...errors],[]);
  }finally{await host.close()}
  for(const demo of m.demos){
    const n=Math.round(60*demo.duration);
    const project={revisionId:'check',canvas:{...m.canvas,fps:60,durationFrames:n},
      scenes:[{sceneId:demo.id,startFrame:0,endFrame:n}]};
    const report=await audit(browser,project,{files,demo:demo.src,
      props:Object.fromEntries(m.contentSlots.map(x=>[x.key,x.default]))});
    assert.ok(report.ok,folder+'/'+demo.id+JSON.stringify(report.issues));
    for(const diff of report.comparisons){changed+=diff.changedPixels;comparisons++}
    examples++;
  }
  console.log(m.packageId,layout,m.units.length,'groups',m.demos.length,'demos');
}
try{
  const queue=links.map(m=>m[1]);
  async function worker(){while(queue.length)await verify(queue.shift())}
  await Promise.all([worker(),worker()]);
  console.log({counts,fields,examples,comparisons,changed});
  assert.deepEqual(counts,{portrait:54,landscape:47});
  assert.equal(examples,122);
  assert.equal(changed,0);
}finally{await browser.close()}
