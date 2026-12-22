import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {once} from 'node:events';
import {createInterface} from 'node:readline';
import {spawn,execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {chromium} from 'playwright-core';
import {chrome} from '../core/chrome.mjs';

const root=fileURLToPath(new URL('../../',import.meta.url));
const python=process.env.AQIN_PYTHON||path.join(root,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python');
const work=process.env.AQIN_TEST_OUTPUT||path.join(root,'aqin2/work/wp6');
let tmp;
const file=name=>path.join(tmp,name);
let workspace;
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const hash=p=>createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const cli=(args,input)=>execFileSync(python,['-X','utf8',...args],{cwd:root,encoding:'utf8',input,windowsHide:true});
let server,origin,token,page,browser;
const logs=[];
async function boot(){
  server=spawn(python,['-X','utf8','-m','aqin2.desktop','--workspace',workspace,'--serve'],
    {cwd:root,stdio:['pipe','pipe','inherit'],windowsHide:true});
  const lines=createInterface({input:server.stdout});
  const [line]=await once(lines,'line');
  ({origin,token}=JSON.parse(line));
  assert.match(origin,/^http:\/\/127\.0\.0\.1:\d+$/);
  page=await browser.newPage({viewport:{width:1440,height:940},acceptDownloads:true});
  page.setDefaultTimeout(24000);
  page.on('pageerror',e=>logs.push(e.message));
  page.on('console',m=>{if(m.type()==='error')console.log('browser:',m.text().slice(0,160))});
  page.on('response',async r=>{if(r.status()>=400&&r.url().includes('/api/'))console.log('api error',r.url(),await r.text().catch(()=>''))});
  await page.route(origin+'/',route=>route.continue({headers:{...route.request().headers(),authorization:'Bearer '+token}}));
  await page.goto(origin+'/');
  await loc('main h1').waitFor();
}
async function stop(){
  await page?.close();
  if(server&&server.exitCode===null){
    const done=once(server,'exit');server.stdin.end();await done;
  }
}
const loc=s=>page.locator(s);
const click=(a,id)=>loc('[data-act="'+a+'"]'+(id!=null?'[data-id="'+id+'"]':'')).first().click();
const fill=(k,v)=>loc('[name="'+k+'"]').first().fill(String(v));
const text=t=>page.getByText(t,{exact:false}).first().waitFor();
const shot=name=>page.screenshot({path:path.join(work,name+'.png')});
const waitFrame=()=>loc('#screen[data-frame] iframe').waitFor({timeout:40000});
const tab=name=>click('view',name);
const nav=name=>click('nav',name);
const response=async(action,fn,timeout=90000)=>{
  const promise=page.waitForResponse(r=>r.url().endsWith('/api/'+action),{timeout});
  await fn();
  const res=await promise,data=await res.json();assert.ok(res.ok(),JSON.stringify(data).slice(0,500));return data;
};
const change=async fn=>{
  const data=await response('edit',fn);
  await loc('#crumb').getByText(data.state.revisionId).waitFor();await waitFrame();return data;
};
const save=async(id,prop,value)=>change(async()=>{
  const b=loc('input[data-auto][data-id="'+id+'"][data-key="'+prop+'"]').first();
  await b.fill(String(value));await b.press('Enter');
});
const node=async id=>{await loc('[name=node]').selectOption(id)};
const track=(axis,which,v)=>change(async()=>{
  const b=loc('button[data-act=track][data-id="'+axis+'"]');
  await b.locator('..').locator('[name='+which+']').last().fill(String(v));await b.click();
});
const create=async(name,voice,labels,layout='portrait')=>{
  await fill('name',name);await loc('[name=voice]').setInputFiles(file(voice));
  if(voice==='speaker.mp4')await loc('[name=screen]').setInputFiles(file('screen.mp4'));
  await fill('transcript',name==='第一期'?'两类任务\n分开办理':'新任务到达\n逐项完成');
  await fill('labels',labels);await loc('[name=noMusic]').check();await loc('[name=layout]').selectOption(layout);
  const d=await response('create',()=>page.getByText('生成分镜',{exact:true}).click());
  await waitFrame();return d;
};
const ingest=async p=>{
  const result=await response('import',()=>loc('#import').setInputFiles(p));
  await loc('#library .grid').waitFor();return result;
};
const launchJob=async type=>{
  const {job}=await response(type,()=>click(type));
  if(type==='export'&&await loc('#screen').count())await nav('tasks');
  await loc('[data-job="'+job+'"]').waitFor();
  return job;
};
const finish=async job=>{
  await loc('[data-job="'+job+'"]:is([data-status=completed],[data-status=failed])').waitFor({timeout:180000});
  const el=loc('[data-job="'+job+'"]');
  assert.equal(await el.getAttribute('data-status'),'completed',await el.innerText());
};
const gateway=(folder,params)=>{
  try{return JSON.parse(cli(['-m','aqin2','--project',folder,'draft','patch','--json','-'],JSON.stringify(params)))}
  catch(e){return JSON.parse(e.stdout)}
};
const projectDir=name=>path.join(workspace,read(path.join(workspace,'workspace.json')).projects.find(x=>x.name===name).path);
const snapshot=(project,rid)=>read(path.join(project,'revisions',rid+'.json'));
const shots=[];
test('Template shelf | full playlist, isolated edits, seek across clips and switch formats', {timeout:150000},async()=>{
  tmp=fs.mkdtempSync(path.join(os.tmpdir(),'aqin-templates-'));
  workspace=file('workspace');
  try{
    browser=await chromium.launch({headless:true,executablePath:chrome(),chromiumSandbox:true});
    await boot();
    const styles=await response('search',()=>nav('motion'));
    await text('13 套模板');
    assert.equal(styles.reduce((sum,t)=>sum+t.size,0),75);
    const ids=await loc('#library .card').evaluateAll(cards=>cards.map(c=>c.dataset.package));
    assert.equal(ids.length,13);
    assert.equal(new Set(ids).size,13);
    const data=await response('design',()=>loc('[data-package="01-B"]').click());
    assert.equal(data.parts.length,2);
    await page.frameLocator('#demo').locator('#stage').waitFor();
    await fill('motion-title','新标题');
    await page.frameLocator('#demo').getByText('新标题',{exact:true}).first().waitFor({state:'attached'});
    await fill('motion-accent','#059669');
    await click('part',1);
    assert.equal(await loc('[name=motion-accent]').inputValue(),'#059669');
    await fill('motion-question','新问题');
    await page.frameLocator('#demo').getByText('新问题',{exact:true}).first().waitFor();
    await click('restoreColor');
    assert.equal(await loc('[name=motion-question]').inputValue(),'新问题');
    await click('part',0);
    assert.equal(await loc('[name=motion-title]').inputValue(),'新标题');
    await click('mode','all');
    await loc('[name=motionFrame]').fill(String(data.player.units[0].end-8));
    await click('playMotion');
    await loc('[data-act=part][data-id="1"][aria-current=true]').waitFor();
    await click('playMotion');
    assert.equal(await loc('[name=motion-question]').inputValue(),'新问题');
    await response('design',()=>click('switchFormat','landscape'));
    await text('1920 × 1080');
    assert.equal(await loc('[name=motion-question]').inputValue(),'新问题');
    await click('resetMotion');
    assert.notEqual(await loc('[name=motion-question]').inputValue(),'新问题');
    await click('returnTemplates');
    await text('13 套模板');
    await loc('[data-package="01-B"]').click();
    await loc('[name=motion-title]').waitFor();
    assert.equal(await loc('[name=motion-title]').inputValue(),'新标题');
    await click('returnTemplates');
    const wide=await response('search',()=>loc('[name=orientation]').selectOption('landscape'));
    assert.equal(wide.length,10);
    assert.equal(wide.reduce((n,t)=>n+t.size,0),47);
    assert.deepEqual(logs,[]);
  }finally{
    await stop();await browser?.close();
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});
test('Catalog motion | live parameters, direct editable reuse, explicit ZIP only', {timeout:150000}, async()=>{
  tmp=fs.mkdtempSync(path.join(os.tmpdir(),'aqin-motion-'));
  workspace=file('workspace');
  try{
    browser=await chromium.launch({headless:true,executablePath:chrome(),chromiumSandbox:true});
    await boot();
    await nav('motion');await text('13 套模板');
    await fill('query','#06-A');
    await response('search',()=>click('search'));
    await text('7 组动效');
    const d=await response('design',()=>click('detail',0));
    const u=d.player.units[0], prop=u.params[0];
    assert.equal(u.width,1080);
    assert.equal(await loc('#demo').getAttribute('sandbox'),'allow-scripts');
    const inside=page.frameLocator('#demo');
    await inside.locator('#stage').waitFor();
    const before=await loc('#demo').screenshot();
    await click('playMotion');
    await page.waitForFunction(t=>+document.querySelector('[name=motionFrame]').value>t+8,d.player.focus);
    await click('playMotion');
    assert.notDeepEqual(await loc('#demo').screenshot(),before);
    await fill('motion-'+prop.key,'阅读');
    assert.equal(await loc('[data-act=part]').count(),7);
    assert.equal(Number(await loc('[name=motionFrame]').getAttribute('max')),d.player.units.at(-1).end-1);
    await click('part',2);
    assert.equal(await loc('#motionFields section:visible').count(),1);
    assert.equal(Number(await loc('[name=motionFrame]').getAttribute('max')),d.player.units[2].frameCount-1);
    await click('part',0);
    assert.equal(await loc('[name=motion-'+prop.key+']').inputValue(),'阅读');
    await inside.locator('#stage').getByText('阅读',{exact:false}).first().waitFor({state:'attached'});
    assert.equal(fs.readdirSync(workspace,{recursive:true}).some(s=>/\.(zip|motion)$/.test(s)),false);
    await click('use');await fill('name','原版复用');
    await loc('[name=silentSample]').check();
    const made=await response('create',()=>page.getByText('生成分镜',{exact:true}).click());
    await waitFrame();
    const s=made.state.scenes[0];
    assert.equal(s.productionMode,'direct-reuse');
    assert.equal(s.nodes[0].props[prop.key],'阅读');
    assert.ok(s.endFrame>=u.frameCount);
    assert.equal(made.state.canvas.width,1080);
    const edited=await save('motion','props.'+prop.key,'回顾');
    assert.equal(edited.state.scenes[0].nodes[0].props[prop.key],'回顾');
    assert.equal(edited.state.revisionId,'rev-0002');
    const pack=await response('projectBoard',()=>click('projectBoard'));
    const exported=JSON.parse(cli(['-c',
      'import sys,zipfile;print(zipfile.ZipFile(sys.argv[1]).read("manifest.json").decode())',pack.path]));
    assert.equal(exported.units.length,1);
    assert.equal(exported.contentSlots.find(p=>p.key===prop.key).default,'回顾');
    assert.ok(!exported.files.some(x=>/\.(?:wav|mp4|mov)$/i.test(x.path)));
    assert.deepEqual(logs,[]);
  }finally{
    await stop();await browser?.close();
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});
test('07-B commerce | switch, edit items, create and edit a pinned module', {timeout:180000}, async()=>{
  tmp=fs.mkdtempSync(path.join(os.tmpdir(),'aqin-commerce-'));
  workspace=file('workspace');
  try{
    browser=await chromium.launch({headless:true,executablePath:chrome(),chromiumSandbox:true});
    await boot();await nav('motion');await text('13 套模板');
    await fill('query','#07-B');
    const found=await response('search',()=>click('search'));
    assert.equal(found.length,1);
    assert.equal(found[0].matches.filter(x=>x.level==='L3').length,11);
    const sheet=await response('design',()=>click('detail',0));
    assert.equal(sheet.parts.length,11);
    await page.frameLocator('#demo').locator('canvas').waitFor();
    for(let i=0;i<sheet.parts.length;i++)await click('part',i);
    await click('part',0);
    await fill('motion-heading','今日菜单');
    await fill('motion-items','水饺|16元、米粉|12元、豆花|5元');
    await click('part',1);assert.notEqual(await loc('[name=motion-heading]').inputValue(),'今日菜单');
    await click('part',0);assert.equal(await loc('[name=motion-heading]').inputValue(),'今日菜单');
    await click('use');await fill('name','餐单样片');
    assert.ok(await loc('[name=screen]').evaluate(el=>el.multiple));
    await loc('[name=silentSample]').check();
    const made=await response('create',()=>page.getByText('生成分镜',{exact:true}).click());
    await waitFrame();
    assert.equal(made.state.scenes[0].nodes[0].props.heading,'今日菜单');
    const after=await save('motion','props.items','苹果|2元');
    assert.equal(after.state.scenes[0].nodes[0].props.items,'苹果|2元');
    const board=await response('projectBoard',()=>click('projectBoard'));
    assert.ok(fs.existsSync(board.path));
    assert.deepEqual(logs,[]);
  }finally{
    await stop();await browser?.close();
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});
test('07-A brand house | native 3D preview and editable portrait project', {timeout:180000}, async()=>{
  tmp=fs.mkdtempSync(path.join(os.tmpdir(),'aqin-brandhouse-'));
  workspace=file('workspace');
  try {
    browser=await chromium.launch({headless:true,executablePath:chrome(),chromiumSandbox:true});
    await boot();await nav('motion');await text('13 套模板');
    await fill('query','#07-A');
    const results=await response('search',()=>click('search'));
    assert.equal(results.length,1);
    assert.equal(results[0].size,10);
    const design=await response('design',()=>click('detail',0));
    const i=design.player.units.findIndex(u=>u.id==='house-3');
    assert.equal(design.player.units[i].count,3);
    await click('part',i);
    await page.frameLocator('#demo').locator('canvas').waitFor();
    const before=await loc('#demo').screenshot();
    await fill('motion-brand','新栏目');
    await fill('motion-blue','#239671');
    assert.notDeepEqual(await loc('#demo').screenshot(),before);
    await click('part',0);
    assert.notEqual(await loc('[name=motion-brand]').inputValue(),'新栏目');
    await click('part',i);
    assert.equal(await loc('[name=motion-blue]').inputValue(),'#239671');
    await click('use');await fill('name','三柱示例');
    assert.equal(await loc('[name=screen]').count(),0);
    await loc('[name=silentSample]').check();
    const made=await response('create',()=>page.getByText('生成分镜',{exact:true}).click());
    await waitFrame();
    assert.equal(made.state.scenes[0].nodes[0].props.brand,'新栏目');
    assert.equal(made.state.scenes[0].nodes[0].props.blue,'#239671');
    const edited=await save('motion','props.headline','产品力');
    assert.equal(edited.state.scenes[0].nodes[0].props.headline,'产品力');
    assert.deepEqual(logs,[]);
  }finally{
    await stop();await browser?.close();
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});
test('01-B specimen board | offline guide and studio export', {timeout:180000}, async()=>{
  tmp=fs.mkdtempSync(path.join(os.tmpdir(),'aqin-board-'));
  workspace=file('workspace');
  try{
    browser=await chromium.launch({headless:true,executablePath:chrome(),chromiumSandbox:true});
    await boot();
    await nav('motion');await text('13 套模板');
    await fill('query','#01-B');
    await response('search',()=>loc('[name=orientation]').selectOption('landscape'));
    await click('detail',0);
    await loc('[data-act=part]').first().waitFor();
    const result=await response('board',()=>click('board','series'));
    const got=page.waitForEvent('download');
    await click('saveBoard');
    const download=await got;
    assert.equal(download.suggestedFilename(),result.filename);
    assert.equal(hash(await download.path()),hash(result.path));
    const out=file('unpacked');
    cli(['-c',`from aqin2.packages import unpack
from pathlib import Path
import sys
m,files,_=unpack(sys.argv[1])
assert len(m["units"])==2 and len(m["assets"])==6 and len(m["demos"])==3
assert m["canvas"]=={"width":1920,"height":1080}
for name,data in files.items():
    p=Path(sys.argv[2])/name
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(data)`,result.path,out]);
    const offline=await browser.newPage({offline:true,viewport:{width:1440,height:1000}});
    const errors=[];
    offline.on('pageerror',e=>errors.push(e.message));
    offline.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
    await offline.goto(pathToFileURL(path.join(out,'preview.html')).href);
    await offline.waitForFunction(()=>document.querySelectorAll('.demo[data-ready=true]').length===3);
    const sequence=offline.frameLocator('#demo-sequence iframe');
    await offline.locator('[data-preset]').nth(1).click();
    await sequence.getByText('记住什么',{exact:true}).waitFor();
    await offline.locator('[data-key=title]').fill('新的标题');
    await sequence.getByText('新的标题',{exact:true}).waitFor();
    await offline.frameLocator('#demo-clip-1 iframe').getByText('新的标题',{exact:true}).waitFor();
    await offline.locator('#frames button').nth(4).click();
    await sequence.locator('.motion-dot').waitFor();
    await offline.locator('#allPause').click();
    await offline.waitForFunction(()=>+document.querySelector('#demo-sequence .seek').value>25);
    await offline.locator('#allPause').click();
    await offline.locator('[data-tab=source]').click();
    assert.match(await offline.locator('#source-view').innerText(),/motion-board/);
    await offline.locator('[data-tab=board]').click();
    await offline.setViewportSize({width:390,height:844});
    assert.ok(await offline.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.deepEqual(errors,[]);
    await offline.close();
    await click('close');
    await click('returnTemplates');
    const imported=await ingest(result.path);
    assert.equal(imported.card.capability.level,'L2');
    assert.equal(imported.card.capability.durationFrames,1970);
    assert.equal((await ingest(result.path)).status,'duplicate');
    const reopened=await response('design',()=>click('detail',0));
    assert.equal(reopened.ref.importSha256,imported.card.contentSha256);
    await page.frameLocator('#demo').locator('#stage').waitFor();
    assert.deepEqual(logs,[]);
  }finally{
    await stop();await browser?.close();
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});
test('Aqin desktop | five real workflows', {timeout:900000},async()=>{
  tmp=fs.mkdtempSync(path.join(os.tmpdir(),'aqin-ui-'));
  workspace=file('workspace');
  fs.mkdirSync(work,{recursive:true});
  try{
    cli(['-m','aqin2.tests.desktop_fixture',tmp]);
    browser=await chromium.launch({headless:true,executablePath:chrome(),chromiumSandbox:true});
    await boot();
    const token1=token;
    for(const url of ['/','/events','/api/grant','/api/accept','/api/export']){
      const method=url.startsWith('/api/')?'POST':'GET';
      for(const headers of [{},{authorization:'Bearer '+token,origin:'https://untrusted.invalid'}]){
        assert.equal((await fetch(origin+url,{method,headers})).status,403);
      }
    }
    await shot('01-home');
    await click('new');
    let a=await create('第一期','speaker.mp4','客服，库存');
    const p1=a.path;
    assert.equal(a.state.leadingSilenceFrames,120);
    await node('record');a=await save('record','trimStartFrame',17);
    await click('cut');a=await change(()=>click('applyCut'));
    assert.equal(a.state.canvas.durationFrames,120);
    assert.equal(a.state.scenes[0].anchors[0].sourceFrame,120);
    assert.equal(a.state.scenes[0].nodes.find(n=>n.nodeId==='record').trimStartFrame,17);
    assert.equal(a.state.scenes[0].nodes.find(n=>n.nodeId==='presenter').assetId,'voice');
    const before=a.state;
    a=await save('subtitle','text','两类工作');
    assert.deepEqual(a.state.editMap,before.editMap);
    assert.equal(hash(path.join(p1,before.editMap.source.path)),hash(file('speaker.mp4')));
    await shot('02-editor');
    await finish(await launchJob('export'));
    await text('查看成片');
    const firstVideo=path.join(p1,'exports',fs.readdirSync(path.join(p1,'exports')).find(x=>x.startsWith(a.info.headRevision+'-')));
    cli(['-c',"from aqin2.audio import pcm;import sys;assert pcm(sys.argv[1])[120*3200:]==pcm(sys.argv[2])",
        file('speaker.mp4'),path.join(firstVideo,'audio/voice.wav')]);
    await nav('home');await click('open',a.info.projectId);await waitFrame();
    assert.equal(await loc('[name=field-text-subtitle]').first().inputValue(),'两类工作');
    console.log('01 PASS',a.info.headRevision,'original bytes & source clock, -120 frames, reopen and delivery');
    await nav('motion');await text('13 套模板');
    assert.equal(await loc('#library .card').count(),13);
    assert.equal(new Set(await loc('#library .card').evaluateAll(items=>items.map(e=>e.dataset.package))).size,13);
    for(const name of ['trio.motion','motion.md.zip','broken.zip']){
      const r=await ingest(file(name));
      assert.equal(r.status,'imported');assert.equal(r.card.capability.level,name==='trio.motion'?'L2':'L1');
      fs.copyFileSync(file(name),file('renamed.zip'));
      assert.equal((await ingest(file('renamed.zip'))).status,'duplicate');
    }
    assert.equal((await ingest(file('bad.motion'))).status,'quarantined');
    await fill('query','#01-B');await response('search',()=>click('search'));await text('1 套模板');
    assert.equal(await loc('#library .card').count(),1);await text('2 组动效');
    await fill('query','任务太多，分工后变得有序');await response('search',()=>click('search'));
    await loc('#library .card').first().waitFor();
    await shot('03-library');
    await fill('query','三角色');await response('search',()=>click('search'));
    await loc('#library .card').filter({hasText:'三角色'}).click();
    await loc('#demo[src]').waitFor();
    await fill('demoProp0','2');await response('demo',()=>click('demo'));
    await click('use');
    const adapted=await create('两路改编','next.wav','物流，售后','landscape');
    assert.equal(adapted.state.scenes[0].nodes.find(n=>n.nodeId==='lanes').children.length,2);
    await tab('分镜');await change(()=>click('lock','brand'));
    const vertical=await change(()=>click('layout'));
    assert.equal(vertical.state.canvas.layout,'portrait');
    assert.equal(vertical.state.artDirection.brandPalette.primary,'#385AC2');
    console.log('02 PASS archives, 403, 13 series, 75 units, reference 3→2, layout and brand lock');
    await nav('home');await click('open',a.info.projectId);await waitFrame();await tab('分镜');
    const extraction=await response('extract',()=>click('extract'));
    assert.equal(extraction.replacements.length,2);
    const pkg=path.join(p1,'exports',extraction.filename);
    assert.ok(fs.existsSync(pkg));
    cli(['-c',"import zipfile,sys;z=zipfile.ZipFile(sys.argv[1]);assert not any(n.startswith('assets/') for n in z.namelist());assert all('客服'.encode() not in z.read(n) and '库存'.encode() not in z.read(n) for n in z.namelist())",pkg]);
    await click('close');await nav('motion');await loc('#library .grid').waitFor();
    const fresh=await ingest(pkg);
    assert.equal(fresh.card.capability.units['native-dispatch'].level,'L3');
    await loc('#library .card').filter({hasText:'任务分流'}).first().click();
    await loc('#demo[src]').waitFor();
    await click('use');
    let b=await create('第二期','next.wav','采购，生产，质检');
    const p2=b.path;
    assert.equal(b.state.scenes[0].nodes.find(n=>n.nodeId==='lanes').children.length,3);
    assert.doesNotMatch(JSON.stringify(b.state),/客服|库存|两类工作/);
    await node('signal');b=await save('signal','props.offset',2);
    await node('lane-0');b=await track('x','kf',46);
    assert.equal(b.events[0].outputFrame,46);
    await tab('时间轴');await fill('boundary',64);
    await response('propose',()=>click('boundary'));b=await response('commit',()=>click('commitEdit'));await waitFrame();
    assert.equal(b.state.scenes[1].startFrame,64);
    await loc('#seek').fill('46');await loc('#screen[data-frame="46"]:not(.loading)').waitFor();
    await click('node','lane-0');
    await shot('04-components');
    console.log('03 PASS extraction private audio stripped, L3 proof 2→3, keyframe and sound at 46, boundary 64');
    await tab('分镜');
    b=await change(()=>click('lock','heading'));
    b=await change(()=>click('lock','subtitle'));
    await response('grant',()=>click('grant'));await text('授权已生效');
    const proposal=(sid,nid,value)=>({baseRevisionId:b.state.revisionId,targetSceneIds:[sid],operations:[{op:'set',sceneId:sid,nodeId:nid,prop:'text',value}]});
    assert.equal(gateway(p2,proposal('s2','lane-0','越界')).error.code,'out-of-scope');
    assert.equal(gateway(p2,proposal('s1','heading','改标题')).error.code,'locked');
    const late=proposal('s1','lane-0','助手值');
    await node('lane-0');const human=await save('lane-0','text','人工值');
    const draft=gateway(p2,late);
    assert.ok(draft.data.stale);
    await nav('tasks');await text('scene-conflict');await text('人工值');await text('助手值');
    assert.ok(await loc('[data-act=accept]').isDisabled());
    await shot('05-conflict');
    await response('discard',()=>click('discard'));
    await text('当前没有待处理的助手草稿');
    await nav('edit');await waitFrame();
    const undo=await response('undo',()=>click('undo'));await waitFrame();
    assert.ok(!JSON.stringify(undo.state).includes('人工值'));
    const redo=await response('redo',()=>click('redo'));await waitFrame();
    assert.ok(JSON.stringify(redo.state).includes('人工值'));
    await click('history',b.info.projectId);
    if(!await loc('[data-act=restore][data-id="'+human.state.revisionId+'"]').isVisible())await loc('#ordinary summary').click();
    b=await response('restore',()=>click('restore',human.state.revisionId));await waitFrame();
    assert.notEqual(b.state.revisionId,human.state.revisionId);
    console.log('04 PASS scope, locks, stale manual priority, discard, undo/redo/restore',b.state.revisionId);
    await node('lane-0');b=await track('y','kv',405);
    const audit=await launchJob('audit');await finish(audit);
    const issue=loc('[data-act=issue]').filter({hasText:'occlusion'}).first();
    const at=Number((await issue.innerText()).match(/第 (\d+)/)[1]);
    await issue.click();await waitFrame();
    assert.equal(await loc('[name=frame]').inputValue(),String(at));
    await loc('.danger[data-id="lane-0"]').waitFor();
    await loc('.hit.locked[data-id="subtitle"]').waitFor();
    await shot('06-issue');
    b=await track('y','kv',0);
    const v1=b.state.revisionId;
    const j1=await launchJob('export');await nav('edit');await waitFrame();
    await node('lane-1');b=await save('lane-1','text','第二版');
    assert.notEqual(v1,b.state.revisionId);
    await nav('tasks');await finish(j1);
    const j2=await launchJob('export');await finish(j2);
    await loc('[data-act=film]').nth(1).waitFor();
    await shot('07-deliveries');
    await click('film');await page.waitForFunction(()=>document.querySelector('#movie')?.readyState>=2);
    await loc('#movie').evaluate(v=>v.play());await page.waitForFunction(()=>document.querySelector('#movie').currentTime>0);
    await fill('notes','自动化退回测试，仅播放片段，待人工连续看听');
    await response('owner-review',()=>click('return'));await text('退回修改');
    for(const id of [v1,b.state.revisionId]){
      const dir=fs.readdirSync(path.join(p2,'exports')).find(x=>x.startsWith(id+'-'));
      const rec=read(path.join(p2,'exports',dir,'delivery-receipt.json'));
      assert.equal(rec.revisionId,id);assert.equal(rec.verification.status,'verified');
      assert.equal(rec.verification.output_sha256,hash(path.join(p2,'exports',dir,'video.mp4')));
      assert.equal(rec.audio.sounds[0].outputFrame,46);
      shots.push({revision:id,output:rec.verification.output_sha256,audio:rec.audio.metrics});
      await click('snapshot',id);await waitFrame();await text(id);
      await nav('tasks');await loc('[data-act=film]').nth(1).waitFor();
    }
    const asset=path.join(p2,b.state.editMap.source.path);
    fs.renameSync(asset,file('moved.wav'));
    await stop();
    const moved=file('relocated');fs.renameSync(workspace,moved);workspace=moved;
    await boot();assert.notEqual(token1,token);
    await click('open',b.info.projectId);await text('重新关联素材');await text(hash(file('moved.wav')));
    await loc('#relink0').setInputFiles(file('moved.wav'));
    await response('relink',()=>click('relink','0'));await waitFrame();
    assert.equal(hash(path.join(projectDir('第二期'),b.state.editMap.source.path)),hash(file('moved.wav')));
    await nav('tasks');await loc('[data-act=film]').nth(1).waitFor();
    await click('receipt');await text('aqin-delivery/2.0');
    console.log('05 PASS occlusion frame',at,'two verified outputs and project relocation',shots);
    assert.deepEqual(logs,[]);
    fs.writeFileSync(path.join(work,'evidence.json'),JSON.stringify({shots,occlusionFrame:at},null,2));
  }catch(e){
    if(page&&!page.isClosed()){await shot('failure');console.error((await loc('body').innerText()).slice(-1000),logs)}
    throw e;
  }finally{
    await stop();await browser?.close();
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});

test('Owner review | five-second composition, seams, lock, budgets and jobs', {timeout:600000},async()=>{
  tmp=fs.mkdtempSync(path.join(os.tmpdir(),'aqin-review-'));
  workspace=file('workspace');
  fs.mkdirSync(work,{recursive:true});
  try{
    cli(['-m','aqin2.tests.desktop_fixture',tmp]);
    browser=await chromium.launch({headless:true,executablePath:chrome(),chromiumSandbox:true});
    await boot();
    assert.equal(await page.locator('[data-act=legacy]').count(),0);
    assert.deepEqual(fs.readdirSync(file('v1')),['index.html']);
    await click('new');let data=await create('动作选段','long.wav','甲，乙');
    await nav('motion');await text('13 套模板');
    await fill('query','#02-B');await response('search',()=>click('search'));
    await loc('#library .card').first().click();
    await loc('#demo[src]').waitFor();
    data=await change(()=>click('style'));
    assert.equal(data.state.designRefs[0].packageId,'02-B');
    await node('lane-0');await page.getByText('借用五秒动作',{exact:true}).click();
    data=await change(()=>click('borrow'));
    assert.deepEqual(data.state.scenes[0].actionDependencies.sourceRange,[0,300]);
    await loc('#dependencies').waitFor();
    await shot('08-five-seconds');
    const seam=await response('preview',()=>click('seam'),210000);
    assert.equal(seam.end,450);
    await page.waitForFunction(()=>['before','after'].every(k=>document.getElementById(k)?.readyState>=2),null,{timeout:45000});
    await page.evaluate(async()=>{for(const v of document.querySelectorAll('video')){await v.play();v.pause()}});
    await shot('09-seam');await click('close');
    await tab('分镜');data=await change(()=>click('lock','subtitle'));
    await response('grant',()=>click('grant'));await text('授权已生效');
    await nav('tasks');await click('budget');
    await fill('total',10);await fill('single',6);await response('budget',()=>click('limit'));
    const admission=JSON.parse(cli(['-c',[
      'import sys,json',
      'from aqin2.gateway import Engine',
      'from aqin2.jobs import JobCenter,Step',
      'e=Engine(sys.argv[1]);p=e.project;result={}',
      'with JobCenter(p) as q:',
      ' try: q.submit([Step("too much",None,7,lambda key:False)])',
      ' except ValueError as err: result["blocked"]=str(err)',
      ' def delayed(key,done):',
      '  records[key]=("settled",4)',
      '  raise TimeoutError("response timed out")',
      ' records={}',
      ' jid=q.submit([Step("provider",delayed,6,lambda k:records.get(k,False))],metadata=dict(kind="provider",revisionId=p.info["headRevision"]))',
      ' result["failed"]=q.wait(jid)["status"]',
      ' result["actual"]=q.wait(q.retry(jid))["actual"]',
      ' result["requests"]=len(records)',
      ' result["locked"]=e.try_repair("move-caption",budget=10,estimatedCost=1,baseRevisionId=p.info["headRevision"],targetSceneIds=["s1"],operations=[dict(op="set",sceneId="s1",nodeId="subtitle",prop="y",value=42)])["reason"]',
      'print(json.dumps(result))'
    ].join('\n'),data.path]));
    assert.deepEqual(admission,{blocked:'budget-limit',failed:'failed',actual:4,requests:1,locked:'locked'});
    await text('实际 4 / 10');
    const first=await launchJob('audit');
    const queued=await launchJob('audit');
    await response('cancel',()=>click('cancel',queued));
    await loc('[data-job="'+queued+'"][data-status=cancelled]').waitFor();
    await response('retry',()=>click('retry',queued));
    await finish(first);await finish(queued);
    await text('技术检查通过');
    const proposal={baseRevisionId:data.state.revisionId,targetSceneIds:['s1'],
      operations:[{op:'set',sceneId:'s1',nodeId:'heading',prop:'text',value:'分开处理'}]};
    const answer=gateway(data.path,proposal);
    await loc('[data-draft="'+answer.data.draftId+'"]').waitFor();
    const accepted=await response('accept',()=>click('accept',answer.data.draftId),140000);
    assert.equal(accepted.state.scenes[0].nodes[0].text,'分开处理');
    assert.deepEqual(logs,[]);
    console.log('PASS external files untouched, five seconds + #02-B, playable seams, cost reconciliation, cancel/retry, lock circuit, draft acceptance');
  }catch(e){
    if(page&&!page.isClosed()){await shot('review-failure');console.error((await loc('body').innerText()).slice(-1000),logs)}
    throw e;
  }finally{
    await stop();await browser?.close();
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});

test('Live Stage | cut voice, revision separation, playback and seek without offline rendering', {timeout:180000},async()=>{
  tmp=fs.mkdtempSync(path.join(os.tmpdir(),'aqin-live-'));
  workspace=file('workspace');
  try{
    cli(['-m','aqin2.tests.desktop_fixture',tmp]);
    browser=await chromium.launch({headless:true,executablePath:chrome(),chromiumSandbox:true});
    await boot();
    const requests=[];
    page.on('request',r=>requests.push(new URL(r.url()).pathname));
    await click('new');
    const original=await create('第一期','speaker.mp4','客服，库存');
    const folder=path.join(original.path,'exports','rev-0001-test');
    fs.mkdirSync(folder);
    const receipt=path.join(folder,'delivery-receipt.json');
    fs.writeFileSync(receipt,JSON.stringify({revisionId:'rev-0001',revisionSha256:'sample',
      verification:{status:'verified'},humanReview:'pending'}));
    const prior=hash(receipt);
    await click('cut');
    const edited=await change(()=>click('applyCut'));
    assert.equal(edited.state.editMap.kept[0].sourceStartFrame,120);
    await loc('#screen[data-warm=true]').waitFor({timeout:60000});
    assert.equal(await loc('#screen iframe').getAttribute('sandbox'),'allow-scripts');
    assert.match(await loc('#exportStatus').innerText(),/已导出 rev-0001.*当前 rev-0002 未导出/);
    assert.equal(await loc('#timeline [data-act=film]').count(),0);
    const seekBar=await loc('#seek').elementHandle();
    await click('playLive');
    await page.waitForFunction(()=>+document.querySelector('#screen').dataset.frame>=64);
    await click('playLive');
    assert.ok(await seekBar.evaluate(el=>el.isConnected));
    await click('playMaster');
    await loc('#screen[data-master-digest]').waitFor({timeout:60000});
    assert.match(await loc('#screen').getAttribute('data-master-digest'),/^[0-9a-f]{64}$/);
    // The master also advances the clock. Finish playback before the existing seek/restore test.
    await page.waitForFunction(()=>document.querySelector('[data-act=playLive]').textContent!=='暂停');
    await seekBar.evaluate(el=>{
      for(let n=0;n<20;n++){
        el.value=(n*31)%120;
        el.dispatchEvent(new Event('input',{bubbles:true}));
      }
      el.dispatchEvent(new Event('change',{bubbles:true}));
    });
    await loc('#screen[data-frame="109"][data-quality="clear"]').waitFor();
    assert.equal(await loc('[name=frame]').inputValue(),'109');
    const stage=page.frameLocator('#screen iframe');
    assert.equal(await stage.locator('section:not([hidden]) [data-slot=subtitle]').textContent(),'分开办理');
    await loc('#crumb').getByRole('button',{name:'返回项目中心'}).click();
    await loc('#projects').getByText('第一期',{exact:true}).waitFor();
    assert.equal(await loc('#screen').count(),0);
    assert.equal(await loc('#crumb').innerText(),'项目中心');
    await nav('edit');
    await loc('#screen[data-frame="109"] iframe').waitFor();
    assert.match(await loc('#crumb').innerText(),/rev-0002/);
    await loc('[name=frame]').focus();
    await page.keyboard.press(',');
    assert.equal(await loc('#screen').getAttribute('data-frame'),'109');
    await loc('[name=frame]').blur();
    await node('lane-0');
    const moved=await change(async()=>{
      for(let i=0;i<4;i++)await page.keyboard.press('Shift+ArrowDown');
    });
    assert.equal(moved.state.revisionId,'rev-0003');
    const lane=state=>state.scenes[1].nodes.find(n=>n.nodeId==='lanes').children[0];
    assert.equal(lane(moved.state).transformOverride.dy,40);
    assert.deepEqual(lane(moved.state).tracks,lane(edited.state).tracks);
    const top=async()=>{
      // The clear frame replaces the proxy hit targets. Measure after that swap.
      await loc('#screen[data-frame="109"][data-quality="clear"]').waitFor();
      return (await loc('.hit[data-id="lane-0"]').first().boundingBox()).y;
    };
    const y=await top();
    const reset=await change(()=>click('resetTransform'));
    assert.equal(lane(reset.state).transformOverride,undefined);
    const screen=await loc('#screen').boundingBox();
    assert.ok(Math.abs((y-await top())*640/screen.height-40)<1);
    const hit=await loc('.hit[data-id="lane-0"]').first().boundingBox();
    const x=hit.x+hit.width/2;
    await page.mouse.move(x,hit.y+20);
    await page.mouse.down();
    await page.mouse.move(x,hit.y+40,{steps:4});
    await page.keyboard.press('Escape');
    await page.mouse.up();
    assert.equal(requests.filter(x=>x==='/api/edit').length,3);
    const dragged=await change(async()=>{
      await page.mouse.move(x,hit.y+20);
      await page.mouse.down();
      await page.mouse.move(x,hit.y+20+screen.height/16,{steps:5});
      await page.mouse.up();
    });
    assert.ok(Math.abs(lane(dragged.state).transformOverride.dy-40)<=1);
    assert.equal(dragged.state.revisionId,'rev-0005');
    const undone=await response('undo',()=>page.keyboard.press('Control+z'));
    assert.equal(lane(undone.state).transformOverride,undefined);
    await waitFrame();
    await node('subtitle');
    await loc('#inspector input[data-key="text"]').fill('保存后返回');
    const saved=await response('edit',()=>loc('#crumb [data-id="home"]').click());
    await loc('#projects').waitFor();
    const reopened=await response('open',()=>click('open'));
    assert.equal(reopened.state.revisionId,saved.state.revisionId);
    assert.equal(reopened.state.scenes[1].nodes.find(n=>n.nodeId==='subtitle').text,'保存后返回');
    assert.equal(hash(receipt),prior);
    assert.ok(!requests.some(u=>['/api/frame','/api/preview','/api/export'].includes(u)));
    assert.deepEqual(logs,[]);
  }finally{
    await stop();await browser?.close();
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});

test('Precision studio | v2 upgrade, keyed movement, styling, replacement, reopen and verified export', {timeout:900000},async()=>{
  tmp=fs.mkdtempSync(path.join(os.tmpdir(),'aqin-precision-'));
  workspace=file('workspace');
  const savePreview=async(fn)=>{
    const preview=await response('propose',fn);
    if(preview.pictures.length)assert.equal(preview.pictures.length,2);
    const result=await response('commit',()=>click('commitEdit'));
    await waitFrame();return result;
  };
  try{
    cli(['-m','aqin2.tests.precision_fixture',workspace,'landscape']);
    browser=await chromium.launch({headless:true,executablePath:chrome(),chromiumSandbox:true});
    await boot();
    const initial=await response('open',()=>click('open'));await waitFrame();
    const frozen=initial.state.scenes[0].nodes[0].component;
    const width=()=>loc('#tracks').evaluate(el=>el.clientWidth);
    const before=await width();
    await loc('.scaleTimeline').selectOption('4');
    assert.ok(await width()>before);
    await loc('.scaleTimeline').selectOption('1');
    const guard=loc('.trackLock[data-lane="sub"]');
    await guard.click();
    assert.equal(await guard.getAttribute('aria-pressed'),'true');
    await guard.click();
    assert.equal(await loc('canvas[data-wave]').count(),3);
    await node('polish');
    let data=await savePreview(()=>click('upgrade'));
    assert.notEqual(data.state.scenes[0].nodes[0].component,frozen);
    await tab('画布');
    await loc('.objectRow [data-sub=left]').click();
    const locked=await change(()=>click('lock','polish'));
    assert.equal(locked.state.locks[0].subObjectId,'left');
    await loc('.objectRow [data-sub=right]').click();
    await loc('#zoom').selectOption('0.5');await loc('#zoom').blur();
    data=await change(async()=>{for(let i=0;i<4;i++)await page.keyboard.press('Shift+ArrowDown')});
    assert.equal(data.state.scenes[0].nodes[0].subObjectOverrides.right.transformOverride.dy,40);
    assert.equal(data.state.revisionId,'rev-0004');
    await node('subtitle-0');
    await click('captionStyle');
    await loc('[name=scope]').selectOption('all');
    await loc('[name=styleFont]').selectOption('AqinMono');
    await fill('captionColor','#FFD544');await fill('word','核对');
    await loc('[name=use-background]').check();
    await loc('[name=align]').selectOption('left');
    data=await savePreview(()=>click('applyStyle'));
    assert.equal(data.state.artDirection.subtitleStyle.color,'#FFD544');
    await click('addOverlay');
    await loc('#newVisual').setInputFiles(path.join(workspace,'demo.mp4'));
    await fill('endAt',36);
    data=await savePreview(()=>click('insertOverlay'));
    const clip=data.state.scenes[0].nodes.find(n=>n.overlay);
    assert.ok(data.state.assets[clip.assetId].reviewEvidence);
    await loc('.clip.cue').first().click();await fill('fire',108);await loc('[name=fade]').check();
    data=await savePreview(()=>click('saveEvent'));
    assert.equal(data.events[0].outputFrame,108);
    await stop();await boot();
    const reopened=await response('open',()=>click('open'));await waitFrame();
    assert.deepEqual(reopened.state,data.state);
    await shot('precision-landscape');
    const job=await launchJob('export');
    await loc('[data-job="'+job+'"]:is([data-status=completed],[data-status=failed])').waitFor({timeout:480000});
    await finish(job);
    assert.deepEqual(logs,[]);
    const dir=path.join(data.path,'exports'),out=fs.readdirSync(dir).find(name=>name.startsWith(data.state.revisionId));
    const receipt=read(path.join(dir,out,'delivery-receipt.json'));
    assert.equal(receipt.verification.status,'verified');
    assert.ok(receipt.audio.metrics.truePeakDb<=-1.2);
    console.log('Precision receipt',path.join(dir,out),JSON.stringify(receipt.audio.stemRms));
  }finally{await stop();await browser?.close()}
});
