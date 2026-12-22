'use strict';
// Browsing is grouped by template. The engine still resolves projects by atomic unit.
let shelf, sheet;
const trialValues=new Map();
const secondsLabel=frames=>(frames/60).toFixed(1)+' s';
const photo=data=>'data:image/jpeg;base64,'+data;
const posterTimes={'01-A':3.7,'01-B':6.1,'01-C':1.15,'01-D':6.4,'01-E':7.6,
  '02-A':2.5,'02-B':3.44,'03-A':4,'04-A':3.55,'05-A':6.44,'06-A':1.2};

function releasePosters(){
  if(!shelf)return;
  for(const stop of shelf.cleanup)stop();
  shelf.cleanup=[];
}
function clearMotion(){
  sheet?.pause?.();sheet=null;
  releasePosters();
  shelf=null;
}

async function motion(q='',restore=false){
  if(!restore||!shelf){
    clearMotion();
    shelf={query:q,orientation:'portrait',imports:false,cleanup:[],scroll:0};
  }
  sheet?.pause?.();sheet=null;
  shelf.pending=null;
  shell('motion',btn('polishShelf','实景精修动效','','','motion')+btn('uploadMotion','导入模板','','','upload')+btn('new','从空白创作','primary','','plus'));
  main.className='motion-library';
  main.innerHTML=`<div class="shelf-head"><h1>Motion 工作室</h1>
    <div class="shelf-tools">
    <div class="finder">${icon('find')}<input type="search" aria-label="搜索模板" name="query" value="${h(shelf.query)}" placeholder="搜索风格、动效或 #01-B">
    ${btn('search','搜索','mini')}</div>
    <select aria-label="预览画幅" name="orientation"><option value="portrait">竖屏 9:16</option><option value="landscape">横屏 16:9</option></select>
    <details id="extraFilter"><summary>${icon('tune')}筛选</summary>
      <div>${input('实体数量','count',shelf.count||'','number','min="1"')+input('时长（帧）','length',shelf.length||'','number','min="1"')}
      <div class="between">${btn('clearFilter','重置','link mini')+btn('filter','应用','primary mini')}</div></div>
    </details></div></div>
    <details class="mt"><summary>整片选镜 · 比较单风格与混搭</summary>
      <label>每行一段，填写帧数、实体数量、中文台词、语义意图或镜头编号，用空格隔开。没有数量约束时填 0。
      <textarea id="routeBrief" placeholder="928 3 claim-method-proof-response"></textarea></label>
      <button id="choosePlan" class="primary" type="button">比较选镜</button>
      <div id="routes" role="status"></div>
    </details>
    <input type="file" id="import" hidden accept=".motion,.zip">
    <div id="drop" hidden>松开鼠标，导入 .motion 或 .zip 模板</div>
    <div id="importState" role="status"></div><div id="library"></div>`;
  $('[name=orientation]').value=shelf.orientation;
  $('#choosePlan').onclick=()=>run(async()=>{
    const segments=$('#routeBrief').value.trim().split(/\n+/).map(line=>{
      const [n,c,key]=line.trim().split(/\s+/);
      return {frames:Number(n),counts:Number(c)||{},[key?.includes(':')?'unitId':/[一-龥]/.test(key)?'text':'intent']:key};
    });
    const brief={layout:$('[name=orientation]').value,segments};
    const result=await call('planMotion',{brief});
    const describe=(label,route)=>route?label+' · '+route.items.map(r=>r.unitId+
      (r.missing.length?' 待补 '+r.missing.join('、'):'')+
      (r.pendingCues.length?' 待对齐 '+r.pendingCues.join('、'):'')).join(' → '):label+' · 无可用组合';
    $('#routes').innerText=[describe('推荐复核',result.chosen),describe('单风格',result.single),
      describe('混搭可选',result.mixed),...result.rejected.slice(0,10).map(r=>
        '第 '+(r.segment+1)+' 段 '+(r.unitId||'')+' '+r.reasons.join('、'))].join('\n');
  });
  main.ondragover=e=>{if(!$('#drop'))return;e.preventDefault();$('#drop').hidden=false};
  main.ondragleave=e=>{if($('#drop')&&!main.contains(e.relatedTarget))$('#drop').hidden=true};
  main.ondrop=e=>{if(!$('#drop'))return;e.preventDefault();$('#drop').hidden=true;run(()=>ingest(e.dataTransfer.files[0]))};
  $('#import').onchange=e=>run(()=>ingest(e.target.files[0]));
  $('[name=query]').onkeydown=e=>{if(e.key==='Enter')run(search)};
  $('[name=query]').onsearch=e=>{if(!e.target.value)run(search)};
  $('[name=orientation]').onchange=()=>run(search);
  if(restore&&shelf.results){
    displayTemplates();
    window.scrollTo(0,shelf.scroll);
  }else{
    window.scrollTo(0,0);await search();
  }
}
async function search(){
  const block=$('#library'), currentShelf=shelf;
  $('#extraFilter').open=false;
  const d={intentQuery:get('query').trim(),layout:get('orientation'),limit:200,templates:true};
  if(get('count'))d.itemCount=Number(get('count'));
  if(get('length'))d.durationFrames=Number(get('length'));
  Object.assign(shelf,{query:d.intentQuery,orientation:d.layout,count:d.itemCount,length:d.durationFrames,scroll:0});
  $('#extraFilter').classList.toggle('filtered',!!(d.itemCount||d.durationFrames));
  releasePosters();
  block.innerHTML='<p class="mt">正在读取本地模板…</p>';
  const pending=Promise.all([call('search',d),d.intentQuery?call('polishCatalog'):null]);
  shelf.pending=pending;
  const [found,polish]=await pending;
  if(!block.isConnected||shelf!==currentShelf||pending!==shelf.pending)return;
  const q=d.intentQuery.toLowerCase().replace(/^#/,'');
  shelf.effects=(polish?.units||[]).filter(u=>{
    const [min,max]=u.cardinality.media;
    return [u.unitId,u.title,u.intent,'实景精修'].some(v=>v.toLowerCase().includes(q))
      &&(!d.durationFrames||d.durationFrames>=u.minFrames&&d.durationFrames<=u.maxFrames)
      &&(!d.itemCount||d.itemCount>=min&&d.itemCount<=max&&!(u.unitId==='07-P:focus'&&d.itemCount===1));
  });
  shelf.results=found;
  // An imported title can match the entire query while a built-in only matches a word.
  if(d.intentQuery){
    const term=d.intentQuery.toLowerCase();
    const named=found.filter(x=>[x.title,x.packageId,'#'+x.packageId].some(v=>v?.toLowerCase().includes(term)));
    shelf.imports=named.some(x=>x.source==='import')&&!named.some(x=>x.source==='builtin');
  }
  if(!found.some(x=>x.source==='builtin')&&found.length)shelf.imports=true;
  if(!found.some(x=>x.source==='import'))shelf.imports=false;
  displayTemplates();
}
function displayTemplates(){
  releasePosters();
  $('#extraFilter').classList.toggle('filtered',!!(shelf.count||shelf.length));
  const block=$('#library'),templates=shelf.results.filter(x=>x.source==='builtin');
  const imports=shelf.results.filter(x=>x.source==='import');
  rows=shelf.imports?imports:templates;
  const label=shelf.imports?'已导入':'模板风格';
  const effects=(shelf.effects||[]);
  block.innerHTML=(effects.length?btn('polishShelf','实景精修 · '+effects.length+' 组匹配动效','mini mt',effects.map(x=>x.unitId).join(','),'motion'):'')+`<div class="shelf-tabs">
    ${btn('shelfTab','模板风格',shelf.imports?'':'chosen','native')}
    ${imports.length?btn('shelfTab','已导入  '+imports.length,shelf.imports?'chosen':'','imports'):''}
    <span>${shelf.imports?imports.length+' 个导入结果':templates.length+' 套模板'}</span></div>
    <div class="grid shelf-grid" aria-label="${label}">${rows.map((x,i)=>{
      const native=x.source==='builtin';
      const title=native?x.title.replace('商业解说 · ',''):x.series||x.title;
      return `<button class="card template" data-act="detail" data-id="${i}" data-package="${h(x.packageId)}">
        <div class="poster">${native?poster(x):art(3,'本地导入')}<span class="poster-play">${icon('play')}</span></div>
        <div class="template-body"><div class="between"><h3>${h(title)}</h3>${native?'<span>'+x.size+' 组动效</span>':tag(x.level,x.level)}</div>
        <div class="template-meta"><b>${native?'#'+h(x.packageId):'已导入'}</b>
        ${native?(x.layouts.length===2?'横屏 · 竖屏':'原生竖屏'):h(x.mode==='ai-adapted'?'参考改编':'可预览')}
        ${icon('arrow')}</div></div></button>`;
    }).join('')||(effects.length?'':'<p class="empty">没有匹配的模板，试试其他关键词或画幅。</p>')}</div>`;
  if(!shelf.imports)$$('#library .template').forEach((card,i)=>wirePoster(card,rows[i]));
}
function poster(t){
  const strip=t.covers?.length?`<div class="poster-strip">${t.covers.map(b=>`<img src="${photo(b)}" alt="">`).join('')}</div>`:'';
  return strip+(Object.hasOwn(posterTimes,t.packageId)?'<video muted playsinline loop preload="metadata" aria-hidden="true"></video>':'');
}
function wirePoster(card,t){
  const video=card.querySelector('video');
  if(!video)return wireNativePoster(card,t);
  const mediaObserver=new IntersectionObserver(async([entry],observer)=>{
    if(!card.isConnected||!entry.isIntersecting)return;
    observer.disconnect();
    try{
      const r=await fetch('/media?'+new URLSearchParams({demo:t.packageId}),{headers:auth});
      if(!r.ok)throw Error('poster');
      const data=await r.blob();
      if(!card.isConnected)return;
      const src=URL.createObjectURL(data);
      shelf.cleanup.push(()=>{
        card.onpointerenter=card.onpointerleave=video.onloadedmetadata=null;
        video.pause();video.removeAttribute('src');video.load();
        URL.revokeObjectURL(src);
      });
      video.onloadedmetadata=()=>{video.currentTime=Math.min(video.duration*.88,posterTimes[t.packageId])};
      video.src=src;video.muted=true;
      const start=()=>{if(!matchMedia('(prefers-reduced-motion: reduce)').matches)video.play().catch(()=>{})};
      const stop=()=>{video.pause();if(video.readyState)video.currentTime=Math.min(video.duration*.88,posterTimes[t.packageId])};
      card.onpointerenter=start;card.onpointerleave=stop;
      if(card.matches(':hover'))start();
    }catch{if(card.isConnected&&!t.covers?.length)video.outerHTML=art(0,t.packageId)}
  },{rootMargin:'180px'});
  mediaObserver.observe(card);
  shelf.cleanup.push(()=>mediaObserver.disconnect());
}
// Portrait-only 3D template has no MP4. Mount its local preview only while hovered.
function wireNativePoster(card,t){
  let raf,frame,timer;
  const stop=()=>{
    clearTimeout(timer);cancelAnimationFrame(raf);
    frame?.remove();frame=null;
  };
  card.onpointerenter=()=>{
    if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    timer=setTimeout(async()=>{
      try{
        const {player}=await call('design',{unitId:t.packageId+':story-4',layout:'portrait'});
        if(!card.isConnected||!card.matches(':hover')||frame)return;
        frame=document.createElement('iframe');
        frame.sandbox='allow-scripts';frame.title='模板动态封面';frame.tabIndex=-1;
        card.querySelector('.poster').prepend(frame);
        mountMotionPreview(frame,player,()=>{
          const start=performance.now();
          function tick(now){
            if(!frame?.isConnected)return;
            frame.contentWindow.postMessage({type:'motion-demo:seek',time:((now-start)/1000)%(player.duration/60),continuous:true},'*');
            raf=requestAnimationFrame(tick);
          }
          raf=requestAnimationFrame(tick);
        });
      }catch{stop()}
    },240);
  };
  card.onpointerleave=stop;
  shelf.cleanup.push(stop);
}
async function ingest(file){
  if(!file)return;
  const msg=$('#importState');msg.textContent='正在校验与隔离试播…';
  const r=await call('import',{upload:await upload(file)});
  if(!msg.isConnected)return;
  const c=r.card;
  msg.innerHTML=tag(({imported:'导入成功',duplicate:'内容重复，已定位原包',quarantined:'已隔离'})[r.status],c?'ok':'warn')+' '+h(c?.title||r.reason)+' '+h(c?.capability.reasons.join(' · '));
  $('#import').value='';$('[name=query]').value='';
  if(c){
    const size=c.capability.viewport;
    if(size)$('[name=orientation]').value=size.width>size.height?'landscape':'portrait';
    shelf.imports=true;
  }
  await search();
}

// The app receives only locally compiled source. User values are always sent as data.
function mountMotionPreview(el,spec,ready){
  const script='window.motionUnits='+JSON.stringify(spec.units)+';\n'+spec.code+'\n'+spec.controller;
  el.onload=()=>{el.dataset.ready='true';ready()};
  el.srcdoc=`<!doctype html><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none';script-src 'nonce-${scriptNonce}';style-src 'unsafe-inline';img-src data:;connect-src 'none';base-uri 'none';form-action 'none'">
    <style>body{margin:0}#host{width:100vw;height:100vh;overflow:hidden}</style><div id="host"></div>
    <script nonce="${scriptNonce}">${script.replace(/<\/script/gi,'<\\/script')}<`+'/script>';
}

function entryValues(session,u){
  const values=session.edits[u.id]||{};
  return Object.fromEntries(u.params.map(p=>[p.key,values[p.key]??p.value]));
}
function partChanges(session,u){
  const values=session.edits[u.id]||{};
  return Object.fromEntries(u.params.filter(p=>values[p.key]!=null&&values[p.key]!==p.value)
    .map(p=>[p.key,values[p.key]]));
}
function packageChanges(s){
  const units=s.data.player.units;
  if(['07-A','07-B'].includes(s.template.packageId))return {byUnit:Object.fromEntries(units.map(u=>[u.id,partChanges(s,u)]))};
  return Object.assign({},...units.map(u=>partChanges(s,u)));
}

async function openSheet(i,layout=rows[i].layout){
  const template=rows[i];
  if(template.source==='import')return detail(i);
  const previous=sheet;
  if(!previous)shelf.scroll=window.scrollY;
  previous?.pause();
  const pending=call('design',{packageId:template.packageId,layout,sheet:true});
  const currentShelf=shelf;
  shelf.pending=pending;
  const data=await pending;
  if(currentShelf!==shelf||shelf?.pending!==pending)return;
  releasePosters();
  const {player:spec,parts,style}=data, {units}=spec;
  const key=template.packageId;
  const index=Math.max(0,parts.findIndex(p=>p.unitId===(previous?.part?.unitId||
    (shelf.query&&template.matches.length<template.size?template.matches[0]?.unitId:null))));
  if(!trialValues.has(key))trialValues.set(key,{});
  const s=sheet={template,data,layout,edits:trialValues.get(key),index,solo:false};
  const head=units[0];
  const palette=[...new Set([...(style.colors||[]).slice(0,2),...head.params.filter(p=>p.type==='color').map(p=>p.value),...(style.colors||[])])]
    .filter(c=>/^#[a-f0-9]{6}$/i.test(c)).slice(0,5);
  shell('motion',btn('returnTemplates','返回模板库','link','','left')+btn('board','导出整套模板','','series','down'));
  main.className='motion-sheet';
  main.innerHTML=`<div class="sheet-heading">
    <div><div class="row"><span class="code-id">#${key}</span><h1>${h(template.title)}</h1></div>
      <p>${h(data.notes)}</p></div>
    <div class="format">${data.layouts.length===1?tag('原生竖屏'):['portrait','landscape'].map(k=>
      btn('switchFormat',k==='portrait'?'竖屏 9:16':'横屏 16:9',k===layout?'chosen':'',k)).join('')}</div></div>
    <div class="sheet-grid">
      <section class="playlist"><h2>模板动效 <small>${units.length}</small></h2>
        <div class="playlist-list">${parts.map((p,j)=>`<button type="button" data-act="part" data-id="${j}" title="${h(p.title)}">
          ${p.thumb?`<img alt="" src="${photo(p.thumb)}">`:`<span class="num">${String(j+1).padStart(2,'0')}</span>`}
          <span><strong>${h(p.title)}</strong><small>${secondsLabel(units[j].frameCount)}<em></em></small></span></button>`).join('')}</div>
      </section>
      <section class="theater">
        <div class="between"><div class="format">${btn('mode','整套连播','chosen','all')+btn('mode','本段预览','','solo')}</div>
        <small>${head.width} × ${head.height} · 60 fps</small></div>
        <div class="viewbox"><iframe id="demo" title="模板实时预览" sandbox="allow-scripts" src="about:blank"
          style="aspect-ratio:${head.width}/${head.height}"></iframe></div>
        <div class="transport">${btn('playMotion','播放','','','play')}
        <input name="motionFrame" aria-label="播放位置" type="range" step="1" min="0" max="${spec.duration-1}">
        <output id="motionTime"></output>${btn('restartMotion','重播','link mini','','replay')}</div>
      </section>
      <section class="tuning"><div class="between"><h2>动效参数</h2>${btn('resetMotion','还原本段','link mini')}</div>
        <div id="motionFields"></div>
        <div class="apply-motion">${btn('use','用本段创作','primary','','arrow')}
          <div class="between">${btn('board','导出本段','link mini','unit','down')}
          ${state?btn('style','借用到当前项目','link mini'):btn('adapt','借用视觉规则','link mini')}</div>
        </div>
      </section>
    </div>
    <section class="sheet-style"><div><h2>视觉风格</h2><p>${h(data.typography)}</p></div>
      <div class="colors">${palette.map(c=>`<div><span style="background:${c}"></span>${c}</div>`).join('')}</div></section>
    <details class="style-spec"><summary>查看完整视觉规则 · style.json</summary><pre>${json(style)}</pre></details>`;
  window.scrollTo(0,0);
  for(const b of $$('[data-act=switchFormat]'))b.onclick=()=>{if(b.dataset.id!==layout)run(()=>openSheet(i,b.dataset.id))};
  startSheet(s);
}

function startSheet(s){
  const {player:spec,parts}=s.data,{units}=spec;
  const el=$('#demo'),bar=$('[name=motionFrame]'),button=$('[data-act=playMotion]'),time=$('#motionTime');
  const clips=$$('.playlist-list button'),fields=$('#motionFields');
  let raf,start,still=true,running=false,position=0,from=0,end=spec.duration,active=-1;
  const post=message=>el.contentWindow?.postMessage(message,'*');
  function pause(){
    running=false;cancelAnimationFrame(raf);
    button.innerHTML=icon('play')+'播放';
  }
  s.pause=pause;
  function syncValues(){
    post({type:'motion-demo:params',values:entryValues(s,units[active])});
  }
  function edited(){
    for(const [i,u] of units.entries())clips[i].querySelector('em').textContent=
      Object.keys(partChanges(s,u)).length?'已修改':'';
  }
  function selectPart(index){
    s.index=active=index;
    const u=units[index],p=s.part=parts[index];
    const values=entryValues(s,u);
    clips.forEach((b,i)=>b.setAttribute('aria-current',i===index?'true':'false'));
    const list=clips[index].parentElement, current=clips[index];
    if(current.offsetTop<list.scrollTop||current.offsetTop+current.offsetHeight>list.scrollTop+list.clientHeight)
      list.scrollTop=current.offsetTop-6;
    const matched=s.template.matches.find(m=>m.unitId===p.unitId);
    s.overflow=matched?.reasons.some(r=>['duration','cardinality','capacity-unverified'].includes(r));
    $('[data-act=use]').innerHTML=icon('arrow')+(s.overflow?'用规则改编':'用本段创作');
    const grouped=!!(p.entry?.requiresPrevious||p.exit?.requiresNext);
    fields.innerHTML=`<section><h3>${h(p.title)}</h3><p>${h(p.rule)}</p>
      ${grouped?'<small>创作时自动带入必要的承接镜头。</small>':''}
      ${s.overflow?'<small>当前数量或时长需重新编排。</small>':''}
      ${u.params.map(param=>input(param.key==='accent'&&!['07-A','07-B'].includes(u.pack)?'模板强调色 · 整套共用':param.label,
        'motion-'+param.key,values[param.key],param.type,'required data-key="'+h(param.key)+'" '+
        (param.maxLength?'maxlength="'+param.maxLength+'"':''))).join('')}</section>`;
    fields.scrollTop=0;
    for(const f of fields.querySelectorAll('input'))f.oninput=()=>{
      pause();
      const key=f.dataset.key;
      f.setCustomValidity(f.value.trim()?'':'请输入内容');
      if(key==='items'&&u.pack==='07-B'){
        const entries=f.value.split('、').map(x=>x.split(/[|｜]/).map(s=>s.trim()));
        if(entries.length<u.minItems||entries.length>u.maxItems||
           entries.some(row=>row.length>2||u.paired&&row.length!==2||row.some(s=>!s||[...s].length>16)))
          f.setCustomValidity('请填 '+u.minItems+'–'+u.maxItems+' 项。用顿号分隔条目，名称与附注用 | 分开，每栏 1–16 字。');
      }
      if(!f.checkValidity())return;
      const targets=key==='accent'&&!['07-A','07-B'].includes(u.pack)?units:[u];
      for(const target of targets)(s.edits[target.id]??={})[key]=f.value;
      syncValues();edited();
      const cue=p.fieldFrames?.[key];
      if(Number.isInteger(cue))draw(u.start+cue);
      if(targets===units)fields.querySelector('[data-act=restoreColor]').hidden=false;
    };
    if(!['07-A','07-B'].includes(u.pack)&&u.params.some(p=>p.key==='accent')){
      fields.insertAdjacentHTML('beforeend',btn('restoreColor','还原模板强调色','link mini'));
      const resetColor=fields.querySelector('[data-act=restoreColor]');
      resetColor.hidden=!s.edits[u.id]?.accent;
      resetColor.onclick=()=>{
        pause();
        for(const item of units)if(s.edits[item.id])delete s.edits[item.id].accent;
        selectPart(active);
      };
    }
    edited();syncValues();
  }
  function draw(f){
    position=Math.max(from,Math.min(f,end-1));
    const j=units.findIndex(u=>position<u.end);
    if(j!==active)selectPart(j);
    bar.value=position-from;
    time.textContent=((position-from)/60).toFixed(2)+' / '+secondsLabel(end-from);
    post({type:'motion-demo:seek',time:position/60,continuous:running});
  }
  function mode(solo,i=s.index){
    pause();s.solo=solo;still=true;
    const u=units[i];
    from=solo?u.start:0;end=solo?u.end:spec.duration;
    bar.max=end-from-1;
    for(const b of $$('[data-act=mode]'))b.classList.toggle('chosen',b.dataset.id===(solo?'solo':'all'));
    draw(u.start+Math.min(u.frameCount-1,parts[i].focus));
  }
  function tick(t){
    if(!running||!el.isConnected)return;
    const f=Math.floor((t-start)*.06);
    if(f!==position)draw(f);
    if(f>=end-1)pause();else raf=requestAnimationFrame(tick);
  }
  function play(){
    if(running)return pause();
    if(!fields.querySelector('input:invalid')){
      if(still||position>=end-1)draw(from);
      still=false;
      running=true;button.innerHTML=icon('pause')+'暂停';
      start=performance.now()-position/.06;raf=requestAnimationFrame(tick);
    }else fields.querySelector('input:invalid').reportValidity();
  }
  button.onclick=play;
  $('[data-act=restartMotion]').onclick=()=>{pause();draw(from);play()};
  $('[data-act=resetMotion]').onclick=()=>{
    pause();
    const u=units[active];
    const accent=s.edits[u.id]?.accent;
    delete s.edits[u.id];
    if(!['07-A','07-B'].includes(u.pack)&&accent)s.edits[u.id]={accent};
    selectPart(active);
    still=true;draw(u.start+parts[active].focus);
  };
  bar.oninput=()=>{pause();still=false;draw(from+Number(bar.value))};
  for(const [j,b] of clips.entries())b.onclick=()=>mode(true,j);
  for(const b of $$('[data-act=mode]'))b.onclick=()=>{
    if(b.dataset.id==='all'){mode(false,0);draw(0)}
    else mode(true);
  };
  new ResizeObserver(([entry],observer)=>{
    if(!el.isConnected)return observer.disconnect();
    const {height,width}=entry.contentRect;
    el.style.width=Math.min(width,height*units[0].width/units[0].height)+'px';
  }).observe(el.parentElement);
  mode(false);
  mountMotionPreview(el,spec,()=>{syncValues();draw(position)});
}

async function useSheet(action){
  const s=sheet;
  s.pause();
  const invalid=$('#motionFields input:invalid');
  if(invalid)return invalid.reportValidity();
  const u=s.data.player.units[s.index],part=s.part;
  const key={source:'builtin',packageId:s.template.packageId,unitId:part.unitId,title:part.title,layout:s.layout};
  if(action==='style')return edit('style',{design:key,nodeId:null});
  const result=await call('design',key);
  if(sheet!==s||part!==s.part)return;
  design=result;
  key.motionParams=Object.assign({},...design.player.units.map(item=>partChanges(s,item)));
  createForm(key,action==='use'&&!s.overflow);
}
