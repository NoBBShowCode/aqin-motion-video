// Appended to the pinned player factory, meta and units by reuse.pin().
let host, mediaAssets, activeUnit, instance, lastFrame;
const inputs={};
export function mount(container, assets){
  host=container;
  host.style.justifyItems='start';
  host.style.alignItems='start';
  mediaAssets=assets;
}
export async function renderAt(sourceFrame, props, {outputFrame,sourceFrame:voiceFrame,sceneFrame,motionBindings=[]}){
  const frame=Math.max(0,Math.min(units.at(-1).end-1,Math.floor(sourceFrame+1e-6)));
  const unit=units.find(u=>u.end>frame);
  for(const k of ['voice','screen']){
    const a=mediaAssets[k];
    if(a)inputs[k]=a.frames?.[k==='voice'?voiceFrame:sceneFrame]??a.src;
  }
  inputs.slots={};inputs.wall=[];
  for(const b of motionBindings){
    if(!b.slot || b.part!==unit.id)continue;
    const a=mediaAssets[b.assetId];
    if(!a)continue; // partial precision preview
    const at=b.trimStartFrame+Math.max(0,Math.min(b.outFrame-b.inFrame-1,sceneFrame-b.inFrame));
    const src=a.frames?.[at]??a.src;
    if(!src)throw Error('missing-frame:'+b.slot);
    if(b.wall)inputs.wall[b.order]=src;
    else inputs.slots[b.source]=src;
  }
  if(activeUnit!==unit||frame<lastFrame||frame>lastFrame+1){
    instance=createPerformance(host,unit,props,inputs);
    activeUnit=unit;
  }
  lastFrame=frame;
  await instance.render(frame-unit.start);
}
export function getSemanticBounds(){
  const origin=host.getBoundingClientRect();
  const boxes=[{id:'motion',semanticRole:'background-decor',
    box:{left:0,top:0,width:origin.width,height:origin.height}}];
  for(const el of instance.stage.querySelectorAll('.cam,.tkc,.macwin,.card,.e')){
    if(!el.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))continue;
    const presenter=el.matches('.cam,.tkc');
    if(!presenter && !el.matches('.macwin,.card') && (!el.textContent.trim()||el.querySelector('.e,.cam,.tkc')))continue;
    const r=el.getBoundingClientRect();
    const width=Math.min(origin.right,r.right)-Math.max(origin.left,r.left);
    const height=Math.min(origin.bottom,r.bottom)-Math.max(origin.top,r.top);
    if(width<1||height<1||width*height>origin.width*origin.height*.70)continue;
    boxes.push({id:'motion-'+boxes.length,semanticRole:presenter?'presenter-face':
      el.matches('.macwin')?'evidence-media':'foreground-card',
      box:{left:Math.max(0,r.left-origin.left),top:Math.max(0,r.top-origin.top),width,height}});
  }
  return boxes;
}
