// Browser checks against a generated two-shot fixture and the actual Canvas renderer.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {chromium} from 'playwright-core';
import {chrome} from '../../scripts/chrome.mjs';

const browser=await chromium.launch({executablePath:chrome(),headless:true});
try{
  const page=await browser.newPage();
  await page.goto(process.argv[2]);
  await page.waitForFunction(()=>document.querySelector('#film').readyState>=2);
  await page.locator('#list').selectOption({index:3});
  await page.locator('#full').click();
  await page.waitForFunction(()=>document.querySelector('#film').currentTime>.1);
  await page.locator('#memo').fill('review');
  const frame=await page.locator('#film').evaluate(v=>v.paused?Math.floor(v.currentTime*60+.0001):-1);
  assert.ok(frame>=0&&frame<90);
  const download=page.waitForEvent('download');
  await page.locator('#save').click();
  const {records}=JSON.parse(fs.readFileSync(await (await download).path()));
  const entry=records.find(r=>r.note==='review');
  assert.equal(entry.sceneId,'0');
  assert.equal(entry.frame,frame);
  await page.locator('#film').evaluate(v=>{v.currentTime=2.1});
  await page.waitForFunction(()=>document.querySelector('#list').selectedIndex===3);
  assert.equal(await page.locator('#memo').inputValue(),'');

  const canvas=await browser.newPage();
  const result=await canvas.evaluate(async source=>{
    const bank={};
    for(const [id,w,h] of [['tall',270,480],['wide',640,360]]){
      const cv=document.createElement('canvas');cv.width=w;cv.height=h;
      const ctx=cv.getContext('2d');
      ctx.fillStyle='#913738';ctx.fillRect(0,0,w,h);
      ctx.fillStyle='#00ff00';ctx.fillRect(0,0,w*.1,h);
      ctx.fillStyle='#0000ff';ctx.fillRect(w*.9,0,w*.1,h);
      bank[id]={src:cv.toDataURL()};
    }
    const output=[];
    for(const [kind,images] of [['product',[['wide',0],['wide',0]]],['proof',[['tall',0]]]]){
      const cfg={kind,images,duration:140};
      const url=URL.createObjectURL(new Blob(['const cfg='+JSON.stringify(cfg)+';\n'+source],{type:'text/javascript'}));
      const renderer=await import(url);
      const stage=document.createElement('div');
      renderer.mount(stage,bank);
      const ctx=stage.firstChild.getContext('2d');
      for(const f of [18,54,98]){
        async function draw(travel){
          await renderer.renderAt(f,{beat:54,travel,spread:100,a:'实物'},{outputFrame:f});
          return ctx.getImageData(0,0,1080,1920).data;
        }
        const before=await draw(0),after=await draw(100);
        let green=0,blue=0,diff=0;
        for(let j=0;j<before.length;j+=4){
          if(after[j+1]>210&&after[j]<25)green++;
          if(after[j+2]>210&&after[j]<25)blue++;
          if(before[j]!==after[j]||before[j+1]!==after[j+1])diff++;
        }
        output.push({kind,f,green,blue,diff});
      }
    }
    return output;
  },fs.readFileSync('aqin2/polish/cinema.mjs','utf8'));
  for(const row of result){
    assert.ok(row.green>1000&&row.blue>1000&&row.diff>1000,JSON.stringify(row));
  }
}finally{await browser.close()}
