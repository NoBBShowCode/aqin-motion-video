// Calibrate on synthetic frames only. The portable project has no say in this cache.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {createHash,randomUUID} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {launchRenderBrowser,localRenderDefaults} from './core/render_browser.mjs';
import {chrome} from './core/chrome.mjs';
import {chromium} from 'playwright-core';

export function choice(cpu,gpu) {
  const times=result=>result.ms.slice().sort((a,b)=>a-b)[3];
  if(![cpu,gpu].every(r=>r.ms.length===7&&r.ms.every(t=>Number.isFinite(t)&&t>0)))return 'off';
  return cpu.digest===gpu.digest&&times(gpu)<.9*times(cpu)?'auto':'off';
}

async function sample(browser){
  const page=await browser.newPage({viewport:{width:1080,height:1920}});
  try{
    const cdp=await page.context().newCDPSession(page);
    const hash=createHash('sha256'),ms=[];
    await page.setContent('<style>body{margin:0;background:#ebecee}main{background:#184785;width:840px;height:620px;color:white;font:72px sans-serif;padding:20px}</style><main>Aqin 2.1</main><canvas width="1080" height="960"></canvas>');
    for(let i=0;i<9;i++){
      const t=performance.now();
      await page.evaluate(i=>{
        document.querySelector('main').style.transform='translate('+i*10+'px,80px)';
        const c=document.querySelector('canvas').getContext('2d');
        c.clearRect(0,0,1080,960);
        for(let j=0;j<60;j++){
          c.fillStyle=j%2?'#159782':'#d64c3d';
          c.fillRect((j*71+i*11)%960,j*14,96,120);
        }
      },i);
      const {data}=await cdp.send('Page.captureScreenshot',{format:'png',optimizeForSpeed:true});
      if(i>=2)ms.push(performance.now()-t);
      hash.update(data);
    }
    return {digest:hash.digest('hex'),ms};
  }finally{await page.close()}
}

export async function tunedBrowser(chromium,options,{probe=false}={}){
  if(!probe&&(process.env.AQIN_GPU||localRenderDefaults().gpu))
    return launchRenderBrowser(chromium,options);
  const first=await launchRenderBrowser(chromium,options,'auto');
  if(first.graphics.mode!=='gpu')return first;
  const identity=JSON.stringify([1,os.hostname(),os.platform(),os.arch(),os.release(),
    first.browser.version(),first.graphics.renderer]);
  const file=path.join(process.env.LOCALAPPDATA||path.join(os.homedir(),'.config'),'Aqin','benchmark.json');
  let saved;
  if(!probe)try{saved=JSON.parse(fs.readFileSync(file,'utf8'))}catch{}
  if(saved?.identity===identity&&['auto','off'].includes(saved.mode)){
    if(saved.mode==='auto')return first;
    await first.browser.close();
    return launchRenderBrowser(chromium,options,'off');
  }
  // Keep peak working set bounded by closing one renderer before opening the next.
  let gpu;
  try{gpu=await sample(first.browser)}catch{}finally{await first.browser.close()}
  const fallback=await launchRenderBrowser(chromium,options,'off');
  if(!gpu)return fallback;
  let cpu;
  try{cpu=await sample(fallback.browser)}catch{return fallback}
  const record={identity,cpu,gpu,mode:choice(cpu,gpu)};
  if(!probe){
    const tmp=file+'.'+randomUUID();
    try{
      fs.mkdirSync(path.dirname(file),{recursive:true});
      fs.writeFileSync(tmp,JSON.stringify(record),{flag:'wx'});
      fs.renameSync(tmp,file);
    }catch{try{fs.unlinkSync(tmp)}catch{}}
  }
  if(record.mode==='off')return {...fallback,benchmark:record};
  await fallback.browser.close();
  return {...await launchRenderBrowser(chromium,options,'auto'),benchmark:record};
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const run=await tunedBrowser(chromium,{executablePath:chrome(),headless:true,chromiumSandbox:true,
    args:['--force-color-profile=srgb','--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND']},
    {probe:true});
  try{console.log(JSON.stringify({graphics:run.graphics,benchmark:run.benchmark??null}))}
  finally{await run.browser.close()}
}
