import {test,before,after} from 'node:test';
import assert from 'node:assert/strict';
import {timeMap,sourceAt,outputAt,eventsAt} from '../time.mjs';
import {launch,audit} from '../audit.mjs';
import {dispatch} from '../dispatch.mjs';

let browser;
before(async()=>{browser=await launch()});
after(async()=>{await browser.close()});
function make(scene=dispatch()){
  return {revisionId:'rev-0003',canvas:{width:360,height:640,fps:60,durationFrames:scene.endFrame},scenes:[scene]};
}

test('landed uses the last playable frame and rejects the exclusive end',()=>{
  const p=make(dispatch({duration:60}));
  p.soundEvents=[{boundSceneId:'dispatch',boundTrackAnchor:'lane-0.landed'}];
  const n=p.scenes[0].nodes.find(n=>n.nodeId==='lanes').children[0];
  n.tracks.x[1].frame=59;
  delete p.scenes[0].protectedMotionWindows;
  delete p.scenes[0].elasticHoldWindows;
  assert.equal(eventsAt(p)[0].outputFrame,59);
  n.tracks.x[1].frame=60;
  assert.throws(()=>eventsAt(p),/invalid-keyframe/);
});

test('only holds stretch, collapsed holds do not slow down actions',()=>{
  const knots=timeMap(dispatch({duration:180}));
  assert.equal(sourceAt(knots,24),24);
  assert.equal(outputAt(knots,42),42);
  assert.equal(sourceAt(knots,180),120);
  assert.throws(()=>timeMap(dispatch({duration:41})),/insufficient-action-duration/);
  assert.equal(sourceAt(timeMap(dispatch({duration:42})),41),41);
  assert.throws(()=>timeMap({...dispatch(),elasticHoldWindows:[]}),/no-elastic-hold/);
});

test('empty library, two layers, seek vs independent reload with real screenshots',async()=>{
  const report=await audit(browser,make());
  assert.deepEqual(report.issues,[]);
  assert.equal(report.geometryFrames,120);
  assert.ok(['客服','库存','示意','真人待补'].every(s=>report.labels.includes(s)));
  const frames=report.comparisons.map(x=>x.frame);
  assert.ok([0,21,41,42,43,81,119].every(f=>frames.includes(f)));
  assert.notDeepEqual(frames,frames.toSorted((a,b)=>a-b));
  assert.ok(report.comparisons.every(x=>!x.changedPixels&&!x.pixelsOverOne));
  console.log('seek frames',frames,'changedPixels=0 pixelsOverOne=0');
});

test('video with deterministic frames uses img, and geometry stays stage-relative',async()=>{
  const p=make();
  const n=p.scenes[0].nodes.find(n=>n.type==='media-frame');
  n.assetId='video';n.isSchematic=false;
  p.assets={video:{video:true,frames:Array(120).fill('/tile.svg')}};
  p.scenes[0].nodes.push({type:'component',nodeId:'probe',component:'probe.mjs',
    semanticRole:'foreground-card',props:{},x:125,y:548,width:64,height:30});
  const files=new Map([['tile.svg','<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"/>'],
    ['probe.mjs',`export const meta={componentId:'probe',version:'1',editablePropsSchema:{}};
      export function mount(){document.querySelector('#stage').style.margin='24px 14px'}
      export function renderAt(){if(document.querySelector('video')||!document.querySelector('img'))throw Error('native-video')}
      export function getSemanticBounds(){return [{id:'probe-box',semanticRole:'foreground-card',box:{left:0,top:0,width:64,height:30}}]}`]]);
  const report=await audit(browser,p,{files});
  const hit=report.issues.find(x=>x.targetId==='subtitle'&&x.nodeId==='probe-box');
  assert.equal(hit.box.left,125);
  assert.equal(hit.targetBox.left,120);
  assert.ok(!report.issues.some(x=>x.kind==='outside-stage'));
});

test('one-frame card occlusion, canvas face overlap, clipping and background exemption',async()=>{
  const p=make();
  const nodes=p.scenes[0].nodes;
  nodes.push({nodeId:'bad-card',type:'card',semanticRole:'foreground-card',fill:'#E9AABA',
    x:70,y:535,width:240,height:50,inFrame:33,outFrame:34});
  nodes.push({nodeId:'decor',type:'connector',semanticRole:'background-decor',x:40,y:540,width:180,height:6});
  nodes.push({nodeId:'clipper',type:'group',semanticRole:'background-decor',clip:true,x:12,y:334,width:45,height:30,
    children:[{nodeId:'cut',type:'text',semanticRole:'foreground-text',x:0,y:0,width:160,height:25,text:'文字超出父容器'}]});
  Object.assign(nodes.find(x=>x.nodeId==='presenter'),{x:19,y:145,width:26,height:50});
  const {issues}=await audit(browser,p);
  const hit=issues.filter(x=>x.nodeId==='bad-card'&&x.kind==='occlusion');
  assert.equal(hit.length,1);
  assert.deepEqual([hit[0].revisionId,hit[0].sceneId,hit[0].nodeId,hit[0].frame,hit[0].targetId],
    ['rev-0003','dispatch','bad-card',33,'subtitle']);
  console.log(hit[0]);
  assert.ok(issues.some(x=>x.nodeId==='signal-0'&&x.targetRole==='presenter-face'));
  assert.ok(issues.some(x=>x.nodeId==='cut'&&x.kind==='text-intersects-clipping-container'));
  assert.ok(!issues.some(x=>x.nodeId==='decor'));
});

test('Layer B rejects undisclosed props, timers, randomness and missing schematic label',async()=>{
  const p=make();
  const component=p.scenes[0].nodes.find(n=>n.type==='component');
  component.props.hidden=true;
  await assert.rejects(audit(browser,p),/undeclared-prop/);
  delete component.props.hidden;
  component.component='other.mjs';
  for (const script of ['Math.random()', 'setInterval(()=>{},10)']) {
    const files=new Map([['other.mjs',script]]);
    await assert.rejects(audit(browser,p,{files}),/blocked:/);
  }
  component.component='signal.mjs';
  p.scenes[0].nodes.find(n=>n.type==='media-frame').isSchematic=false;
  await assert.rejects(audit(browser,p),/evidence-required/);
});

test('external demo cannot reach http, https, file, ws or wss even when it catches errors',async()=>{
  const files=new Map([['preview.html','<script>'+
    "for(const u of ['http://example.invalid','https://example.invalid','file:///etc/passwd'])try{fetch(u)}catch{}"+
    "for(const u of ['ws://example.invalid','wss://example.invalid'])try{new WebSocket(u)}catch{}"+
    'window.renderAt=f=>{document.body.textContent=String(f)}</script><img src="https://example.invalid/remote">']]);
  const p=make(dispatch({duration:50}));
  const r=await audit(browser,p,{files,demo:'preview.html'});
  assert.equal(r.ok,false);
  assert.ok(r.issues.some(x=>x.kind==='sandbox'));
});

test('changed pixels detect a stateful external preview',async()=>{
  const files=new Map([['preview.html','<script>let counter=0;window.renderAt=()=>{document.body.style.background=++counter%2?"white":"black"}</script>']]);
  const r=await audit(browser,make(),{files,demo:'preview.html'});
  assert.ok(r.comparisons.some(c=>c.pixelsOverOne>0));
  assert.ok(r.issues.some(x=>x.kind==='non-deterministic'));
});
