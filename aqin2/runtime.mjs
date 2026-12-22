import {timeMap, sourceAt, seededRandom, startOffset} from './time.mjs';

const roles = {
  'presenter-window':'presenter-face', 'subtitle-layer':'subtitle-safe-zone',
  text:'foreground-text', card:'foreground-card', 'media-frame':'evidence-media',
  group:'background-decor', connector:'background-decor', camera:'background-decor',
  component:'foreground-card'
};
function at(track, frame) {
  const i = track.findIndex(k => k.frame > frame);
  if (i < 0) return track.at(-1).value;
  if (!i) return track[0].value;
  const a = track[i-1], b = track[i];
  return a.value + (b.value-a.value)*(frame-a.frame)/(b.frame-a.frame);
}

const color=v=>typeof v==='string' && /^#[0-9a-f]{6}([0-9a-f]{2})?$/i.test(v);
function validTransform(v) {
  return v && typeof v==='object' && !Array.isArray(v) &&
    Object.entries(v).every(([k,x])=>k==='anchor' ? x && Number.isFinite(x.x) && Number.isFinite(x.y)
      : ['dx','dy','scaleX','scaleY','rotationDeg'].includes(k) && Number.isFinite(x) &&
        (!k.startsWith('scale') || x>0));
}

export function overrideMatrix(t={},pivot) {
  const {dx=0,dy=0,scaleX=1,scaleY=1,rotationDeg=0,anchor=pivot}=t;
  return new DOMMatrix().translate(anchor.x+dx,anchor.y+dy).rotate(rotationDeg)
    .scale(scaleX,scaleY).translate(-anchor.x,-anchor.y);
}

function validate(props, schema, assets) {
  if (!schema || Object.keys(props).some(key => !Object.hasOwn(schema,key))) throw Error('undeclared-prop');
  const values={};
  for (const [k,s] of Object.entries(schema)) {
    const v = props[k] ?? s.default;
    const valid = {
      integer: () => Number.isInteger(v) && !(v<s.min || v>s.max),
      color: () => color(v),
      number: () => Number.isFinite(v) && !(v<s.min || v>s.max),
      boolean: () => typeof v==='boolean',
      enum: () => s.enum?.includes(v),
      assetRef: () => typeof v==='string' && Object.hasOwn(assets,v),
      transform: () => validTransform(v),
      gradient: () => Number.isFinite(v?.angle) && Array.isArray(v.stops) &&
        v.stops.length>=2 && v.stops.length<=16 && v.stops.every((stop,i,a)=>
          color(stop.color) && Number.isFinite(stop.offset) && stop.offset>=0 && stop.offset<=1 &&
          (!i || stop.offset>=a[i-1].offset)),
      string: () => typeof v==='string' && !([...v].length>s.maxChars),
      array: () => Array.isArray(v) && !(v.length<s.minItems || v.length>s.maxItems) &&
        v.every(item=>Object.entries(s.items).every(([key,type])=>type.startsWith('enum:')
          ? type.slice(5).split('|').includes(item[key]) : typeof item[key]===type))
    };
    if (!valid[s.type]?.()) throw Error('invalid-prop:'+k);
    values[k]=v;
  }
  return Object.freeze(values);
}

async function showMedia(element, asset, index) {
  if (!asset) throw Error('missing-media');
  const src=asset.frames ? asset.frames[index] : asset.src;
  if (!src) throw Error('missing-media-frame:'+index);
  if (element.tagName==='IMG') {
    if (element.getAttribute('src')===src) return element;
    const next=element.cloneNode(false);
    next.src=src;
    await next.decode();
    const box=element.parentElement;
    element.replaceWith(next);
    if (box?.parentElement) {
      const parent=box.parentElement, after=box.nextSibling;
      box.remove();
      parent.insertBefore(box, after);
    }
    return next;
  }
  if (element.getAttribute('src')!==src) element.src=src;
  if (element.readyState<2) await new Promise((resolve,reject)=>{
    element.onloadeddata=resolve; element.onerror=()=>reject(Error('media-decode'));
  });
  const t=index/60;
  if (t>=element.duration) throw Error('media-exhausted');
  if (element.currentTime!==t) await new Promise((resolve,reject)=>{
    element.onseeked=resolve; element.onerror=()=>reject(Error('media-seek')); element.currentTime=t;
  });
}

function subtitle(el,span,n,project) {
  const s={...n,...project.artDirection?.subtitleStyle,...n.styleOverrides};
  const family=Object.hasOwn(project.fonts??{},s.font)?s.font:'Aqin';
  Object.assign(el.style,{fontFamily:family+', Aqin',fontSize:s.fontSize+'px',
    fontWeight:s.fontWeight,color:s.color,webkitTextStroke:s.stroke??'3px #142545',
    lineHeight:'1.24',textAlign:s.textAlign??'center',justifyItems:'stretch',isolation:'isolate'});
  Object.assign(span.style,{whiteSpace:s.wrap==='none'?'pre':'pre-wrap',overflowWrap:'anywhere',width:'100%'});
  const bars=document.createElement('div');
  Object.assign(bars.style,{position:'absolute',inset:'0',zIndex:'-1'});
  el.append(bars);
  let key='',highlights=[];
  return clock=>{
    if(el.style.display==='none')return;
    const next=[span.textContent,el.offsetWidth,el.offsetHeight,el.style.transform].join('/');
    if(next!==key){
      key=next;
      bars.replaceChildren();highlights=[];
      const transform=el.style.transform;
      el.style.transform='none';
      const origin=el.getBoundingClientRect();
      function paint(a,b,fill,highlight){
        if(!fill||b<=a)return;
        const range=new Range();
        range.setStart(span.firstChild,a);range.setEnd(span.firstChild,b);
        for(const r of range.getClientRects()){
          if(!r.width)continue;
          const bar=document.createElement('div'),pad=highlight?0:s.fontSize*.42;
          Object.assign(bar.style,{position:'absolute',background:fill,borderRadius:highlight?'4px':'11px',
            left:r.left-origin.left-pad+'px',width:r.width+2*pad+'px',transformOrigin:'left',
            top:r.top-origin.top+(highlight?r.height*.72:0)+'px',height:r.height*(highlight?.26:1)+'px'});
          bars.append(bar);if(highlight)highlights.push(bar);
        }
      }
      paint(0,span.textContent.length,s.background,false);
      const h=s.highlight,i=h?.word?span.textContent.indexOf(h.word):-1;
      if(i>=0)paint(i,i+h.word.length,h.color,true);
      el.style.transform=transform;
    }
    for(const bar of highlights)bar.style.transform='scaleX('+Math.min(1,Math.max(0,(clock-(n.inFrame??0)-(s.highlight.onsetFrame??0)+1)/10))+')';
  };
}

export async function mount(project,live=null) {
  for(const [family,url] of Object.entries(project.fonts??{})){
    const face=new FontFace(family,'url('+url+')');
    document.fonts.add(await face.load());
  }
  await document.fonts.load('700 20px Aqin', '测试Ag01');
  await document.fonts.load('600 18px Aqin', '测试Ag01');
  await document.fonts.ready;
  const stage=document.getElementById('stage');
  const assets=project.assets ?? {};
  const scenes=[];
  async function buildScene(scene) {
    const root=document.createElement('section'), ids=new Set(), draw=[];
    const knots=timeMap(scene);
    root.hidden=true; stage.append(root);
    async function build(n,parent,base=new DOMMatrix()) {
      if (!n.nodeId || ids.has(n.nodeId) || !Object.hasOwn(roles,n.type) ||
          !(n.semanticRole===roles[n.type] || (n.type==='connector'&&n.semanticRole==='foreground-card')))
        throw Error('invalid-scene-node');
      ids.add(n.nodeId);
      const el=document.createElement('div');
      const styled=n.type==='subtitle-layer'&&project.runtimeCompat>=2&&!n.keepLegacyLayout&&
        (project.artDirection?.subtitleStyle||n.styleOverrides);
      const values=styled?{...n,...project.artDirection?.subtitleStyle,...n.styleOverrides}:n;
      let decorate;
      el.dataset.node=n.nodeId; el.dataset.role=n.semanticRole;
      el.dataset.type=n.type;
      parent.append(el);
      const style=el.style;
      const offset=startOffset(scene,n,knots);
      Object.assign(style,{position:'absolute', display:'grid', placeItems:'center',
        ...(n.align==='left'?{justifyItems:'start'}:{}),
        overflow:n.clip?'hidden':'visible', backgroundColor:n.fill||'transparent',
        borderRadius:n.borderRadius??(n.type==='card'?'14px':'0'), fontSize:(n.fontSize??18)+'px',color:n.color||'#102246',
        ...(n.fontWeight?{fontWeight:String(n.fontWeight)}:{}),
        ...(n.border?{border:n.border}:{}),
        ...(n.boxShadow?{boxShadow:n.boxShadow}:{}),
        ...(n.padding?{padding:n.padding}:{}),
        ...(n.textAlign?{textAlign:n.textAlign}:{}),
        ...(n.lineHeight?{lineHeight:String(n.lineHeight)}:{})});
      if (n.type==='subtitle-layer') Object.assign(style,{color:project.runtimeCompat>=2 ? n.color??'#fff' : '#fff',webkitTextStroke:n.stroke??'3px #142545',paintOrder:'stroke fill'});
      const rest=(k,d=0)=>n.tracks?.[k]?.at(-1)?.value??n[k]??d;
      const cx=rest('width')/2,cy=rest('height')/2;
      const center=base.translate(rest('x')+cx,rest('y')+cy);
      const pivot=n.pivot??{x:center.e,y:center.f};
      el.restPivot=pivot;
      const settled=center.scale(rest('scale',1)).translate(-cx,-cy);
      draw.push((frame,local)=>{
        const draft=live?.draft?.(scene,n);
        const override=draft?.transformOverride??live?.override?.(scene,n)??n.transformOverride;
        if(draft?.values||el.preview){
          for(const k of ['color','fill','fontSize','fontWeight','text']){
            const v=draft?.values?.[k]??values[k];
            if(v==null)continue;
            if(k==='text')el.querySelector('span').textContent=v;
            else style[k==='fill'?'backgroundColor':k]=v+(k==='fontSize'?'px':'');
          }
          el.preview=!!draft?.values;
        }
        const clock=(['presenter-window','subtitle-layer','media-frame'].includes(n.type) ? frame-scene.startFrame : local)-offset+(n.clipInFrame??0);
        const get=(key,initial=0)=>n.tracks?.[key]?at(n.tracks[key],clock):draft?.values?.[key]??values[key]??initial;
        Object.assign(style,{left:get('x')+'px',top:get('y')+'px',width:get('width')+'px',
          height:get('height')+'px', opacity:get('opacity',1), transform:'scale('+get('scale',1)+')',
          display:n.hidden||clock<(n.inFrame??0)||clock>=(n.outFrame??Infinity)?'none':'grid'});
        if(override||n.children?.length||el.parentElement.world){
          const cx=get('width')/2,cy=get('height')/2;
          const origin=(parent.world??new DOMMatrix()).translate(get('x')+cx,get('y')+cy);
          const animated=origin.scale(get('scale',1));
          const world=override?overrideMatrix(override,pivot).multiply(animated):animated;
          if(override&&origin.is2D&&origin.a*origin.d!==origin.b*origin.c)
            style.transform=origin.inverse().multiply(world).toString();
          el.world=world.translate(-cx,-cy);
          el.manual=!!override||parent.manual;
        }else{
          el.world=null;el.manual=false;
        }
        decorate?.(clock);
      });
      function label(text) {
        const span=document.createElement('span');
        span.dataset.slot=n.nodeId; span.textContent=text;
        el.append(span);
        return span;
      }
      if (n.text!=null) {
        const span=label(n.text);
        if(styled)decorate=subtitle(el,span,n,project);
      }
      if (n.type==='media-frame' || n.type==='presenter-window') {
        const presenter=n.type==='presenter-window';
        if (!presenter && (n.clock!=='asset-source'||!Number.isInteger(n.trimStartFrame)||n.trimStartFrame<0))
          throw Error('invalid-asset-clock');
        Object.assign(style,{overflow:'hidden',borderRadius:n.borderRadius??(presenter?'50%':'12px'),backgroundColor:n.fill||'#DCE8FB'});
        if (n.assetId) {
          const asset=assets[n.assetId];
          let media=document.createElement(asset?.video && !asset.frames?'video':'img');
          media.muted=true;
          Object.assign(media.style,{width:'100%',height:'100%',objectFit:presenter?'cover':n.fitMode??'contain',
            objectPosition:n.focalPoint?(100*n.focalPoint.x)+'% '+(100*n.focalPoint.y)+'%':n.objectPosition||'50% 50%',position:'absolute'});
          el.append(media);
          draw.push(async frame=>{
            if (style.display==='none') return;
            let index=(n.trimStartFrame??0)+frame-scene.startFrame-(n.inFrame??0)-offset;
            if (presenter && project.editMap) {
              const k=project.editMap.kept.find(s=>frame>=s.editedStartFrame && frame<s.editedEndFrame);
              index=k.sourceStartFrame+frame-k.editedStartFrame;
            }
            media=(await showMedia(media,asset,index))||media;
          });
        } else if (presenter) label('真人待补');
        else if (!n.isSchematic) throw Error('evidence-required');
        if (n.isSchematic) {
          const mark=label('示意');
          Object.assign(mark.style,{position:'absolute',right:'8px',top:'8px',background:'#142545',color:'white',padding:'3px 8px'});
          mark.dataset.schematic='true';
        }
      }
      if (n.type==='component') {
        if (!/^[\w-]+\.mjs$/.test(n.component)) throw Error('invalid-component');
        const instance=scene.sceneId+'/'+n.nodeId;
        const mod=live ? await live.module(n.component,instance) :
          await import('./'+n.component+'?instance='+encodeURIComponent(instance));
        if (!mod.meta?.componentId || !mod.meta.version || !['mount','renderAt','getSemanticBounds'].every(k=>typeof mod[k]==='function'))
          throw Error('component-contract');
        const props=validate(n.props??{},mod.meta.editablePropsSchema,assets);
        const objects=mod.meta.subObjects;
        if(objects && typeof mod.getInteractiveBounds!=='function')throw Error('missing-interactive-bounds');
        await mod.mount(el, assets, Object.freeze({seededRandom:tag=>seededRandom(project.seed??0,n.nodeId+tag)}));
        draw.push(async(frame,local,boxes)=>{
          if(style.display==='none'||!el.checkVisibility({opacityProperty:true,visibilityProperty:true}))return;
          const draft=live?.draft?.(scene,n);
          const overrides={...n.subObjectOverrides};
          if(draft?.subObjectId)overrides[draft.subObjectId]={...overrides[draft.subObjectId],...draft.change};
          const kept=project.editMap?.kept.find(k=>frame>=k.editedStartFrame&&frame<k.editedEndFrame);
          const context={outputFrame:frame,sceneStart:scene.startFrame,sceneFrame:n.holdFrame??frame-scene.startFrame,
            holdFrame:n.holdFrame,holdDuration:n.holdDuration,
            sourceFrame:kept?kept.sourceStartFrame+frame-kept.editedStartFrame:frame,
            fps:60,sceneDuration:scene.endFrame-scene.startFrame,
            motionBindings:n.motionBindings??[],overrides,overrideMatrix};
          const effective=draft?.props?validate(draft.props,mod.meta.editablePropsSchema,assets):props;
          await mod.renderAt(n.holdFrame??(local-offset+(n.clipInFrame??0)),effective,context);
          if (!el.getClientRects().length || +style.opacity===0) return;
          const bounds=mod.getSemanticBounds(local-offset,effective,context);
          if(objects){
            for(const hit of mod.getInteractiveBounds(local-offset,effective,context)){
              const def=objects.find(o=>o.id===hit.id);
              if(!def)throw Error('unknown-sub-object');
              const change=context.overrides[hit.id];
              if(!hit.visible||change?.hidden||change?.opacity===0)continue;
              if(!Array.isArray(hit.obb)||hit.obb.length!==4||!hit.obb.every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y))
                 ||!Number.isFinite(hit.zIndex)||!Number.isFinite(hit.pivot?.x)||!Number.isFinite(hit.pivot?.y))
                throw Error('invalid-interactive-bounds');
              const xs=hit.obb.map(p=>p.x),ys=hit.obb.map(p=>p.y);
              const box={left:Math.min(...xs),top:Math.min(...ys),width:Math.max(...xs)-Math.min(...xs),height:Math.max(...ys)-Math.min(...ys)};
              boxes.push({...hit,box,subObjectId:hit.id,nodeId:hit.id,componentId:n.nodeId,
                auditPolicy:def.auditPolicy,interactiveOnly:true});
            }
          }
          if (!Array.isArray(bounds)||(!bounds.length&&!objects)) throw Error('missing-semantic-bounds');
          for(const {id,box,semanticRole,drawnText,pillars,obb} of bounds){
            if (!id||!semanticRole||![box.left,box.top,box.width,box.height].every(Number.isFinite)||
                box.width<=0||box.height<=0) throw Error('invalid-semantic-bounds');
            const r=el.getBoundingClientRect(), stageRect=stage.getBoundingClientRect();
            const sx=r.width/el.offsetWidth, sy=r.height/el.offsetHeight;
            if(!Number.isFinite(sx+sy)) throw Error('empty-component-container');
            const def=objects?.find(o=>o.id===id);
            const change=def&&context.overrides[id];
            if(change?.hidden||change?.opacity===0)continue;
            boxes.push({nodeId:id,componentId:n.nodeId,semanticRole,
              ...(def?{auditPolicy:def.auditPolicy,subObjectId:id,obb,manual:!!change?.transformOverride}:{}),
              ...(typeof drawnText==='string'?{drawnText}:{}),...(Number.isInteger(pillars)?{pillars}:{}),box:{
              left:r.left-stageRect.left+box.left*sx, top:r.top-stageRect.top+box.top*sy,
              width:box.width*sx,height:box.height*sy}});
          }
        });
      }
      for (const child of n.children??[]) await build(child,el,settled);
    }
    for(const n of scene.nodes) await build(n,root);
    return {scene,root,draw,knots};
  }
  if(!live)for(const scene of project.scenes) scenes.push(await buildScene(scene));
  const pending=new Map();
  async function ensure(scene){
    if(!pending.has(scene))pending.set(scene,buildScene(scene));
    return pending.get(scene);
  }
  async function neighborhood(frame) {
    const i=project.scenes.findIndex(s=>s.startFrame<=frame&&frame<s.endFrame);
    if(i<0)throw Error('frame-outside-project');
    const keep=project.scenes.slice(Math.max(0,i-1),i+2);
    for(const [scene,item] of pending)if(!keep.includes(scene)){
      pending.delete(scene);
      (await item).root.remove();
    }
    const active=await ensure(project.scenes[i]);
    for(const scene of keep)if(scene!==active)ensure(scene).catch(()=>{});
    return active;
  }
  let previousActive;
  window.renderAt=async frame=>{
    const boxes=[];
    let active;
    if(live){
      active=await neighborhood(frame);
      if(previousActive && previousActive!==active)previousActive.root.hidden=true;
      active.root.hidden=false;
    }
    for(const item of scenes){
      item.root.hidden=frame<item.scene.startFrame || frame>=item.scene.endFrame;
      if (!item.root.hidden) active=item;
    }
    if (!active) throw Error('frame-outside-project');
    if (active !== previousActive) {
      const nextSib = active.root.nextSibling;
      active.root.remove();
      stage.insertBefore(active.root, nextSib);
      previousActive = active;
    }
    const local=sourceAt(active.knots,frame);
    for(const draw of active.draw) await draw(frame,local,boxes);
    await document.fonts.ready;
    const stageRect=stage.getBoundingClientRect();
    const relative=r=>({left:r.left-stageRect.left,top:r.top-stageRect.top,width:r.width,height:r.height});
    for(const el of active.root.querySelectorAll('[data-node]')){
      const r=el.getBoundingClientRect();
      if (!r.width||!r.height||!el.checkVisibility({opacityProperty:true,visibilityProperty:true})) continue;
      const semanticRole=el.dataset.role;
      if(el.dataset.type==='component')continue;
      if(semanticRole==='background-decor'){
        // Invisible parent coordinate spaces should not steal hits from children.
        if(el.style.backgroundColor!=='transparent'&&!el.querySelector('[data-node]'))
          boxes.push({nodeId:el.dataset.node,semanticRole,box:relative(r),interactiveOnly:true,pivot:el.restPivot});
        continue;
      }
      const nodeId=el.dataset.node;
      const matrix=el.world;
      const corners=matrix&&[[0,0],[el.offsetWidth,0],[el.offsetWidth,el.offsetHeight],[0,el.offsetHeight]]
        .map(([x,y])=>{const p=matrix.transformPoint({x,y});return {x:p.x,y:p.y}});
      const geometry={manual:el.manual,obb:corners||undefined,pivot:el.restPivot};
      if(semanticRole==='foreground-text'||semanticRole==='subtitle-safe-zone'){
        if(matrix)boxes.push({nodeId,semanticRole,interactiveOnly:true,box:relative(r),...geometry});
      }
      if (semanticRole==='subtitle-safe-zone'||semanticRole==='foreground-text') {
        for(const span of el.querySelectorAll('span')){
          const range=document.createRange(); range.selectNodeContents(span);
          if(matrix&&el.manual){
            const saved=el.style.transform;
            el.style.transform='none';
            const base=el.getBoundingClientRect();
            for(const rect of range.getClientRects()){
              const obb=[[rect.left,rect.top],[rect.right,rect.top],[rect.right,rect.bottom],[rect.left,rect.bottom]]
                .map(([x,y])=>{const p=matrix.transformPoint({x:x-base.left,y:y-base.top});return {x:p.x,y:p.y}});
              const xs=obb.map(p=>p.x),ys=obb.map(p=>p.y);
              boxes.push({nodeId,semanticRole,manual:true,obb,box:{left:Math.min(...xs),top:Math.min(...ys),
                width:Math.max(...xs)-Math.min(...xs),height:Math.max(...ys)-Math.min(...ys)}});
            }
            el.style.transform=saved;
          }else for(const rect of range.getClientRects()) boxes.push({nodeId,semanticRole,box:relative(rect),pivot:el.restPivot});
        }
      } else {
        boxes.push({nodeId,semanticRole,...geometry,box:relative(r)});
        const parent=el.parentElement.closest('[data-node]');
        if(parent && ['clip','hidden'].includes(getComputedStyle(parent).overflow)){
          const p=parent.getBoundingClientRect();
          if(r.left<p.left||r.right>p.right||r.top<p.top||r.bottom>p.bottom)
            boxes.at(-1).clippedBy=parent.dataset.node;
        }
      }
    }
    return boxes;
  };
}
