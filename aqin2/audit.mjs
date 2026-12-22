import fs from 'node:fs';
import {fileURLToPath} from 'node:url';
import {resolve,extname} from 'node:path';
import {chromium} from 'playwright-core';
import {chrome} from '../scripts/chrome.mjs';
import {collectAuditFrames,representativeFrames} from '../scripts/audit_macro_project.mjs';
import {measureTypography} from '../scripts/typography_audit.mjs';
import {encode} from './encode.mjs';
import {timeMap,outputAt,seededRandom,eventsAt,startOffset} from './time.mjs';

const origin='https://aqin.invalid/';
const types={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css',
  '.json':'application/json','.svg':'image/svg+xml','.png':'image/png','.jpg':'image/jpeg',
  '.webp':'image/webp','.ttf':'font/ttf','.mp4':'video/mp4','.webm':'video/webm','.woff2':'font/woff2'};
const policy="default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "+
  "img-src 'self' data:; media-src 'self' data:; font-src 'self' data:; connect-src 'none'; "+
  "base-uri 'none'; form-action 'none'; frame-src 'none'; worker-src 'none'; object-src 'none'";
const documentHTML='<!doctype html><meta charset="utf-8"><style>'+
  '@font-face{font-family:Aqin;src:url(/fallback.ttf)}'+
  '*{box-sizing:border-box;animation:none!important;transition:none!important}body{margin:0;font:600 18px Aqin,sans-serif}'+
  '#stage{width:100vw;height:100vh;overflow:hidden;position:relative;background:#f2f5fa}span{white-space:pre}'+
  '</style><main id="stage"></main>';

export async function launch() {
  return chromium.launch({executablePath:chrome(),headless:true,chromiumSandbox:true,
    args:['--force-color-profile=srgb','--disable-gpu','--disable-accelerated-2d-canvas',
          '--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND']});
}

function restrict() {
  const deny=name=>()=>{console.error('blocked:'+name);throw Error('blocked:'+name)};
  // v1's DOM signature decodes its local PNG sample via fetch(...).blob().
  // Keep CSP connect-src 'none' and never delegate to the browser's fetch.
  Object.defineProperty(window,'fetch',{configurable:false,writable:false,value:async url=>{
    const prefix='data:image/png;base64,';
    if(typeof url!=='string'||!url.startsWith(prefix))return deny('fetch')();
    return new Response(Uint8Array.from(atob(url.slice(prefix.length)),c=>c.charCodeAt(0)),
                        {headers:{'Content-Type':'image/png'}});
  }});
  for(const name of ['setTimeout','setInterval','requestAnimationFrame','requestIdleCallback','Worker',
                     'SharedWorker','WebSocket','WebTransport','EventSource','RTCPeerConnection','open','XMLHttpRequest']){
    Object.defineProperty(window,name,{value:deny(name),configurable:false,writable:false});
  }
  Object.defineProperty(Math,'random',{value:deny('random'),configurable:false,writable:false});
  Object.defineProperty(window,'Date',{value:deny('Date'),configurable:false,writable:false});
  Object.defineProperty(Performance.prototype,'now',{value:deny('now'),configurable:false,writable:false});
  for(const k of ['getRandomValues','randomUUID'])
    Object.defineProperty(Crypto.prototype,k,{value:deny(k),configurable:false,writable:false});
  addEventListener('securitypolicyviolation',e=>console.error('blocked:'+e.violatedDirective));
}

export async function sandbox(browser,files,entry,viewport,errors) {
  const context=await browser.newContext({viewport,deviceScaleFactor:1,serviceWorkers:'block',
    offline:true,acceptDownloads:false,permissions:[],reducedMotion:'reduce'});
  try {
    await context.addInitScript(restrict);
    let initial=true;
    await context.route('**/*',route=>{
      const request=route.request(), url=new URL(request.url());
      let name;
      try {name=decodeURIComponent(url.pathname.slice(1))}
      catch {errors.add('invalid-request');return route.abort()}
      // No passthrough, file access, redirects, second navigation or host filesystem.
      if (url.origin+'/'!==origin || request.method()!=='GET'||!files.has(name)||
          (request.isNavigationRequest() && (!initial||name!==entry))) {
        errors.add('blocked-request');return route.abort();
      }
      if(request.isNavigationRequest()) initial=false;
      const resource=files.get(name);
      return route.fulfill({body:typeof resource==='function'?resource():resource,contentType:(types[extname(name)]||'application/octet-stream'),
        headers:{'Content-Security-Policy':policy,'X-DNS-Prefetch-Control':'off','Cache-Control':'no-store'}});
    });
    await context.routeWebSocket('**/*',socket=>{errors.add('blocked-websocket');socket.close()});
    const page=await context.newPage();
    page.on('pageerror',e=>errors.add(e.message.slice(0,200)));
    page.on('console',m=>{if(m.type()==='error')errors.add(m.text().slice(0,200))});
    page.on('download',d=>{errors.add('blocked-download');d.cancel()});
    page.on('dialog',d=>{errors.add('blocked-dialog');d.dismiss()});
    await page.goto(origin+entry,{timeout:8000});
    const cdp=await context.newCDPSession(page);
    // Same lossless CDP path as scripts/render_project.mjs. No file:// access.
    const capture=async()=> (await cdp.send('Page.captureScreenshot',{format:'png',optimizeForSpeed:true})).data;
    return {page,capture,close:()=>context.close()};
  } catch(error){await context.close();throw error}
}

function overlap(a,b){
  return a.left<b.left+b.width && b.left<a.left+a.width && a.top<b.top+b.height && b.top<a.top+a.height;
}
function intersects(a,b){
  if(!overlap(a.box,b.box))return false;
  if(!a.obb&&!b.obb)return true;
  const points=({obb,box:{left:x,top:y,width:w,height:h}})=>obb??[{x,y},{x:x+w,y},{x:x+w,y:y+h},{x,y:y+h}];
  const p=points(a),q=points(b);
  for(const poly of [p,q])for(const [i,v] of poly.entries()){
    const w=poly[(i+1)%4],dot=t=>t.x*(v.y-w.y)+t.y*(w.x-v.x);
    if(Math.max(...p.map(dot))<=Math.min(...q.map(dot))||Math.max(...q.map(dot))<=Math.min(...p.map(dot)))return false;
  }
  return true;
}
async function geometry(page,project,scene,frame,boxes){
  const issues=[], {width,height}=project.canvas;
  const add=(kind,nodeId,extra={})=>issues.push({revisionId:project.revisionId,sceneId:scene.sceneId,frame,nodeId,kind,...extra});
  const {findings,measurements}=await measureTypography(page,frame,60);
  for(const x of findings) add(x.kind,x.selector,{box:x.box});
  for(const x of measurements){
    if(parseFloat(x.fontSize)<(project.minFontSize??12)) add('small-text',x.selector);
    if([...x.text].length*60/(scene.endFrame-scene.startFrame)>(project.maxCps??24)) add('reading-speed',x.selector);
  }
  for(const x of boxes){
    if(x.interactiveOnly)continue;
    const b=x.box;
    if(x.clippedBy) add('container-clipping',x.nodeId,{container:x.clippedBy,box:b});
    if(x.auditPolicy!=='allow-bleed'&&(b.left<0||b.top<0||b.left+b.width>width||b.top+b.height>height)) add('outside-stage',x.nodeId,{box:b,warning:!!x.manual});
    if(x.auditPolicy==='ignore-occlusion'||!['foreground-card','foreground-text','evidence-media'].includes(x.semanticRole)) continue;
    for(const y of boxes) if(!y.interactiveOnly&&y.auditPolicy!=='ignore-occlusion'&&['subtitle-safe-zone','presenter-face'].includes(y.semanticRole)&&intersects(x,y))
      add('occlusion',x.nodeId,{warning:!!(x.manual||y.manual),componentId:x.componentId,targetId:y.nodeId,targetRole:y.semanticRole,box:b,targetBox:y.box});
  }
  return {issues,labels:measurements.map(x=>x.text)};
}

async function pixelDiff(browser,a,b){
  if(a===b) return {changedPixels:0,pixelsOverOne:0};
  const page=await browser.newPage();
  try {
    return await page.evaluate(async pair=>{
      const [x,y]=await Promise.all(pair.map(async data=>{
        const image=new Image();image.src='data:image/png;base64,'+data;await image.decode();
        const canvas=document.createElement('canvas');canvas.width=image.width;canvas.height=image.height;
        const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0);
        return ctx.getImageData(0,0,image.width,image.height).data;
      }));
      let changedPixels=0,pixelsOverOne=0,pixelsOverTen=0;
      for(let i=0;i<x.length;i+=4){
        let d=0;
        for(let c=i;c<i+4;c++) d=Math.max(d,Math.abs(x[c]-y[c]));
        if(d)changedPixels++;
        if(d>1)pixelsOverOne++;
        if(d>10)pixelsOverTen++;
      }
      return {changedPixels,pixelsOverOne,pixelsOverTen};
    },[a,b]);
  }finally{await page.close()}
}

function framesFor(project){
  let cursor=0;
  const scenes=project.scenes.map(s=>{
    if(s.startFrame!==cursor) throw Error('non-contiguous scene');
    cursor=s.endFrame;
    const knots=timeMap(s);
    const points=new Set(knots.map(k=>k.outputFrame));
    function add(nodes){
      for(const n of nodes??[]){
        const offset=startOffset(s,n,knots);
        const map=f=>['media-frame','presenter-window','subtitle-layer'].includes(n.type)
          ?s.startFrame+offset+f:outputAt(knots,offset+f);
        if(offset)points.add(map(0));
        for(const f of [n.inFrame,n.outFrame]) if(Number.isInteger(f))points.add(map(f));
        for(const track of Object.values(n.tracks??{})) for(const k of track) points.add(map(k.frame));
        add(n.children);
      }
    }
    add(s.nodes);
    return {...s,knots:[...points].sort((a,b)=>a-b).map(outputFrame=>({outputFrame}))};
  });
  if(cursor!==project.canvas.durationFrames) throw Error('incomplete scene coverage');
  const samples=collectAuditFrames({...project.canvas,scenes}).map(x=>x.frame);
  return samples.sort((a,b)=>seededRandom(991,a)-seededRandom(991,b));
}

// Caller supplies bytes, never an untrusted host path. A browser may be shared across jobs.
export async function audit(browser,project,{files=new Map(),demo,props={},onFrame,capture,inspectModules,stillFrame}={}){
  const {width,height,durationFrames,fps}=project.canvas;
  if(fps!==60||![width,height,durationFrames].every(v=>Number.isInteger(v)&&v>0)||
     width>4096||height>4096||durationFrames>216000) throw Error('invalid-canvas');
  const samples=framesFor(project),errors=new Set(),comparisons=[],issues=[],labels=new Set();
  files=new Map(files);
  if(!demo){
    files.set('index.html',documentHTML);
    for(const file of ['runtime.mjs','signal.mjs','time.mjs']) files.set(file,fs.readFileSync(new URL(file,import.meta.url)));
    files.set('fallback.ttf',fs.readFileSync(new URL('../assets/fonts/NotoSansSC.ttf',import.meta.url)));
  }
  async function fresh(){
    const host=await sandbox(browser,files,demo||'index.html',{width,height},errors);
    try{
      if(inspectModules)return host;
      await host.page.evaluate(async({project,demo,props})=>{
        if(!demo) await (await import('/runtime.mjs')).mount(project);
        if(typeof window.renderAt!=='function')throw Error('missing-renderAt');
        if(demo && window.motionDemo){
          await window.motionDemo.ready;
          if(Object.keys(props).length) await window.motionDemo.setParams(props);
        } else if(demo && window.setProps) await window.setProps(props);
        await document.fonts.ready;
      },{project,demo,props});
      return host;
    } catch(err){await host.close();throw err}
  }
  async function draw(host,frame){
    return host.page.evaluate(async({frame,props})=>{
      const boxes=await window.renderAt(window.motionDemo?frame/60:frame,props);
      await document.fonts.ready;
      await Promise.all([...document.images].filter(el=>el.src).map(el=>el.decode()));
      return boxes;
    },{frame,props});
  }
  const host=await fresh();
  const sceneAt=f=>project.scenes.find(s=>f>=s.startFrame&&f<s.endFrame);
  let first,animated=false,visiblePillars=0,visibleItems=0;
  const canvasLabels=new Set();
  try{
    if(inspectModules){
      const schemas=await host.page.evaluate(async names=>{
        const entries=[];
        for(const name of names){
          if(!/^(signal|[a-f0-9]{64})\.mjs$/.test(name))throw Error('invalid-module-name');
          const {meta}=await import('/'+name);
          entries.push([name,{editablePropsSchema:meta.editablePropsSchema,subObjects:meta.subObjects??[]}]);
        }
        return Object.fromEntries(entries);
      },inspectModules);
      if(errors.size)throw Error('sandbox rejected schema');
      return schemas;
    }
    if(stillFrame!==undefined){
      if(!Number.isInteger(stillFrame)||stillFrame<0||stillFrame>=durationFrames)throw Error('invalid-frame');
      const boxes=await draw(host,stillFrame);
      const png=await host.capture();
      if(errors.size)throw Error('sandbox rejected frame');
      return {png,boxes:demo?[]:boxes};
    }
    if(capture && !demo) {
      const receipt=await encode(host,project,capture,frame=>draw(host,frame));
      if(errors.size) throw Error('sandbox errors during encoding');
      return receipt;
    }
    const reloadFrames=samples.length<=32?new Set(samples):new Set([
      ...representativeFrames({...project.canvas,scenes:project.scenes}),
      ...project.scenes.flatMap(s=>[s.startFrame,Math.max(s.startFrame,s.endFrame-1)])
    ]);
    for(const frame of samples){
      await draw(host,frame);
      if(!reloadFrames.has(frame)&&!onFrame)continue;
      const a=await host.capture();
      first??=a;
      if(a!==first)animated=true;
      if(reloadFrames.has(frame)){
        const other=await fresh();
        try{
          await draw(other,frame);
          const diff=await pixelDiff(browser,a,await other.capture());
          comparisons.push({frame,...diff});
          const minorAa=diff.pixelsOverTen===0 && diff.pixelsOverOne<=8 && diff.changedPixels<=64;
          if(diff.changedPixels && !minorAa)issues.push({kind:'non-deterministic',revisionId:project.revisionId,
            sceneId:sceneAt(frame).sceneId,nodeId:'stage',frame,...diff});
        }finally{await other.close()}
      }
      if(onFrame)await onFrame(frame,Buffer.from(a,'base64'));
    }
    if(!demo)for(let frame=0;frame<durationFrames;frame++){
      const boxes=await draw(host,frame);
      const g=await geometry(host.page,project,sceneAt(frame),frame,boxes);
      const itemIds=new Set(boxes.filter(b=>b.componentId&&/^entity-\d+$/.test(b.nodeId)&&b.drawnText).map(b=>b.nodeId));
      visibleItems=Math.max(visibleItems,itemIds.size);
      for(const b of boxes){
        if(b.drawnText)canvasLabels.add(b.drawnText);
        if(b.pillars>visiblePillars)visiblePillars=b.pillars;
      }
      issues.push(...g.issues);for(const label of g.labels)labels.add(label);
    }
  }finally{await host.close()}
  for(const message of errors)issues.push({kind:'sandbox',message});
  if(demo&&!animated)issues.push({kind:'no-animated-preview'});
  const warnings=issues.filter(x=>x.warning),blocking=issues.filter(x=>!x.warning);
  return {ok:!blocking.length,issues:blocking,warnings,comparisons,labels:[...labels],canvasLabels:[...canvasLabels],visiblePillars,visibleItems,animated,
    soundEvents:eventsAt(project),geometryFrames:demo?0:durationFrames,
    fonts:demo?[]:['NotoSansSC.ttf']};
}

if(process.argv[1] && resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const request=JSON.parse(fs.readFileSync(0,'utf8'));
  const browser=await launch();
  try{
    const files=new Map(Object.entries(request.files??{}).map(([name,s])=>[name,Buffer.from(s,'base64')]));
    for (const [name,path] of Object.entries(request.paths??{}))files.set(name,()=>fs.readFileSync(path));
    const reports=[];
    for(const job of request.jobs)reports.push(await audit(browser,job.project,{...job,files}));
    process.stdout.write(JSON.stringify(reports));
  }finally{await browser.close()}
}
