// Drafts stay in output pixels. Neither pointer motion nor key repeat writes
// project history. The host validates the final composite operation once.
let gesture;
const neutralTransform={dx:0,dy:0,scaleX:1,scaleY:1,rotationDeg:0};
const movable=n=>n&&(!subs(n).length||subject(n))&&can(n,'move')&&!frozen()&&!locked(n.nodeId);
function transformPanel(n){
  if(subs(n).length&&!subject(n))return '';
  const target=changes(n);
  const attrs=movable(n)?'':'disabled';
  const t={...neutralTransform,...target.transformOverride};
  return `<div class="field"><div class="between"><b>变换</b>
    ${btn('resetTransform','重置变换','mini',n.nodeId,'',!movable(n)||!target.transformOverride)}</div>
    <div class="pair" id="overrides">
    ${input('水平位移 px','dx',t.dx,'number','step="any" '+attrs)}
    ${input('垂直位移 px','dy',t.dy,'number','step="any" '+attrs)}
    ${input('等比缩放 %','scaleX',+(100*t.scaleX).toFixed(3),'number','min="1" step="any" '+attrs)}
    ${can(n,'rotate')?input('旋转 °','rotationDeg',t.rotationDeg,'number','step="any" '+attrs):''}
    </div>
    <small>方向键微调，Shift 移动 10 px。按 Esc 取消拖动。</small>
    <div class="mt">${btn('toggleHidden',target.hidden?'显示对象':'隐藏对象','mini',n.nodeId,'',!movable(n))}</div>
  </div>`;
}
function beginTransform(node,mode){
  const hit=transport.lastBoxes?.find(x=>(x.componentId||x.nodeId)===node.nodeId&&(x.subObjectId||null)===subId);
  gesture={subObjectId:subId,box:hit?.box,owner:transport,sceneId:current().sceneId,nodeId:node.nodeId,mode,
    before:{...neutralTransform,...(subId&&hit?.pivot?{anchor:hit.pivot}:{}),...changes(node).transformOverride}};
  gesture.value={...gesture.before};
  return gesture;
}
function previewTransform(g){
  if(!g.owner.active)return;
  g.owner.request(frame,false,{sceneId:g.sceneId,nodeId:g.nodeId,...(g.subObjectId?{subObjectId:g.subObjectId,change:{transformOverride:g.value}}:{transformOverride:g.value})});
  for(const el of $$('#overrides input')){
    const v=g.value[el.name]*(el.name==='scaleX'?100:1);
    el.value=+v.toFixed(3);
  }
}
function finishTransform(cancel=false){
  if(!gesture)return;
  const g=gesture;
  clearTimeout(g.timer);
  $$('.guide').forEach(x=>x.remove());
  gesture=null;
  if(!g.owner.active)return;
  if(g.pointer!=null&&g.owner.screen.hasPointerCapture(g.pointer))g.owner.screen.releasePointerCapture(g.pointer);
  if(cancel||JSON.stringify(g.before)===JSON.stringify(g.value)){
    inspect();
    g.owner.request(frame,true);
    return;
  }
  return run(async()=>{
    try{
      await edit('set',{sceneId:g.sceneId,nodeId:g.nodeId,subObjectId:g.subObjectId,prop:'transformOverride',value:g.value});
    }catch(e){
      if(g.owner.active){inspect();g.owner.request(frame,true)}
      throw e;
    }
  });
}
function positionInOutput(screen,e){
  const box=screen.getBoundingClientRect();
  return {x:(e.clientX-box.left)*state.canvas.width/box.width,y:(e.clientY-box.top)*state.canvas.height/box.height};
}
function bindTransforms(screen){
  screen.addEventListener('pointerdown',e=>{
    const hit=e.target.closest('.hit');
    if(!hit||e.button!==0||!e.isPrimary||busy||gesture||transport.playing)return;
    const node=flat(current().nodes).find(n=>n.nodeId===hit.dataset.id);
    const sub=hit.dataset.sub||null;
    e.preventDefault();
    const r=hit.getBoundingClientRect();
    select(node.nodeId,sub);
    if(!movable(node))return;
    const g=beginTransform(node,e.target.dataset.handle||'move');
    g.pointer=e.pointerId;
    g.origin=positionInOutput(screen,e);
    g.center=positionInOutput(screen,{clientX:r.left+r.width/2,clientY:r.top+r.height/2});
    const pivot=g.before.anchor??transport.lastBoxes?.find(x=>x.nodeId===g.nodeId)?.pivot;
    if(pivot)g.center={x:pivot.x+g.before.dx,y:pivot.y+g.before.dy};
    screen.setPointerCapture(e.pointerId);
  });
  screen.addEventListener('pointermove',e=>{
    const g=gesture;
    if(g?.pointer!==e.pointerId)return;
    const point=positionInOutput(screen,e);
    const {origin,center,before,value}=g;
    if(g.mode==='move'){
      value.dx=before.dx+Math.round(point.x-origin.x);
      value.dy=before.dy+Math.round(point.y-origin.y);
      snapMove(g,e);
    }else if(g.mode==='scale'){
      const radius=p=>Math.hypot(p.x-center.x,p.y-center.y);
      const ratio=radius(point)/Math.max(1,radius(origin));
      if(before.scaleX*ratio<.01)toast('最小缩放比例为 1%');
      value.scaleX=value.scaleY=Math.max(.01,Math.round(before.scaleX*ratio*1000)/1000);
    }else{
      const angle=p=>Math.atan2(p.y-center.y,p.x-center.x);
      value.rotationDeg=before.rotationDeg+Math.round((angle(point)-angle(origin))*180/Math.PI*10)/10;
    }
    previewTransform(g);
  });
  for(const type of ['pointerup','pointercancel','lostpointercapture'])
    screen.addEventListener(type,e=>{if(gesture?.pointer===e.pointerId)finishTransform(type!=='pointerup')});
}
document.addEventListener('change',e=>{
  const el=e.target;
  if(!el.matches('#overrides input')||gesture||busy)return;
  const node=flat(current().nodes).find(n=>n.nodeId===selected);
  if(!movable(node))return;
  if(!el.checkValidity()||!Number.isFinite(el.valueAsNumber)){
    el.reportValidity();return;
  }
  const g=beginTransform(node,'field');
  if(el.name==='scaleX')g.value.scaleX=g.value.scaleY=el.valueAsNumber/100;
  else g.value[el.name]=el.valueAsNumber;
  finishTransform();
});
document.addEventListener('keydown',e=>{
  if(page!=='edit'||modal.open||!transport||busy||e.isComposing)return;
  if(e.key==='Escape'&&gesture){e.preventDefault();finishTransform(true);return}
  if(e.target.closest('input,textarea,select,[contenteditable]')){
    if(e.key==='Enter'&&e.target.matches('#overrides input'))e.target.blur();
    return;
  }
  if(e.ctrlKey&&e.key.toLowerCase()==='z'){
    e.preventDefault();
    if(gesture){finishTransform(true);return}
    $(e.shiftKey?'[data-act=redo]':'[data-act=undo]')?.click();
    return;
  }
  const delta={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
  if(!delta||e.altKey||e.ctrlKey||transport.playing||gesture&&gesture.mode!=='keys')return;
  const n=flat(current().nodes).find(n=>n.nodeId===selected);
  if(!movable(n)||changes(n).hidden)return;
  e.preventDefault();
  const g=gesture||beginTransform(n,'keys');
  const step=e.shiftKey?10:1;
  g.value.dx+=delta[0]*step;
  g.value.dy+=delta[1]*step;
  previewTransform(g);
  clearTimeout(g.timer);
  g.timer=setTimeout(()=>finishTransform(),400);
});
