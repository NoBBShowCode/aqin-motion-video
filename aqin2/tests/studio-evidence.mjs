// Visual evidence on a disposable workspace. The test only reads project revisions.
import {chromium} from 'playwright-core';
import {chrome} from '../../scripts/chrome.mjs';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createInterface} from 'node:readline';
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';

const workspace=process.argv[2],output=path.join(workspace,'evidence');
fs.mkdirSync(output,{recursive:true});
const server=spawn(process.env.AQIN_PYTHON||'python',['-X','utf8','-m','aqin2.desktop','--serve','--workspace',workspace],
  {stdio:['pipe','pipe','inherit'],windowsHide:true});
const [line]=await once(createInterface({input:server.stdout}),'line');
const {origin,token}=JSON.parse(line);
const browser=await chromium.launch({executablePath:chrome(),chromiumSandbox:true});
const page=await browser.newPage({viewport:{width:1480,height:960}});
const issues=[];
page.on('pageerror',e=>issues.push(String(e)));
page.on('response',async r=>{if(!r.ok()&&r.status()!==304)console.log(r.url(),(await r.text().catch(()=>'')).slice(0,200))});
try{
  await page.route(origin+'/',async route=>{
    const response=await route.fetch({headers:{...route.request().headers(),authorization:'Bearer '+token}});
    const html=(await response.text()).replace('run(home);',
      'window.probe={get stage(){return transport},get state(){return state},get selection(){return selection()},openProject,seek,select};run(home);');
    await route.fulfill({response,body:html});
  });
  await page.goto(origin+'/');
  await page.locator('[data-act=open]').first().click();
  const until=fn=>page.waitForFunction(fn,null,{timeout:240000});
  await until(()=>probe.stage?.warm||probe.stage?.failed);
  const status=await page.locator('#liveState').innerText();
  console.log(status);
  assert.ok(await page.evaluate(()=>probe.stage.warm),status);
  const state=await page.evaluate(()=>probe.state);
  const render=async(frame,draft=null)=>{
    const serial=await page.evaluate(({frame,draft})=>{
      probe.seek(frame,false,false);
      return probe.stage.request(frame,true,draft);
    },{frame,draft});
    await page.waitForFunction(({serial,frame})=>{
      const el=probe.stage.screen;
      return probe.stage.failed||(+el.dataset.frame===frame&&+el.dataset.serial===serial&&el.dataset.quality==='clear');
    },{serial,frame},{timeout:60000});
    return page.evaluate(()=>{
      if(probe.stage.failed)throw Error(document.querySelector('#liveState').innerText);
      return probe.stage.lastBoxes;
    });
  };
  const rows=[];
  for(const s of state.scenes){
    const node=s.nodes.find(x=>x.contractVersion===2);
    if(!node)continue;
    const f=s.startFrame+Math.floor((s.endFrame-s.startFrame)*.7);
    const hits=await render(f);
    rows.push({scene:s.sceneId,kind:node.visualKind,frame:f,fields:Object.keys(node.props),
      objects:hits.filter(x=>x.interactiveOnly&&x.subObjectId).map(x=>x.subObjectId)});
  }
  console.log('contracts',rows.length);
  fs.writeFileSync(path.join(output,'contracts.json'),JSON.stringify(rows,null,2));
  const first=state.scenes[0].nodes[0];
  if(first.visualKind==='order'){
    const hits=await render(45);
    for(const id of ['left','right','slot-0','a','b'])assert.ok(hits.some(x=>x.subObjectId===id&&x.interactiveOnly),id);
    await page.locator('[data-act=view][data-id="画布"]').click();
    await page.locator('.objectRow [data-sub=left]').click();
    await render(340);await render(45);
    assert.equal(await page.evaluate(()=>probe.selection.subObjectId),'left');
    await page.locator('.objectRow [data-sub=b]').click();
    await page.screenshot({path:path.join(output,'editor.png')});
    for(const id of ['left','right','slot-0','b']){
      const boxes=await render(45,{sceneId:state.scenes[0].sceneId,nodeId:first.nodeId,subObjectId:id,change:{hidden:true}});
      assert.ok(!boxes.some(x=>x.subObjectId===id),id+' hidden');
    }
  }
  const frames=first.visualKind==='order'?[5,45,105,130,state.scenes[15].startFrame+155,4325]:[0,19,65,110];
  await page.locator('#signature').check();
  await until(()=>probe.stage?.signatureReady||probe.stage?.failed);
  const {width,height}=state.canvas;
  await page.setViewportSize({width:width+50,height:height+50});
  await page.addStyleTag({content:'#screen{position:fixed!important;top:0;left:0;width:'+width+'px!important;height:'+height+'px!important;max-height:none!important;max-width:none!important;transform:none!important;z-index:9999999} #screen>*:not(iframe),.viewTools{display:none!important} #screen iframe{transform:none!important}'});
  const geometry={};
  for(const frame of frames){
    geometry[frame]=await render(frame);
    await page.screenshot({path:path.join(output,'live-'+frame+'.png'),clip:{x:0,y:0,width,height}});
    const signature=await page.frames()[1].evaluate(()=>window.MOTIONGIT_SIGNATURE_STATE);
    assert.equal(signature.time,frame/60);
    console.log(frame,signature.tone,signature.clock);
  }
  assert.deepEqual(issues,[]);
  fs.writeFileSync(path.join(output,'boxes.json'),JSON.stringify(geometry,null,2));
}finally{
  server.stdin.end();await browser.close();
}
