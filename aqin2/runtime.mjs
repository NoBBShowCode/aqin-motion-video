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

function validate(props, schema) {
  if (!schema || Object.keys(props).some(key => !Object.hasOwn(schema,key))) throw Error('undeclared-prop');
  const values={};
  for (const [k,s] of Object.entries(schema)) {
    const v = props[k] ?? s.default;
    const valid = {
      integer: () => Number.isInteger(v) && !(v<s.min || v>s.max),
      color: () => typeof v==='string' && /^#[0-9a-f]{6}$/i.test(v),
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

export async function mount(project) {
  await document.fonts.load('700 20px Aqin', '测试Ag01');
  await document.fonts.load('600 18px Aqin', '测试Ag01');
  await document.fonts.ready;
  const stage=document.getElementById('stage');
  const assets=project.assets ?? {};
  const scenes=[];
  for (const scene of project.scenes) {
    const root=document.createElement('section'), ids=new Set(), draw=[];
    const knots=timeMap(scene);
    root.hidden=true; stage.append(root);
    async function build(n,parent) {
      if (!n.nodeId || ids.has(n.nodeId) || !Object.hasOwn(roles,n.type) ||
          !(n.semanticRole===roles[n.type] || (n.type==='connector'&&n.semanticRole==='foreground-card')))
        throw Error('invalid-scene-node');
      ids.add(n.nodeId);
      const el=document.createElement('div');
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
      if (n.type==='subtitle-layer') Object.assign(style,{color:'#fff',webkitTextStroke:n.stroke??'3px #142545',paintOrder:'stroke fill'});
      draw.push((frame,local)=>{
        const clock=(['presenter-window','subtitle-layer','media-frame'].includes(n.type) ? frame-scene.startFrame : local)-offset;
        const get=(key,initial=0)=>n.tracks?.[key]?at(n.tracks[key],clock):n[key]??initial;
        Object.assign(style,{left:get('x')+'px',top:get('y')+'px',width:get('width')+'px',
          height:get('height')+'px', opacity:get('opacity',1), transform:'scale('+get('scale',1)+')',
          display:clock<(n.inFrame??0)||clock>=(n.outFrame??Infinity)?'none':'grid'});
      });
      function label(text) {
        const span=document.createElement('span');
        span.dataset.slot=n.nodeId; span.textContent=text;
        el.append(span);
        return span;
      }
      if (n.text!=null) label(n.text);
      if (n.type==='media-frame' || n.type==='presenter-window') {
        const presenter=n.type==='presenter-window';
        if (!presenter && (n.clock!=='asset-source'||!Number.isInteger(n.trimStartFrame)||n.trimStartFrame<0))
          throw Error('invalid-asset-clock');
        Object.assign(style,{overflow:'hidden',borderRadius:n.borderRadius??(presenter?'50%':'12px'),backgroundColor:n.fill||'#DCE8FB'});
        if (n.assetId) {
          const asset=assets[n.assetId];
          let media=document.createElement(asset?.video && !asset.frames?'video':'img');
          media.muted=true;
          Object.assign(media.style,{width:'100%',height:'100%',objectFit:presenter?'cover':'contain',
            objectPosition:n.objectPosition||'50% 50%',position:'absolute'});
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
        const mod=await import('./'+n.component+'?instance='+encodeURIComponent(scene.sceneId+'/'+n.nodeId));
        if (!mod.meta?.componentId || !mod.meta.version || !['mount','renderAt','getSemanticBounds'].every(k=>typeof mod[k]==='function'))
          throw Error('component-contract');
        const props=validate(n.props??{},mod.meta.editablePropsSchema);
        await mod.mount(el, assets, Object.freeze({seededRandom:tag=>seededRandom(project.seed??0,n.nodeId+tag)}));
        draw.push(async(frame,local,boxes)=>{
          if(style.display==='none')return;
          await mod.renderAt(local-offset,props,{outputFrame:frame,fps:60});
          if (!el.getClientRects().length || +style.opacity===0) return;
          const bounds=mod.getSemanticBounds(local-offset,props);
          if (!Array.isArray(bounds)||!bounds.length) throw Error('missing-semantic-bounds');
          for(const {id,box,semanticRole,drawnText,pillars} of bounds){
            if (!id||!semanticRole||![box.left,box.top,box.width,box.height].every(Number.isFinite)||
                box.width<=0||box.height<=0) throw Error('invalid-semantic-bounds');
            const r=el.getBoundingClientRect(), stageRect=stage.getBoundingClientRect();
            const sx=r.width/el.offsetWidth, sy=r.height/el.offsetHeight;
            if(!Number.isFinite(sx+sy)) throw Error('empty-component-container');
            boxes.push({nodeId:id,componentId:n.nodeId,semanticRole,
              ...(typeof drawnText==='string'?{drawnText}:{}),...(Number.isInteger(pillars)?{pillars}:{}),box:{
              left:r.left-stageRect.left+box.left*sx, top:r.top-stageRect.top+box.top*sy,
              width:box.width*sx,height:box.height*sy}});
          }
        });
      }
      for (const child of n.children??[]) await build(child,el);
    }
    for(const n of scene.nodes) await build(n,root);
    scenes.push({scene,root,draw,knots});
  }
  let previousActive;
  window.renderAt=async frame=>{
    const boxes=[];
    let active;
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
      if (semanticRole==='background-decor'||el.dataset.type==='component') continue;
      const nodeId=el.dataset.node;
      if (semanticRole==='subtitle-safe-zone'||semanticRole==='foreground-text') {
        for(const span of el.querySelectorAll('span')){
          const range=document.createRange(); range.selectNodeContents(span);
          for(const rect of range.getClientRects()) boxes.push({nodeId,semanticRole,box:relative(rect)});
        }
      } else {
        boxes.push({nodeId,semanticRole,box:relative(r)});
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
