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

test('subtitle color follows only explicit v2 snapshots, including restoration',async()=>{
  const project=make();
  const sub=project.scenes[0].nodes.find(n=>n.type==='subtitle-layer');
  const frame=async()=> (await audit(browser,project,{stillFrame:45})).png;
  sub.color='#102246';
  const old=await frame();
  project.runtimeCompat=1;
  sub.color='#FFFF00';
  assert.equal(await frame(),old);
  project.runtimeCompat=2;
  sub.color='#FFFFFF';
  assert.equal(await frame(),old);
  sub.color='#FFFF00';
  assert.notEqual(await frame(),old);
  delete project.runtimeCompat;
  assert.equal(await frame(),old);
});

test('fixed output-space transform composes with a moving child and scaled parent',async()=>{
  const p=make();
  const group=p.scenes[0].nodes.find(n=>n.nodeId==='lanes');
  group.scale=.84;
  const child=group.children[0];
  child.tracks.y=[{frame:0,value:-35},{frame:36,value:0}];
  for(const stillFrame of [5,45]){
    const shot=async()=>audit(browser,p,{stillFrame});
    const top=result=>result.boxes.find(b=>b.nodeId===child.nodeId).box.top;
    const original=await shot();
    child.transformOverride={dy:40};
    assert.ok(Math.abs(top(await shot())-top(original)-40)<.01);
    delete child.transformOverride;
    assert.equal((await shot()).png,original.png);
  }
});

test('Contract v2 keeps interaction separate from bleed and semantic auditing',async()=>{
  const p=make();
  p.canvas.durationFrames=p.scenes[0].endFrame=2;
  const node={type:'component',component:'probe.mjs',semanticRole:'foreground-card',
              nodeId:'receipt',x:0,y:0,width:360,height:640,props:{}};
  p.scenes=[{sceneId:'probe',startFrame:0,endFrame:2,nodes:[node]}];
  const files=new Map([['probe.mjs',`export const meta={componentId:'ticket',version:'2',
    subObjects:[{id:'left',auditPolicy:'allow-bleed'}],editablePropsSchema:{}};
    export function mount(){}
    export function renderAt(f,p,clock){if(clock.sceneDuration!==2)throw Error('bad duration')}
    export function getSemanticBounds(){return [{id:'left',semanticRole:'foreground-card',box:{left:-18,top:0,width:80,height:40}}]}
    export function getInteractiveBounds(){return [{id:'left',visible:true,zIndex:1,pivot:{x:22,y:20},
      obb:[{x:-18,y:0},{x:62,y:0},{x:62,y:40},{x:-18,y:40}]}]}`]]);
  const report=await audit(browser,p,{files});
  assert.ok(!report.issues.some(x=>x.kind==='outside-stage'));
  assert.ok((await audit(browser,p,{files,stillFrame:0})).boxes.some(b=>b.interactiveOnly&&b.box.left===-18));
  node.subObjectOverrides={left:{hidden:true}};
  assert.deepEqual((await audit(browser,p,{files,stillFrame:0})).boxes,[]);
});

test('manual geometry creates warnings and SAT excludes rotated empty corners',async()=>{
  const p=make();
  const card={type:'card',nodeId:'tip',semanticRole:'foreground-card',x:20,y:110,width:200,height:10,
    transformOverride:{rotationDeg:45}};
  const face={type:'presenter-window',nodeId:'person',semanticRole:'presenter-face',x:51,y:165,width:12,height:12};
  p.canvas.durationFrames=1;
  p.scenes=[{sceneId:'obb',startFrame:0,endFrame:1,nodes:[card,face]}];
  const initial=await audit(browser,p);
  assert.ok(!initial.warnings.some(w=>w.kind==='occlusion'));
  face.x=170;
  const moved=await audit(browser,p);
  assert.ok(moved.warnings.some(w=>w.kind==='occlusion'));
  card.transformOverride.dx=-80;
  const outside=await audit(browser,p);
  assert.ok(outside.warnings.some(w=>w.kind==='outside-stage'));
  assert.ok(!outside.issues.some(w=>w.kind==='outside-stage'));
});

test('two-line caption decoration follows actual glyphs in both layouts',async()=>{
  for(const [width,height] of [[360,640],[640,360]]){
    const p=make();
    p.canvas={width,height,durationFrames:20,fps:60};
    const cap={type:'subtitle-layer',nodeId:'cap',semanticRole:'subtitle-safe-zone',x:24,y:height-120,width:width-48,
      height:90,text:'第一行\n第二行',fontSize:26};
    p.scenes=[{sceneId:'cap',startFrame:0,endFrame:20,nodes:[cap]}];
    p.runtimeCompat=2;
    p.artDirection={subtitleStyle:{background:'#09090BB0',textAlign:'left',color:'#ffff00',
      highlight:{word:'第二行',onsetFrame:0,color:'#ef0011'}}};
    const frame=async()=>audit(browser,p,{stillFrame:13});
    const a=await frame();
    assert.ok(a.boxes.length>=2);
    assert.equal(a.boxes.at(-1).box.left,24);
    p.artDirection.subtitleStyle.highlight.word='不存在';
    const b=await frame();
    assert.notEqual(a.png,b.png);
    assert.deepEqual(a.boxes,b.boxes);
    p.artDirection.subtitleStyle.background='#00000000';
    assert.notEqual((await frame()).png,b.png);
  }
});
