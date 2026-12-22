// Run on an isolated workspace copy. Use a fresh cache for cold measurements.
import {chromium} from 'playwright-core';
import {chrome} from '../../scripts/chrome.mjs';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createInterface} from 'node:readline';
import {writeFileSync,existsSync,readdirSync} from 'node:fs';
import assert from 'node:assert/strict';
const workspace=process.argv[2];
if(!workspace)throw Error('Pass the path to a test workspace');
const cold=!existsSync(workspace+'/cache/live')||!readdirSync(workspace+'/cache/live').length;
const server=spawn(process.env.AQIN_PYTHON||'python',['-X','utf8','-m','aqin2.desktop','--serve','--workspace',workspace],
  {stdio:['pipe','pipe','inherit'],windowsHide:true});
const [line]=await once(createInterface({input:server.stdout}),'line');
const {origin,token}=JSON.parse(line);
const browser=await chromium.launch({executablePath:chrome(),chromiumSandbox:true});
const page=await browser.newPage({viewport:{width:1450,height:960}});
page.on('pageerror',e=>console.error(e));
page.on('console',m=>{if(m.type()==='error')console.error(m.text().slice(0,250))});
try{
  await page.route('**/*',async route=>{
    const req=route.request();
    if(new URL(req.url()).origin!==origin)return route.abort();
    if(req.url()!==origin+'/')return route.continue();
    const response=await route.fetch({headers:{...req.headers(),authorization:'Bearer '+token}});
    // Instrument the host only in this test renderer.
    const html=(await response.text()).replace('run(home);',
      'window.bench={get stage(){return transport},get state(){return state},seek};run(home);');
    return route.fulfill({response,body:html});
  });
  await page.goto(origin+'/');
  await page.locator('[data-act=open]').first().waitFor();
  const start=Date.now();
  await page.locator('[data-act=open]').first().click();
  await page.waitForSelector('#screen[data-frame],#retryLive:not([hidden])',{timeout:20000});
  const firstMs=Date.now()-start;
  await page.waitForFunction(()=>window.bench.stage?.warm||window.bench.stage?.failed,null,{timeout:90000});
  const warmMs=Date.now()-start;
  const status=await page.locator('#liveState').innerText();
  console.log({firstMs,warmMs,status});
  assert.ok(await page.evaluate(()=>bench.stage.warm),status);
  const samples=await page.evaluate(async smoke=>{
    const {stage,state,seek}=bench;
    const screen=stage.screen;
    const raf=()=>new Promise(r=>requestAnimationFrame(r));
    const until=async test=>{
      const start=performance.now();
      while(!test()){
        if(stage.failed||performance.now()-start>6000)throw Error(document.querySelector('#liveState').textContent+' '+JSON.stringify(screen.dataset));
        await raf();
      }
    };
    const stats={transform:[],scrub:[],release:[],start:[]};
    const done=async (f,quality)=>{
      await until(()=>+screen.dataset.frame===f&&+screen.dataset.serial===stage.serial&&(!quality||screen.dataset.quality===quality));
      await raf();
    };
    const slider=document.querySelector('#seek');
    function input(f,type){
      slider.value=f;
      slider.dispatchEvent(new Event(type,{bubbles:true}));
    }
    if(state.canvas.durationFrames!==6065||state.scenes.length!==29)throw Error('expected the 6065-frame Gate 0 fixture');
    const count=smoke?3:30;
    // Exercise the actual in-memory transform channel, without saving edits.
    screen.addEventListener('pointermove',e=>{
      const draft={sceneId:state.scenes[0].sceneId,nodeId:state.scenes[0].nodes[0].nodeId,transformOverride:{dy:e.clientY}};
      if(state.scenes[0].nodes[0].visualKind==='order'){
        draft.subObjectId='slot-0';
        draft.change={transformOverride:draft.transformOverride};
        delete draft.transformOverride;
      }
      stage.request(45,false,draft);
    });
    for(let i=0;i<count;i++){
      const t=performance.now();
      screen.dispatchEvent(new PointerEvent('pointermove',{clientY:i+1}));
      await done(45);
      stats.transform.push(performance.now()-t);
    }
    for(let i=0;i<count;i++){
      const f=(166+i*997)%state.canvas.durationFrames;
      const t=performance.now();
      input(f,'input');await done(f);
      stats.scrub.push(performance.now()-t);
      const u=performance.now();
      input(f,'change');await done(f,'clear');
      stats.release.push(performance.now()-u);
    }
    for(let i=0;i<20;i++)input(i*230,'input');
    input(2899,'change');await done(2899,'clear');
    seek(0,false,false);await done(0);
    for(let i=0;i<count;i++){
      const t=performance.now();
      document.querySelector('[data-act=playLive]').click();
      await until(()=>stage.playing&&+screen.dataset.frame>stage.first&&stage.audio.currentTime>=stage.start+1/60);
      stats.start.push(performance.now()-t);
      stage.stop();
      seek(0,false,false);await done(0);
    }
    // Compare the frame actually acknowledged by the sandbox with the live
    // AudioContext at the source start times, cuts and each second.
    const limit=smoke?360:1800;
    const markers=new Set([...stage.data.tracks.map(t=>t.at),...state.scenes.map(s=>s.startFrame),
                           ...Array.from({length:limit/60},(_,i)=>i*60)].filter(f=>f<limit));
    await stage.play();
    const lag=[];
    while(stage.audio.currentTime-stage.start<(smoke?6:30)){
      await raf();
      if(!stage.playing)throw Error(document.querySelector('#liveState').textContent);
      const expected=Math.floor((stage.audio.currentTime-stage.start)*60);
      if(expected>=0)lag.push([expected,+screen.dataset.frame]);
    }
    stage.stop();
    const alignment=[...markers].sort((a,b)=>a-b).map(f=>{
      const [clock,picture]=lag.reduce((a,b)=>Math.abs(a[0]-f)<=Math.abs(b[0]-f)?a:b);
      return {marker:f,clock,picture,delta:picture-clock};
    });
    return {stats,lag,alignment,canvas:state.canvas,scenes:state.scenes.length,revision:state.revisionId};
  },process.argv.includes('--smoke'));
  const p95=a=>a.slice().sort((x,y)=>x-y)[Math.ceil(.95*a.length)-1];
  const lag=samples.lag.map(([a,b])=>Math.abs(a-b));
  const result={cold,firstMs,warmMs,markerMax:Math.max(...samples.alignment.map(x=>Math.abs(x.delta))),
    markers:samples.alignment.length,chrome:browser.version(),p95:Object.fromEntries(Object.entries(samples.stats).map(([k,v])=>[k,p95(v)])),
    lagP95:p95(lag),lagMax:Math.max(...lag),frames:lag.length};
  console.log(result);
  writeFileSync(workspace+(cold?'/live-cold.json':'/live-hot.json'),JSON.stringify({result,...samples},null,2));
}finally{
  await browser.close();
  server.stdin.end();
}
