'use strict';
const $=q=>document.querySelector(q), $$=q=>[...document.querySelectorAll(q)];
const main=$('main'), modal=$('dialog'), auth={Authorization:'Bearer '+token};
const h=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const json=x=>h(JSON.stringify(x,null,2));
const paths={
  find:'M20 20l-5-5 M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0',
  replay:'M3 11A9 9 0 1 1 6 19M3 4v7h7',pause:'M9 5v14M15 5v14',left:'M20 12H4m7-7-7 7 7 7',
  tune:'M3 7h5m4 0h9M8 5h4v4H8zM3 17h10m4 0h4M13 15h4v4h-4z',
  home:'M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v10H3z M3 10h18',
  motion:'m12 3 10 5-10 5L2 8z M2 12l10 5 10-5 M2 16l10 5 10-5',
  edit:'M3 4h18v16H3z M3 8h18 M3 16h18 M9 4v4 M15 4v4 M9 16v4 M15 16v4',
  tasks:'M9 5h12M9 12h12M9 19h12M2 4l2 2 3-3M2 11l2 2 3-3M2 18l2 2 3-3',
  plus:'M12 5v14M5 12h14', arrow:'M4 12h16m-6-6 6 6-6 6',
  upload:'M12 16V3m-6 6 6-6 6 6 M4 14v6h16v-6',down:'M12 3v13m-6-6 6 6 6-6M4 16v5h16v-5',
  back:'M9 4 3 10l6 6 M3 10h10a7 7 0 0 1 7 7v2',next:'m15 4 6 6-6 6M21 10H11a7 7 0 0 0-7 7v2',
  play:'m6 4 14 8-14 8z',x:'M6 6l12 12M18 6 6 18',lock:'M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3M12 14v3',
  clock:'M12 7v5l3 2 M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0'
};
const icon=k=>paths[k]?`<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[k]}"/></svg>`:'';
const btn=(act,text,cls='',id='',ic='',off=false)=>`<button type="button" data-act="${act}" data-id="${h(id)}" class="${cls}" ${off?'disabled':''}>${icon(ic)}${h(text)}</button>`;
const tag=(x,cls='')=>`<span class="badge ${cls}">${h(x)}</span>`;
const input=(label,name,value='',type='text',attr='')=>`<label>${h(label)}<input aria-label="${h(label)}" type="${type}" name="${h(name)}" value="${h(value)}" ${attr}></label>`;
const fmt=f=>`${String(Math.floor(f/3600)).padStart(2,'0')}:${String(Math.floor(f/60)%60).padStart(2,'0')}.${String(f%60).padStart(2,'0')}`;
const get=n=>$('[name="'+n+'"]')?.value;
let project, pid, rid, state, page='home', list=[], rows=[], selectedDesign=null, design, jobs, selected='heading', frame=0, view='逐字稿',busy=0,toastTimer,abortStream, problem,urls=[],draftTimer;
const names={home:'项目中心',motion:'Motion 工作室',edit:'视频工作室',tasks:'任务与交付'};
function toast(msg){
  const el=$('#toast');(modal.open?modal:document.body).append(el);el.textContent=msg;
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.textContent='',5200);
}
function close(){
  modal.querySelectorAll('video,audio').forEach(v=>v.pause());
  document.body.append($('#toast'));modal.close();modal.innerHTML='';
  urls.forEach(u=>URL.revokeObjectURL(u));urls=[];
}
function dialog(title,body,wide=false){
  if(transport?.playing)transport.stop();
  close();modal.className=wide?'wide':'';
  modal.innerHTML=`<div class="between bar"><h2>${h(title)}</h2>${btn('close','关闭','link mini','','x')}</div>${body}`;
  modal.showModal();
}
modal.oncancel=e=>{e.preventDefault();close()};
async function run(fn){
  busy++;$('#busy').hidden=false;
  try{return await fn()}catch(e){toast(e.message)}finally{busy--;$('#busy').hidden=!busy}
}
async function call(action,d={},file){
  const ext=file?'?ext='+encodeURIComponent('.'+file.name.split('.').at(-1).toLowerCase()):'';
  const r=await fetch('/api/'+action+ext,{method:'POST',headers:{...auth,'Content-Type':file?'application/octet-stream':'application/json'},body:file||JSON.stringify(d)});
  const obj=await r.json();if(!r.ok)throw Error(obj.error);return obj;
}
const api=(a,d={})=>call(a,{pid,rid,...d});
const upload=async file=>(await call('upload',{},file)).upload;
async function blob(q,owner){
  const r=await fetch('/media?'+new URLSearchParams({pid,...q}),{headers:auth});
  if(!r.ok)throw Error((await r.json()).error);
  const data=await r.blob();
  if(owner&&!owner.isConnected)return;
  const url=URL.createObjectURL(data);urls.push(url);return url;
}
function shell(target,actions=''){
  if(gesture){clearTimeout(gesture.timer);gesture=null}
  transport?.dispose();transport=null;
  if(target!=='motion')clearMotion();
  page=target;
  document.title=target==='motion'?'Aqin · Motion 工作室':'Aqin · 视频工作台';
  $('nav').innerHTML=Object.keys(names).map((k,i)=>(i===0?'<div class="sep">工作空间</div>':i===3?'<div class="sep">审片与输出</div>':'')+
    btn('nav',names[k],page===k?'active':'',k,k)).join('');
  const location=target==='edit'?btn('nav','返回项目中心','link','home','left'):icon(target)+h(names[target]);
  $('#crumb').innerHTML=location+(project&&target!=='home'?`<span>/</span><b class="ellipsis">${h(project.info.name)}</b> ${tag(rid)}`:'');
  $('#actions').innerHTML=actions;main.className=target==='edit'?'editing':'';
}
const hero=`<svg viewBox="0 0 520 278" fill="none" aria-hidden="true">
<defs><pattern id="dots" width="17" height="17" patternUnits="userSpaceOnUse"><circle cx="3" cy="3" r="1.25" fill="#386953" opacity=".21"/></pattern>
<linearGradient id="leaf" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#176654"/><stop offset="1" stop-color="#114136"/></linearGradient>
<filter id="shadow" x="-50%" y="-50%" width="220%" height="230%"><feDropShadow dx="4" dy="12" stdDeviation="10" flood-color="#134238" flood-opacity=".2"/></filter></defs>
<rect x="22" width="494" height="280" fill="url(#dots)"/>
<path d="M-20 211C60 230 70 140 146 154S375 200 542 39" stroke="#40866a" stroke-dasharray="6 6" stroke-width="1.8"/>
<g transform="rotate(11 328 126)" filter="url(#shadow)">
<rect x="212" y="37" width="209" height="149" rx="16" fill="#eaff97" stroke="#fff" stroke-width="2"/>
<path d="M242 68h145M242 81h80" stroke="#90ae59" stroke-width="5" stroke-linecap="round"/></g>
<g transform="rotate(-9 245 148)" filter="url(#shadow)">
<rect x="98" y="58" width="247" height="158" rx="20" fill="url(#leaf)"/>
<g stroke="#92d3a3" opacity=".45"><circle cx="219" cy="138" r="66"/><circle cx="219" cy="138" r="53"/><circle cx="219" cy="138" r="41"/></g>
<path d="M116 99V78h22 M306 78h21v21 M116 172v22h22M306 194h21v-22" stroke="#c5ebc8" stroke-width="2"/>
<path d="M206 115Q206 109 212 113L246 134Q251 138 245 142L212 163Q206 166 206 160Z" fill="#dcff76"/></g>
<g transform="rotate(5 358 187)" filter="url(#shadow)"><rect x="257" y="150" width="190" height="76" rx="14" fill="white"/>
${Array.from({length:33},(_,i)=>`<rect x="${274+4.8*i}" y="${188-3-18*Math.sin(i*.55)**2*Math.cos(i*.16)**2}" width="3" height="${6+36*Math.sin(i*.55)**2*Math.cos(i*.16)**2}" rx="1.5" fill="${i<18?'#369473':'#b5cec0'}"/>`).join('')}
<path d="M358 155v64" stroke="#255240" stroke-width="2"/><circle cx="358" cy="158" r="4" fill="#255240"/></g>
<path d="M100 21q0 25 24 26-24 1-24 26-1-25-25-26 24-1 25-26M444 102q0 13 14 14-14 1-14 15-1-14-15-15 14-1 15-14" fill="#338264"/></svg>`;
function art(i,label){
  const set=[['#dce7ff','#3b54d5','#a5b9ff'],['#ffe3c7','#e56b3b','#ffad64'],['#242d40','#bad2f9','#6175b0'],['#dbf3e6','#286e5d','#92d7ab']][i%4];
  const [bg,a,b]=set;
  const shapes=[
   Array.from({length:5},(_,k)=>`<rect x="${94+k*29}" y="25" width="58" height="86" rx="13" opacity="${.35+.16*k}" transform="rotate(${-30+15*k} ${123+k*29} 88)" fill="${a}" stroke="${bg}" stroke-width="2"/>`).join('')+'<circle cx="224" cy="78" r="13" fill="white"/>',
   `<path d="M50 71h230" stroke="${a}" stroke-dasharray="4 6"/><g fill="${a}"><circle cx="130" cy="73" r="43"/><rect x="150" y="30" width="81" height="81" rx="14" fill="${b}" transform="rotate(18 191 70)"/><path d="M154 91l70-33-18 52z" fill="#fffadc"/><circle cx="250" cy="34" r="10"/></g>`,
   Array.from({length:5},(_,k)=>`<path d="m180 ${10+k*14} 79 28-79 29-79-29Z" fill="${k===0?a:b}" stroke="${a}" stroke-width="1.6" fill-opacity="${1-k*.2}"/>`).reverse().join(''),
   `<circle cx="167" cy="70" r="52" fill="${b}"/><path d="M75 70h34q36 0 49-25t42 0 42 0 32 7M75 70h34q36 0 49 25t42 0 42 0 32-7" stroke="${a}" fill="none" stroke-width="9" stroke-linecap="round"/>`
  ];
  return `<div class="art"><svg viewBox="0 0 350 140"><rect width="350" height="140" fill="${bg}"/>${shapes[i%4]}</svg>${tag(label)}</div>`;
}
function projects(q=''){
  const filtered=list.filter(x=>x.name.toLowerCase().includes(q.toLowerCase()));
  $('#projects').innerHTML=filtered.map((x,i)=>`<article class="project">
    <div class="between">${icon('home')}${tag(x.head||'未确认')}</div>
    <div><h3>${h(x.name)}</h3><small>${h(x.path)}</small></div>
    ${x.unavailable?tag('目录不可用','warn'):`<div class="between"><small>${x.deliveries} 次交付</small><div>${btn('history','版本','mini',x.projectId)} ${btn('open','打开','mini primary',x.projectId,'arrow')}</div></div>`}
  </article>`).join('')||'<p>未找到匹配的项目</p>';
}
async function home(){
  shell('home',btn('new','新建项目','mini','','plus')+
    btn('polishShelf','实景精修动效','mini','','motion')+
    btn('autoCut','口播自动成片','primary','','upload'));
  const r=await call('list');list=r.projects;$('#root').textContent=r.root;
  if(page!=='home')return;
  main.innerHTML=`<div class="between"><div><h1>项目中心</h1><p>管理本地工程、编辑版本和交付记录</p></div>
    ${list.length?'<input id="find" class="find" type="search" placeholder="查找项目…">':''}</div>
    ${list.length?'<div class="grid section" id="projects"></div>':`<section class="hero"><article>
    <span class="eyebrow">AQIN &nbsp; / &nbsp; VIDEO STUDIO</span><h2>从一段口播开始</h2>
    <p>导入口播和逐字稿，把每句话变成可编辑的分镜。</p>${btn('new','导入口播','dark','','upload')}</article>${hero}</section>`}
    <div class="between section"><h2>从 Motion 开始</h2>${btn('nav','浏览设计库','link','motion','arrow')}</div>
    <div class="thirds">${[['01-B','连续形变','现代图文'],['02-B','纸面聚合','纸面叙事'],['03-A','多屏展陈','深色 3D']].map(([k,t,desc],i)=>
      `<button class="card" data-act="series" data-id="#${k}">${art(i,'#'+k)}<div class="between"><div><h3>${t}</h3><small>${desc}</small></div>${icon('arrow')}</div></button>`).join('')}</div>`;
  if(list.length){projects();$('#find').oninput=e=>projects(e.target.value)}
}
async function polishShelf(filter=''){
  let {units}=await call('polishCatalog');
  if(filter)units=units.filter(u=>filter.split(',').includes(u.unitId));
  dialog('实景精修 · 动效库',`<div class="between"><p>按口播和素材自动选用。示例图片为演示图，横竖屏分别排版。</p>
    ${btn('autoCut','用口播创作','primary','','upload')}</div>
    <div class="polish-shelf">${units.map(u=>`<article>
      ${u.cover?`<img src="data:image/jpeg;base64,${u.cover}" alt="${h(u.title)} 示例">`:''}
      <div><strong>${h(u.title)}</strong> ${tag(u.level,u.level==='L3'?'ok':'warn')}
      <p>${h(u.intent)}</p><small>${u.requiresVoice?'原声真人':u.cardinality.media.join('–')+' 项素材'} · ${u.minFrames/60}–${u.maxFrames/60} 秒</small></div>
    </article>`).join('')}</div>`,true);
}
function autoForm(){
  dialog('口播自动成片',`<form id="autoForm">
    <p>识别口播，按台词安排真人、实拍与动效。原声完整保留，生成可编辑工程和 MP4。</p>
    ${input('口播视频','voice','','file','required accept="video/*"')}
    <div class="pair">${input('项目名称','name','','text','placeholder="默认沿用视频名"')}
      <label>剪辑方式<select name="mode"><option value="polish">实景精修 · 自动匹配</option><option value="cinema">导演精修 · 视觉选片与分镜</option><option value="standard">标准剪辑</option></select></label>
    </div>
    <div id="crewTarget" hidden>
      ${input('七角色审片 · 规则分门槛','qualityTarget',85,'number','min="1" max="100" required disabled')}
      <small>编导 → 导演 → 素材、设计、动效并行 → 剪辑 → 审片。未达标会保留工程，暂停导出。</small>
    </div>
    <details id="footagePanel"><summary>实拍素材与来源 · 可选</summary>
      <p>默认按台词匹配已保存的同主体素材。没有合适素材时用真人或图解，保留原声。</p>
      ${input('主体或品牌','subject','','text','maxlength="72" placeholder="留空时按口播里的名称匹配"')}
      <label><input type="checkbox" name="library" checked> 匹配本机已保存素材</label>
      ${input('本期照片或短视频','cutaways','','file','multiple accept=".png,.jpg,.jpeg,.webp,.mp4,.mov,.webm,.mkv"')}
      <div id="cutawayList"></div>
      <label><input type="checkbox" name="remember"> 按主体保存上传的实拍，供后续口播使用</label>
      ${input('公开产品或活动页面','sourcePage','','url','placeholder="https://…  仅访问填写的页面及相关媒体"')}
      <small>不会上传口播。公开页面只作素材候选，发布前请核实画面、型号和授权。可在分镜中查看来源。</small>
    </details>
    <label>配乐<select name="audio">
      <option value="score">原创轻配乐 · Night Notes</option>
      <option value="keep">保留已有混音，不叠加配乐</option>
      <option value="track">选用本地音乐</option>
      <option value="none">无需配乐</option></select></label>
    ${input('本地音乐','music','','file','accept="audio/*"')}
    <details><summary>校正过的字幕与导出选项</summary>
      ${input('使用 SRT 代替自动转写','srt','','file','accept=".srt"')}
      <label><input name="draft" type="checkbox"> 先生成工程，暂不导出</label>
    </details>
    <div class="between mt"><small id="autoStatus">本机处理，原视频保留。请复核人名、品牌和数字。</small>
      <button class="primary" type="submit">开始制作</button></div>
    </form>`);
  const f=$('#autoForm'),controls=f.elements;
  controls.mode.onchange=()=>{
    const skip=controls.mode.value==='standard';
    controls.qualityTarget.disabled=$('#crewTarget').hidden=controls.mode.value!=='cinema';
    $('#footagePanel').hidden=skip;
    $$('#footagePanel input,#footagePanel select').forEach(x=>x.disabled=skip);
  };
  controls.cutaways.onchange=()=>{
    const files=[...controls.cutaways.files];
    if(files.length>32){controls.cutaways.value='';$('#cutawayList').replaceChildren();return toast('每次最多 32 个附加素材')}
    const roles={auto:'按名称识别',product:'产品',part:'独立部件',operation:'操作录屏',event:'活动现场',design:'草图设计',brand:'品牌标志',camera:'拍摄'};
    $('#cutawayList').innerHTML=files.map((file,i)=>`<div class="cutaway-row">
      ${input('匹配词','tag'+i,file.name.replace(/\.[^.]+$/,''),'text','maxlength="140"')}
      <label>用途<select name="role${i}">${Object.entries(roles).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></label>
      ${file.type.startsWith('video/')?input('入点（秒）','in'+i,'0','number','min="0" step="0.01"'):'<small>图片</small>'}
      </div>`).join('');
  };
  controls.audio.onchange=()=>{
    const use=controls.audio.value==='track';
    controls.music.closest('label').hidden=!use;
    controls.music.required=use;
  };
  controls.audio.onchange();
  f.onsubmit=ev=>{
    ev.preventDefault();
    const button=f.querySelector('button[type=submit]'),status=$('#autoStatus');
    if(button.disabled)return;
    button.disabled=true;
    run(async()=>{
      try{
        const d=Object.fromEntries(new FormData(f)),uploads={},footage={};
        const polish=d.mode!=='standard';
        if(polish&&d.remember&&!d.subject.trim())throw Error('保存到本机素材库前请填写主体或品牌');
        status.textContent='正在导入本期素材…';
        for(const k of ['voice','music','srt']){
          if(k==='music'&&d.audio!=='track')continue;
          if(d[k]?.size)uploads[k]=await upload(d[k]);
        }
        if(polish)for(const [i,file] of [...controls.cutaways.files].entries()){
          const k='cutaway'+i;
          uploads[k]=await upload(file);
          footage[k]={label:d['tag'+i],role:d['role'+i],source:file.name,start:Math.round(Number(d['in'+i]||0)*60)};
        }
        status.textContent='正在听写、分镜和匹配素材，请保持窗口打开…';
        const data=await call('create',{autoCut:true,uploads,keepMix:d.audio==='keep',noMusic:d.audio==='none',
          qualityTarget:Number(d.qualityTarget||85),
          polish,cinema:d.mode==='cinema',footage,subject:d.subject||'',localLibrary:!!d.library,rememberFootage:!!d.remember,sourcePage:d.sourcePage?.trim()||'',
          name:d.name.trim()||d.voice.name.replace(/\.[^.]+$/,'')||'口播视频'});
        close();setProject(data,true);
        if(data.crewStatus?.blocked){editor();return crewDialog()}
        if(d.draft)return editor();
        try{await api('export');await tasks();toast('工程已保存，正在检查和导出')}
        catch(e){editor();throw e}
      }finally{button.disabled=false;status.textContent='本机处理，原视频保留。'}
    });
  };
}

function createForm(key=null,reuse=false){
  selectedDesign=key;
  dialog('新建项目',`<form id="newForm">
    ${key?tag('引用设计 · '+key.title,'ok'):tag('内置基础组件 · 任务分流')}
    <div class="pair">${input('项目名称','name','','text','required placeholder="例如 本期业务简报"')}
    <label>画幅<select name="layout"><option value="portrait">竖屏 9:16</option><option value="landscape">横屏 16:9</option></select></label></div>
    ${reuse?`<p>完整镜头 · ${design.player.duration} 帧。口播支持 ${design.player.minFrames}–${design.player.maxFrames} 帧，60 fps。</p>
      <label><input type="checkbox" name="silentSample"> 创建静音样片，先看原版动作与当前参数</label>`:''}
    <div id="material">
    <div class="pair">${input('口播媒体','voice','','file','required accept="audio/*,video/*"')+input('证据录屏（可选）','screen','','file','accept="video/*,image/*"')}</div>
    <label>逐字稿 · ${reuse?'无时间码按字数估时，请复核':'每行一个分镜'}<textarea name="transcript" required placeholder="粘贴原文，按行初分时间，稍后可微调"></textarea></label>
    <div class="pair" id="lanesForm">${input('分镜标题','title','任务分流','text','required')+input('任务类别 · 用逗号分隔','labels','','text','required placeholder="客服，库存"')}</div>
    <div class="pair">${input('配乐（可选）','music','','file','accept="audio/*"')}<label><input type="checkbox" name="noMusic"> 本期无需配乐</label></div></div>
    <div class="between"><small>素材仅保存在当前工作区。缺少录屏时使用示意标记。</small><button class="primary" type="submit">生成分镜</button></div>
    </form>`);
  if(key?.layout)$('[name=layout]').value=key.layout;
  if(reuse){
    $('#lanesForm').remove();
    const text=$('[name=transcript]');
    text.required=false;
    text.closest('label').insertAdjacentHTML('beforebegin',
      '<label>校正字幕（优先）<input type="file" name="srt" accept=".srt"></label>'+
      '<label><input type="checkbox" name="speechRecognition">未选 SRT 时自动转写原声</label>');
    const cues=design.player.cueOptions||[];
    if(cues.length)$('#material').insertAdjacentHTML('beforeend',
      '<details><summary>动作落点 · 填整段口播的第几帧，留空保留原编排</summary>'+
      cues.map((c,i)=>`<label>${h(c.id)}<input id="beat${i}" type="number" min="0" placeholder="原动作帧 ${c.frame}"></label>`).join('')+'</details>');
    if(design.player.mediaSlots?.length){
      $('[name=screen]').closest('label').remove();
      const list=design.player.mediaSlots;
      $('#material').insertAdjacentHTML('beforeend',list.map((s,i)=>
        `<fieldset><legend>${h(s.slot)} · ${h(s.role)}${s.required?"":"（可用内置纹理）"}</legend>
        <input type="file" id="ev${i}" ${s.kind==='wall-sprites'?'multiple accept="image/*"':'accept="image/*,video/*"'}>
        ${s.kind==='wall-sprites'?`<small>至少 ${s.minimum} 张</small>`:'<label>入点帧<input type="number" min="0" id="off'+i+'" value="0"></label>'}
        <label>主体标识（同一主体跨镜填写相同名称）<input id="ent${i}" maxlength="128"></label></fieldset>`).join(''));
      $('#newForm .between small').textContent='缺少证据只可试稿。序列可用实拍视频或静帧，视频需覆盖所在镜头。';
    }
    if(key.packageId==='07-A'){
      $('[name=screen]').closest('label').remove();
      $('#newForm .between small').textContent='全画面三维动效。口播视频仅取音轨，字幕按行初分，请核对时机。';
    }
    if(key.packageId==='07-B'){
      const u=design.player.units[0],file=$('[name=screen]');
      if(u.id==='quote'){
        file.closest('label').firstChild.textContent='画框素材（默认使用口播画面）';
      }else{
        file.accept='image/png,image/jpeg,image/webp';
        file.multiple=u.multiple;
        file.closest('label').firstChild.textContent=u.multiple?'按条目顺序选图（可多选）':'本期图片（可选）';
      }
      $('#newForm .between small').textContent='未绑定图片时使用矢量示意。原片中的商标、人物与商品不会带入新工程。';
    }
    for(const o of $('[name=layout]').options)o.disabled=o.value!==key.layout;
    $('[name=silentSample]').onchange=e=>{
      $('#material').hidden=e.target.checked;
      for(const f of $$('#material input,#material textarea'))f.disabled=e.target.checked;
    };
  }
  $('#newForm').onsubmit=ev=>{
    ev.preventDefault();const f=ev.target;
    run(async()=>{
      const d=Object.fromEntries(new FormData(f));d.uploads={};d.noMusic=!!d.noMusic;
      if(reuse&&!d.silentSample&&design.player.mediaSlots?.length){
        d.evidence={};
        for(const [i,s]of design.player.mediaSlots.entries()){
          const uploads=[];
          for(const [j,file]of [...$('#ev'+i).files].entries()){
            const id='slot_'+i+'_'+j;
            d.uploads[id]=await upload(file);uploads.push(id);
          }
          d.evidence[s.slot]={uploads,entityId:$('#ent'+i).value,offset:Number($('#off'+i)?.value||0)};
        }
      }
      if(reuse&&key?.packageId==='07-B' &&!d.silentSample&&f.elements.screen.multiple){
        const images=Array.from(f.elements.screen.files);
        for(const [i,image] of images.entries())d.uploads['tile'+(i+1)]=await upload(image);
        delete d.screen;
      }
      if(reuse&&!d.silentSample){
        d.cueFrames={};d.speechRecognition=!!d.speechRecognition;
        for(const [i,c]of (design.player.cueOptions||[]).entries()){
          const value=$('#beat'+i).value;
          if(value!=='')d.cueFrames[c.id]=Number(value);
        }
      }
      for(const k of ['voice','screen','music','srt']){
        if(d[k]?.size)d.uploads[k]=await upload(d[k]);
        delete d[k];
      }
      const data=await call('create',{...d,design:selectedDesign,reuseMotion:reuse,silentSample:!!d.silentSample,
        motionParams:reuse?selectedDesign.motionParams:{}});
      close();setProject(data,true);editor();
    });
  }
}

// Imported design previews stay separate from the template shelf.
function motionControls(spec){
  const head=spec.units[0], tall=head.width<head.height;
  return `<div class="between"><small>原版动作 · ${head.width} × ${head.height} · 60 fps</small>
    <output id="motionTime"></output></div>
    <iframe id="demo" title="原版镜头预览" sandbox="allow-scripts" src="about:blank"
      style="display:block;aspect-ratio:${head.width}/${head.height};width:${tall?'min(100%, 23vh)':'100%'};margin:10px auto;border:0;border-radius:8px"></iframe>
    <div class="row">${btn('playMotion','播放','mini')}<input name="motionFrame" type="range" aria-label="镜头帧" min="0" max="${spec.units.at(-1).end-1}" value="${spec.focus}"></div>
    <div class="between mt"><b>调整参数</b>${btn('resetMotion','还原默认','link mini')}</div>
    ${spec.seriesView?`<select name="part" aria-label="定位完整镜头组">${spec.titles.map((t,i)=>`<option value="${i}">${i+1} · ${h(t)}</option>`).join('')}</select>`:''}
    <div id="motionFields" style="max-height:215px;overflow:auto;padding-right:8px">
    ${spec.units.map((u,i)=>`<section>${spec.units.length>1?tag(spec.titles[i]):''}
      ${u.params.filter(p=>!i||p.key!=='accent'||spec.seriesView).map(p=>input(p.label,'motion-'+p.key,p.value,p.type,
        'data-key="'+h(p.key)+'" '+(p.maxLength?'maxlength="'+p.maxLength+'"':''))).join('')}</section>`).join('')}</div>`;
}

function previewMotion(spec){
  const el=$('#demo'), bar=$('[name=motionFrame]'), button=$('[data-act=playMotion]'), time=$('#motionTime');
  const edits=selectedDesign.motionParams;
  const selector=$('[name=part]');
  const sections=$$('#motionFields section');
  if(selector)selector.onchange=()=>{
    const u=spec.units[+selector.value];
    pause();bar.value=u.start+Math.round(u.frameCount*.38);seek();
  };
  let running=false, start, previous;
  const send=data=>el.contentWindow?.postMessage(data,'*');
  const seek=()=>{
    if(selector){
      const i=spec.units.findIndex(u=>u.end>+bar.value);
      selector.value=i;sections.forEach((s,k)=>s.hidden=k!==i);
    }
    time.textContent=(bar.value/60).toFixed(2)+' / '+(spec.units.at(-1).end/60).toFixed(2)+' s';
    send({type:'motion-demo:seek',time:bar.value/60,continuous:running});
  };
  function pause(){running=false;button.textContent='播放'}
  function tick(t){
    if(!running||!el.isConnected)return;
    const next=Math.min(+bar.max,Math.floor((t-start)*.06));
    if(previous!==next){previous=next;bar.value=next;seek()}
    if(next>=+bar.max)pause();else requestAnimationFrame(tick);
  }
  button.onclick=()=>{
    if(running)return pause();
    if(bar.value===bar.max)bar.value=0;
    button.textContent='暂停';running=true;start=performance.now()-bar.value/.06;
    requestAnimationFrame(tick);
  };
  bar.oninput=()=>{pause();seek()};
  const fields=$$('#motionFields input');
  for(const f of fields){
    f.defaultValue=design.defaults?.[f.dataset.key]??f.defaultValue;
    f.value=edits[f.dataset.key]??f.defaultValue;
  }
  for(const field of fields)field.oninput=()=>{
    field.setCustomValidity(field.value.trim()?'':'请填写参数');
    if(!field.reportValidity())return;
    pause();
    const key=field.dataset.key;
    edits[key]=field.value;
    if(key==='accent')for(const f of fields)if(f.dataset.key===key)f.value=field.value;
    const u=spec.units.find(o=>o.params.some(p=>p.key===key));
    if(key!=='accent'&&(+bar.value<u.start||+bar.value>=u.end))bar.value=u.start+Math.floor(u.frameCount*.38);
    send({type:'motion-demo:params',values:edits});
    seek();
  };
  $('[data-act=resetMotion]').onclick=()=>{
    pause();bar.value=spec.focus;
    for(const f of fields){f.value=f.defaultValue;f.setCustomValidity('');delete edits[f.dataset.key]}
    Object.assign(edits,design.defaults||{});
    send({type:'motion-demo:params',values:Object.fromEntries(fields.map(f=>[f.dataset.key,f.value]))});seek();
  };
  mountMotionPreview(el,spec,()=>{send({type:'motion-demo:params',values:edits});seek()});
}

async function detail(i,seriesView=false,params={}){
  const {covers,...key}=rows[i];design=await call('design',{...key,seriesView});
  const builtin=!!design.player;
  const x=selectedDesign={...key,layout:design.player?.units[0].layout??key.layout,
    motionParams:{...design.defaults,...params}};
  const overflow=builtin&&x.reasons.some(r=>['duration','cardinality','capacity-unverified'].includes(r));
  dialog(x.title,`<div class="pair"><div>
    ${design.preview?(builtin?motionControls(design.player):
      `<img class="still" id="demo" alt="隔离预览"><small>断网沙箱 · 仅返回 PNG</small>
       <input type="range" name="demoFrame" min="0" max="${design.duration-1}" value="0">
       ${Object.entries(design.props).map(([k,v],i)=>input(k,'demoProp'+i,JSON.stringify(v))).join('')}
       ${btn('demo','刷新预览','mini')}`):'<div class="empty">仅参考资料 · 演示未通过或缺失</div>'}
    </div><div>${tag(builtin&&!overflow?'L2':x.level,x.level)} ${tag(builtin&&!overflow?'原速复用':x.mode==='ai-adapted'?'需改编':'合同内可复用')}
    ${builtin&&design.player.seriesSize>1?btn('seriesView',seriesView?'返回当前段落':'预览整个系列','mini',i):''}
    <p class="mt">${h(design.notes)}</p><p class="mt">推荐依据 · ${h(x.matched.join(' / '))}</p>
    <small>${h(x.reasons.join(' / '))} ${x.duration?'时长 '+x.duration.join('–')+' 帧':''}</small>
    <div class="wrap mt">${(design.style.colors||[]).filter(c=>/^#[a-f0-9]{6}$/i.test(c)).slice(0,8).map(c=>`<span title="${c}" class="swatch" style="background:${c}"></span>`).join('')}</div>
    <details><summary>style.json · 视觉规则</summary><pre>${json(design.style)}</pre></details>
    <details><summary>改编条件、入出场与声音尾部</summary><pre>${json(design.dependencies)}</pre></details>
    <details><summary>开放参数和来源版本</summary><pre>${json([design.editable,design.ref])}</pre></details>
    ${builtin?`<p class="mt">${h(design.player.rule)}</p>
     <p>完整编排 · ${seriesView?design.player.titles.length+' 组 · 按目录顺序展示':h(design.player.titles.join(' → '))}${design.player.tail?' · 尾部保留 '+design.player.tail+' 帧':''}</p>`+`<h3 class="mt">导出交互样式板 · motion.md.zip</h3>
      <div class="wrap mt">${btn('board','导出整个系列','mini','series')}${btn('board','只导出本段','mini','unit')}</div>`:''}
    <p>${seriesView?'系列预览可逐组调参，返回当前段落后可带入项目。':overflow?'当前数量或时长超出合同，可用视觉规则改编。':builtin?'原版复用会保留动作、画幅和当前参数。演示使用示意图，音效仅保留时间点。':design.native?'本期内容将绑定到已验证的分流组件。':'创作时引用设计资料和配色，用可编辑分流组件改编。'}</p>
    <div class="wrap mt">${seriesView?btn('seriesView','返回当前段落复用','primary',i):btn('use',overflow?'用规则改编':'用它创作','primary')+(builtin&&!overflow?btn('adapt','只借用视觉规则','mini'):'')+(state?btn('style','借用到当前项目'):'')}</div></div></div>`,true);
  if(design.preview){
    if(builtin)previewMotion(design.player);
    else{$('[name=demoFrame]').onchange=()=>run(demo);await demo()}
  }
}
async function demo(){
  const img=$('#demo'),props=Object.fromEntries(Object.keys(design.props).map((k,i)=>[k,JSON.parse(get('demoProp'+i))]));
  const r=await call('demo',{key:selectedDesign,frame:+get('demoFrame'),props});img.src='data:image/png;base64,'+r.png;
}
function setProject(data,reset=false){
  project=data;state=data.state;pid=data.info.projectId;rid=state?.revisionId||data.revisionId||data.info.headRevision;
  if(reset){remember.clear();selectionScene=null;subId=null;viewport.signature=false;resetTimeline();frame=0;selected='heading';view='逐字稿';problem=null;jobs=null;stream(pid)}
  if(state)frame=Math.min(frame,state.canvas.durationFrames-1);
}
async function stream(id){
  abortStream?.abort();const control=abortStream=new AbortController();
  while(!control.signal.aborted){
    try{
      const res=await fetch('/events?pid='+encodeURIComponent(id),{headers:auth,signal:control.signal});
      if(!res.ok)throw Error('SSE unavailable');
      const reader=res.body.pipeThrough(new TextDecoderStream()).getReader();
      let pending='';
      while(true){
        const {done,value}=await reader.read();if(done)break;
        pending+=value;let end;
        while((end=pending.indexOf('\n\n'))!==-1){
          const msg=JSON.parse(pending.slice(6,end));pending=pending.slice(end+2);
          if(pid!==id)return;
          const changed=JSON.stringify(jobs?.drafts)!==JSON.stringify(msg.drafts);
          const delivered=msg.jobs.some(j=>j.status==='completed'&&j.finished.includes('deliver')&&!jobs?.jobs.some(k=>k.id===j.id&&k.status==='completed'));
          jobs=msg;
          if(page==='edit')renderExportProgress();
          if(page==='tasks')renderJobs();
          if(changed||delivered){
            clearTimeout(draftTimer);draftTimer=setTimeout(async()=>{
              try{
                const base=rid,data=await api('open');
                if(base!==rid||pid!==id)return;
                project.drafts=data.drafts;project.deliveries=data.deliveries;
                if(page==='tasks')renderReview();
                if(page==='edit')exportStatus();
                if(page==='edit'&&$('#draftBadge'))$('#draftBadge').textContent='草稿 '+project.drafts.length;
              }catch{}
            },300);
          }
        }
      }
    }catch{if(!control.signal.aborted)await new Promise(r=>setTimeout(r,1400))}
  }
}
async function openProject(id,rev,history=false){
  const data=await call('open',{pid:id,rid:rev});
  setProject(data,true);
  if(!state)return missing();
  if(history)return historyDialog();
  editor();
}
function missing(){
  shell('home');
  main.innerHTML=`<h1>重新关联素材</h1><p>请选择摘要完全一致的原文件。旧版本将保持不变。</p>
    <div class="stack section">${project.missing.map((a,i)=>`<section class="panel"><b>${h(a.key)}</b><pre>SHA-256  ${h(a.sha256)}</pre>
      <input type="file" id="relink${i}">${btn('relink','校验并关联原文件','primary',i)}
      ${rid===project.info.headRevision&&a.missing&&a.key!=='narration'&&a.key!=='voice'?btn('recoverVisual','换成新画面素材…','mini',i):''}</section>`).join('')}</div>`;
}
function historyDialog(){
  const list=Object.keys(project.info.revisions).reverse();
  const milestone=id=>id===project.info.headRevision||id===list.at(-1)||project.deliveries.some(x=>x.revisionId===id);
  const item=id=>`<div class="panel"><div class="between"><b>${h(id)} ${id===project.info.headRevision?tag('当前版本','ok'):''}</b><div>${btn('snapshot','查看快照','mini',id)} ${btn('restore','另建版本恢复','mini',id)}</div></div>
     ${project.deliveries.filter(x=>x.revisionId===id).map(x=>deliveryLine(x)).join('')}</div>`;
  dialog('历史版本 · '+project.info.name,`<div class="stack"><h3>里程碑与已导出版本</h3>${list.filter(milestone).map(item).join('')}
    <details id="ordinary"><summary>普通微调记录</summary>${list.filter(id=>!milestone(id)).map(item).join('')}</details></div>`);
}
function deliveryLine(x){
  return `<div class="wrap mt">${tag(x.revisionId)}${btn('film','查看成片','mini',x.id,'play')}${btn('receipt','delivery-receipt.json','link mini',x.id)}${btn('snapshot','回溯快照','mini',x.revisionId)}
  ${tag(x.review?.decision==='accepted'?'人工通过':x.review?'退回修改':'待人工看听',x.review?'':'warn')}</div>`;
}

const flat=nodes=>nodes.flatMap(n=>[n,...flat(n.children||[])]);
const current=()=>state.scenes.find(s=>s.startFrame<=frame&&s.endFrame>frame);
const locked=(id,sub=id===selected?subId:null)=>state.locks?.some(l=>(!l.sceneId||l.sceneId===current().sceneId)&&(!l.nodeId||l.nodeId===id)&&(!l.subObjectId||l.subObjectId===sub));
const nodeName=n=>/^band[-0-9]/.test(n.nodeId)?'旧版字幕底板':/^mark[-0-9]/.test(n.nodeId)?'旧版强调条':n.overlay?'叠加素材':({editorial:'定制动效',polish:'精修动效',motion:'原版镜头',heading:'标题',subtitle:'字幕',record:'证据画面',presenter:'人物窗',lanes:'分流组',spine:'连接线',signal:'示意标记'}[n.nodeId]||n.text||n.nodeId);
const frozen=()=>rid!==project.info.headRevision;
function editor(){
  if(!state)return home();
  shell('edit',btn('undo','撤销','mini','','back',frozen()||!project.info.undo?.length)+btn('redo','重做','mini','','next',frozen()||!project.info.redo?.length)+
      btn('history','历史','mini',pid,'clock')+btn('audit','审片','mini')+crewButton()+
      btn('export','导出 MP4','primary','','down',project.crewStatus?.blocked));
  main.innerHTML=`<div class="editor"><div class="panel" id="script"></div>
    <div class="stage">${viewTools()}<div id="screen"><img alt="当前帧"></div></div><div class="panel" id="inspector"></div></div>
    <div id="timeline" class="panel timeline"></div>`;
  paint();
  renderExportProgress();
}
function renderExportProgress(){
  $('#exportProgress')?.remove();
  const job=jobs?.jobs.find(j=>j.metadata?.frames&&['queued','running'].includes(j.status));
  if(!job)return;
  const pct=Math.floor(100*(job.progress||0));
  $('#actions').insertAdjacentHTML('afterbegin','<button class="mini" id="exportProgress" data-act="nav" data-id="tasks">正在导出 '+h(job.metadata.revisionId)+' · '+pct+'%</button>');
}
function paint(){
  paintPanels();
  const s=current(),c=state.canvas;
  $('#timeline').innerHTML=`<div class="between"><div class="row"><b>时间轴</b><code id="time">${fmt(frame)} / ${fmt(c.durationFrames)}</code>
    <small id="liveState" role="status">正在载入当前工程</small><button hidden id="retryLive" data-act="retryLive">重试</button></div><div class="row">
    <input type="number" aria-label="当前帧" name="frame" min="0" max="${c.durationFrames-1}" value="${frame}" style="width:86px;padding:4px 8px">
    ${btn('playLive','播放当前编辑版（实时）','mini primary','','play')}
    ${btn('loopLive','循环本段','mini')}
    ${btn('playMaster','试听成片混音','mini')}
    ${btn('playScene','本段精确预览','mini')}
    ${btn('seam','接缝对比','mini')}
    <span id="exportStatus"></span></div></div>
    <div class="rail">${state.scenes.map((x,i)=>`<button data-act="jump" data-id="${x.startFrame}" class="${x===s?'active':''}" style="flex:${x.endFrame-x.startFrame}">${i+1} · ${h(flat(x.nodes).find(n=>n.type==='subtitle-layer')?.text||x.sceneId)}</button>`).join('')}</div>
    <input type="range" aria-label="剪后时间轴" min="0" max="${c.durationFrames-1}" value="${frame}" id="seek">
    <div id="sceneInfo"></div>`;
  $('#seek').oninput=e=>seek(+e.target.value,false,false);
  $('#seek').onchange=e=>seek(+e.target.value);
  $('[name=frame]').onchange=e=>seek(+e.target.value);
  exportStatus();
  timeline();
  updatePlayhead(frame,true);
  draw();
}
function exportStatus(){
  if(!$('#exportStatus'))return;
  const film=project.deliveries.find(x=>x.revisionId===rid);
  const previous=project.deliveries[0];
  $('#exportStatus').innerHTML=film?btn('film','成片 · '+film.revisionId,'mini',film.id,'play'):
    `<small>${previous?'已导出 '+h(previous.revisionId)+' · ':''}当前 ${h(rid)} 未导出</small>`;
}
function paintPanels(){
  recall();
  const s=current();
  $('#script').innerHTML=`<div class="tabs">${['逐字稿','分镜','画布','时间轴'].map(t=>btn('view',t,t===view?'active':'',t)).join('')}</div>
    ${frozen()?tag('历史快照 · 只读','warn'):''}
    <div class="between"><h3>${h(view)}</h3><button class="link mini" data-act="nav" data-id="tasks" id="draftBadge">草稿 ${project.drafts.length}</button></div>`+leftView(s);
  inspect();
}
function updatePlayhead(f,initial=false){
  const prior=current();
  frame=f;
  const s=current(),c=state.canvas;
  $('#time').textContent=fmt(f)+' / '+fmt(c.durationFrames);
  $('[name=frame]').value=f;
  $('#seek').value=f;
  movePlayhead(f);
  if(initial||prior!==s){
    if(!initial)paintPanels();
    $$('.rail button').forEach((el,i)=>el.classList.toggle('active',state.scenes[i]===s));
    $('#sceneInfo').innerHTML=`    <div class="between"><small>${c.width} × ${c.height} · ${h(s.sceneId)} · ${s.startFrame} – ${s.endFrame-1} 帧</small><small>◆ ${h(project.events.filter(x=>x.boundSceneId===s.sceneId).map(x=>x.outputFrame+' 帧 · '+x.boundTrackAnchor).join(' '))}</small></div>`;
  }
}
function leftView(s){
  const all=flat(s.nodes);
  const line=state.scenes.map((x,i)=>{
    const text=x.ownershipRefs.map(r=>state.contentEvidence.units.find(u=>u.id===r)?.text).join('');
    return `<div class="segment ${x===s?'selected':''}" data-act="jump" data-id="${x.startFrame}">
      <small>${String(i+1).padStart(2,'0')}　${fmt(x.startFrame)} – ${fmt(x.endFrame)}</small>
      <p>${h(text)}</p>${view==='分镜'?`${tag(({'original':'原创','direct-reuse':'直接复用','ai-adapted':'改编'}[x.productionMode]||'原创'))}
      <small>${h(x.directionNote||'')} ${h(x.designRefs?.map(r=>r.title).join(' '))}</small><code style="display:block">${h(x.ownershipRefs.join(' '))}</code>`:''}</div>`
  }).join('');
  const motion=all.find(n=>n.nodeId==='motion');
  const automatic=state.artDirection?.director?.schema==='aqin-autocut/1';
  if(automatic&&view==='逐字稿')return line+'<p>保留转写依据，可单独校对每条字幕。</p>'+
    all.filter(n=>n.type==='subtitle-layer').map((n,i)=>field('字幕 '+(i+1),'text',n.text,'text',n.nodeId)).join('');
  if(automatic&&view==='时间轴')return line+`<p>${h(s.directionNote)}</p>`+
    all.filter(n=>n.type==='subtitle-layer').map(n=>`<div class="field"><p>${h(n.text)}</p>
      <div class="pair">${input('起始帧','first-'+n.nodeId,s.startFrame+n.inFrame,'number')}
      ${input('结束帧（不含）','last-'+n.nodeId,s.startFrame+n.outFrame,'number')}</div>
      ${btn('captionTiming','应用时码','mini',n.nodeId,'',frozen()||locked(n.nodeId))}</div>`).join('');
  if(motion&&view==='时间轴')return line+`<pre>动作保护窗　${h(s.protectedMotionWindows.map(w=>w.startFrame+'–'+w.endFrame).join(' '))}</pre><p>本段沿用原版动作。时间轴以帧为单位，末帧与本段结尾对齐。</p>`;
  if(motion&&view==='逐字稿'){
    const captions=all.filter(n=>n.type==='subtitle-layer');
    return line+(captions.length?captions.map((n,i)=>field('字幕 '+(i+1),'text',n.text,'text',n.nodeId)).join(''):
      '<p class="mt">静音样片 · 可在属性面板调整原版镜头参数。选用真实口播时，请从 Motion 工作室重新创建项目。</p>');
  }
  if(view==='逐字稿')return line+`<div class="field"><small>原文保留，校对只修改字幕</small>
    ${field('字幕文字','text',all.find(n=>n.type==='subtitle-layer')?.text,'text','subtitle')}
    ${btn('cut','对比片头停顿','mini')} ${tag(state.repairMode==='basic'?'basic 已开启':'默认保留')}</div>`;
  if(view==='分镜')return storyTools(s)+footageSummary(s)+line+`<div class="field">
    ${state.scenes.map(x=>`<label><input type="checkbox" name="scope" value="${h(x.sceneId)}" ${(project.grant.length?project.grant.includes(x.sceneId):x===s)?'checked':''}> 授权 ${h(x.sceneId)}</label>`).join('')}
    ${Object.keys(state.assets||{}).map(k=>`<label><input type="checkbox" name="allow" value="${h(k)}"> 允许素材 ${h(k)}</label>`).join('')}
    <div class="wrap">${btn('grant','授权选区','primary mini')}${btn('revoke','撤销授权','mini')}</div><code>${h(project.path)}</code>
    <div class="wrap mt">${lockButton(null,'场景')}${motion?lockButton('motion','原版镜头'):automatic?'':lockButton('heading','标题')}${all.some(n=>n.nodeId==='subtitle')?lockButton('subtitle','字幕'):''}${lockButton('brand','品牌色')}</div>
    <details><summary>引用设计与视觉规则</summary><pre>${json(state.designRefs)}</pre></details>
    ${motion||automatic?tag('已固定原生画幅 · '+(state.canvas.layout==='portrait'?'竖屏':'横屏')):btn('layout',state.canvas.layout==='portrait'?'切换横屏':'切换竖屏','mini')+btn('extract','提炼设计','mini')}</div>`;
  if(view==='时间轴'){
    const event=project.events.find(x=>x.boundSceneId===s.sceneId);
    return line+`<div class="field">${s!==state.scenes.at(-1)?input('结束帧（不含）','boundary',s.endFrame,'number')+btn('boundary','调整分镜区间','mini'):tag('末场与口播结尾对齐')}
    <pre>动作保护窗　${h(s.protectedMotionWindows?.map(w=>w.startFrame+'–'+w.endFrame).join(' '))}</pre>
    <label>音效跟随<select name="sound">${all.filter(n=>n.type==='card').flatMap(n=>['landed','start'].map(edge=>`<option ${event?.boundTrackAnchor===n.nodeId+'.'+edge?'selected':''} value="${h(n.nodeId)}.${edge}">${h(nodeName(n))} · ${edge==='start'?'入场':'落定'}</option>`)).join('')}</select></label>
    ${btn('sound','更新音效锚点','mini')}</div>`;
  }
  return '<small>'+h(s.sceneId)+' · 画布对象</small>'+all.map(objectTree).join('');
}
function lockButton(nid,title){
  const yes=state.locks?.some(l=>l.nodeId===nid&&l.sceneId===current().sceneId&&(l.subObjectId||null)===(nid?subId:null));
  return btn('lock',(yes?'解锁':'锁定')+title,'mini',nid||'','lock',frozen());
}
function inspect(){
  const all=flat(current().nodes),n=all.find(x=>x.nodeId===selected)||all[0];selected=n.nodeId;
  const comp=n.type==='component', media=n.type==='media-frame';
  let html=`<div class="between"><h3>属性</h3>${tag(comp?'Layer B':media?'整体媒体':'Layer A')}</div>
    <label>选中对象<select name="node">${all.map(x=>`<option value="${h(x.nodeId)}" ${x===n?'selected':''}>${h(nodeName(x))} · ${h(x.nodeId)}</option>`).join('')}</select></label>
    <div class="between"><small>${h(n.semanticRole)}</small>${lockButton(n.nodeId,'对象')}</div>`;
  if(problem)html+=`<div class="field bad">${h(problem.kind)} · 第 ${problem.frame} 帧<br>${h(problem.nodeId)} → ${h(problem.targetId||problem.container)}
    ${locked(problem.targetId)?tag('已锁定','warn'):''}</div>`;
  if(comp){
    if(n.nodeId==='motion'&&current().designRefs?.[0]?.packageId!=='07-A'){
      html+=`<div class="mt">${btn('projectBoard','导出本段设计 · motion.md.zip','mini')}
        <p>包含本段当前文案和强调色。口播、字幕和录屏不随包导出。</p></div>`;
    }
    const schema=project.schemas[n.component==='signal.mjs'?n.component:n.componentSha256+'.mjs'];
    const contract=project.subObjects?.[n.component==='signal.mjs'?n.component:n.componentSha256+'.mjs'];
    const child=subject(n);
    html+=contract?.length?'<p>'+(child?h(child.label):'组件参数')+'</p>':
      '<p>旧版组件 · 仅整体/参数编辑</p>'+btn('upgrade','预览升级','mini','','',frozen());
    if(child)html+=btn('node','返回组件','mini',selected);
    if(contract?.length&&!child)html+='<small>切换到画布可单独锁定、隐藏和调整组件内对象。</small>';
    html+=Object.entries(schema||{}).filter(([k,s])=>(!child||child.editableProps.includes(k))&&
      (!s.visibleWhen||Object.entries(s.visibleWhen).every(([key,v])=>(n.props[key]??schema[key]?.default)===v)))
      .map(([k,s])=>propField(k,s,n.props[k]??s.default)).join('');
  }else{
    if(['card','text','subtitle-layer'].includes(n.type))html+=field('文字','text',n.text);
    if(media)html+=field('取材起始帧','trimStartFrame',n.trimStartFrame,'number')+
      `<label><input type="checkbox" id="mark" ${n.isSchematic?'checked':''} ${locked(selected)||frozen()?'disabled':''}> 显示示意标记</label><small>${h(n.assetId||'未绑定证据')}</small>`;
    if(n.type==='presenter-window')html+='<p>跟随原始口播时间映射</p>';
    html+=['x','y','width','height','fontSize'].filter(k=>n[k]!=null&&!n.tracks?.[k]).map(k=>field(({width:'宽度',height:'高度',fontSize:'字号'})[k]||k.toUpperCase(),k,n.type==='subtitle-layer'?captionValue(n,k):n[k],'number')).join('');
    const caption=n.type==='subtitle-layer';
    if(caption&&!(state.runtimeCompat>=2)){
      html+='<p>此快照按旧规则显示白色字幕。</p>'+btn('upgradeColors','启用字幕颜色','mini','','',frozen());
    }
    for(const key of ['fill','color']){
      if(caption&&key==='color'&&!(state.runtimeCompat>=2))continue;
      const color=(caption?captionValue(n,key):n[key])??(caption&&key==='color'?'#FFFFFF':null);
      if(/^#[\da-f]{6}([\da-f]{2})?$/i.test(color))html+=field(key==='fill'?'填充':caption?'字幕文字颜色':'文字颜色',key,color,'color');
    }
    for(const [axis,keys] of Object.entries(n.tracks||{})){
      html+=`<div class="field"><b>${h(axis.toUpperCase())} 关键帧</b>
        ${keys.map(k=>`<div class="pair key">${input('帧','kf',k.frame,'number')+input('值','kv',k.value,'number','step="any"')}</div>`).join('')}
        ${btn('track','更新 '+axis.toUpperCase()+' 轨迹','mini',axis,'',locked(n.nodeId)||frozen())}</div>`;
    }
  }
  html+='<button id="toVisible" hidden data-act="toVisible" class="mini">跳到可见帧</button>';
  html+=extraTools(n)+transformPanel(n);
  if(n.standaloneAction){
    html+='<details><summary>借用五秒动作</summary><p>仅限独立原生轨迹。沿用本期对象和音效，使用全片配色，入场和出场各补 12 帧。目标场景至少 324 帧。</p>'+
      input('起始帧','first',0,'number')+btn('borrow','应用五秒选段','mini')+'</details>';
    if(current().actionDependencies)html+='<pre id="dependencies">'+json(current().actionDependencies)+'</pre>';
  }
  $('#inspector').innerHTML=html;
  $('[name=node]').onchange=e=>select(e.target.value);
  if($('#mark'))$('#mark').onchange=e=>run(()=>edit('set',{prop:'isSchematic',value:e.target.checked}));
}
function select(id,sub=null){
  selected=id;subId=sub;remember.set(current().sceneId,selection());
  if(view==='画布')$('#script').innerHTML=$('#script .tabs').outerHTML+'<h3>画布</h3>'+leftView(current());
  inspect();
  if(transport?.lastBoxes&&!transport.playing)showHits(transport.lastBoxes);
}
function seek(f,keep=false,refine=true){
  if(!Number.isInteger(f)||f<0||f>=state.canvas.durationFrames)return;
  if(gesture)finishTransform();
  if(transport?.playing)transport.stop();
  if(!keep)problem=null;
  updatePlayhead(f);
  transport?.request(f,refine);
}
function draw(){
  const el=$('#screen'),{width,height}=state.canvas;
  el.style.aspectRatio=width+'/'+height;
  const parent=el.parentElement;
  const resize=()=>{el.style.height=Math.min(parent.clientHeight*.94,parent.clientWidth*.94*height/width)+'px'};
  resize();const adjust=bindViewport(el);window.onresize=()=>{resize();adjust()};
  if(!transport){transport=new LiveStage(el,{pid,rid});bindTransforms(el)}
  else transport.progress();
  transport.request(frame,true);
}
let pendingEdit;
async function edit(kind,d={}){
  if(frozen())throw Error('历史版本只读，请先另建版本恢复');
  const offsets=[$('#inspector')?.scrollTop,$('#script')?.scrollTop,$('.scrollTracks')?.scrollLeft];
  const request=pendingEdit=api('edit',{kind,sceneId:current().sceneId,nodeId:selected,...d});
  let out;
  try{out=await request}finally{if(pendingEdit===request)pendingEdit=null}
  close();setProject(out);problem=null;editor();toast('已保存 · '+rid);
  if(kind==='set'||kind==='lock'){
    $('#inspector').scrollTop=offsets[0];$('#script').scrollTop=offsets[1];
    $('.scrollTracks').scrollLeft=offsets[2];
  }
}

const crewLabels={writer:'编导',director:'导演',footage:'素材师',design:'设计师',motion:'动效师',edit:'剪辑师',review:'审片师'};
function crewButton(){
  const status=project.crewStatus;
  if(!status)return '';
  const score=state.artDirection.director.crew.score;
  return btn('crewPanel','七角色审片 · '+(status.stale?'待复审':score+' 分'+(status.blocked?' 待改':'')),'mini');
}
function crewDialog(){
  const status=project.crewStatus,c=state.artDirection.director.crew;
  const issues=status.stale?[]:c.issues;
  const rows=issues.map(x=>`<div class="crew-issue">
    ${btn('cinemaSeek',fmt(x.frame),'mini',x.frame)}
    <div><b>${h(crewLabels[x.owner])} · ${h(x.reason)}</b><br><small>${h(x.action)}</small></div>
    ${tag(x.blocking?'阻断':x.axis+' −'+x.cost,'warn')}</div>`).join('');
  dialog('七角色审片 · '+rid,`
    <div class="between"><h3>${status.stale?'待复审':c.score+' / 100 · '+(status.blocked?'待返工':'规则通过')}</h3>
      <div>门槛 ${h(c.target)} 分　${btn('crewReview','定向修复并复审','primary','','',frozen())}</div></div>
    <p>${h(status.reason||'可进入导出检查。请连续看听成片，复核审美、事实与授权。')}</p>
    ${status.stale?'':`<div class="wrap">${Object.entries(c.axes).map(([axis,v])=>tag(axis+' '+v+'/20')).join('')}</div>
    <p>共 ${h(c.rounds)} 轮检查 · 全部分镜规则检查，最多四镜初次抽帧，返工另行复查。分数仅反映已检查项目。</p>
    ${state.artDirection.director.polish?.cinema?.cards?.[0]?.review?'<p>动态审美单独复核。点开分镜查看动作、空间和接镜提示，在成片原速及半速检查。</p>':''}`}
    ${rows}
    <h3>分工与交付</h3>
    <p>编导 → 导演 → 素材师、设计师、动效师并行 → 剪辑师 → 审片师</p>
    <div class="wrap">${Object.entries(crewLabels).map(([key,name])=>btn('crewDoc',name,'mini',key)).join('')}</div>
    <small>${status.stale?'下方记录来自上次审片。请先复审。': '选择角色查看交付记录，审片师记录包含逐轮对比。'}</small>
    <pre id="crewDoc" hidden></pre>
    <div class="between mt">${btn('cinemaBoard','查看分镜与抽帧','mini')}${btn('close','返回工程','mini')}</div>`,true);
}
async function cinemaBoard(){
  const report=state.artDirection?.director?.polish?.cinema;
  if(!report)return;
  const cards=state.scenes.map((scene,i)=>{
    const plan=report.cards?.[i]||{};
    const take=project.crewStatus?.stale?null:plan.review;
    return `<article class="cinema-card">
      <div class="between"><strong>${String(i+1).padStart(2,'0')} · ${h(plan.title||scene.directionNote||'口播')}</strong>
        ${btn('cinemaSeek',fmt(scene.startFrame),'link mini',scene.startFrame)}</div>
      <div class="cinema-still"><small>等待取帧</small></div>
      <p>${h(scene.nodes.filter(n=>n.type==='subtitle-layer').map(n=>n.text).join(' ')||plan.line||'')}</p>
      <small>${h(plan.entry||'切入')} → ${h(plan.exit||'切出')}</small><div class="cinema-note"></div>
      ${take?`<details><summary>动态复核 · ${h(take.focus)}</summary>
        <p>动作　${h(take.action)}</p><p>空间　${h(take.space)}</p>
        <p>${i?'接镜':'开场'}　${h(take.handoff.check)}</p>
        ${take.beat!=null?btn('cinemaSeek','定位动作 '+fmt(take.beat),'mini',take.beat):''}
        ${i?btn('cinemaSeek','切点前','mini',Math.max(state.scenes[i-1].startFrame,scene.startFrame-14)):''}
        </details>`:''}
    </article>`;
  });
  const notes=[...(report.repairs||[]).map(x=>'已调整 · '+x.no+' '+x.issue),...(report.issues||[]).map(x=>'待看 · '+x.no+' '+x.issue)];
  dialog('导演分镜与抽帧审片',`<p>${h(report.engine)}　·　检索 ${h(report.frames)} 帧　·　分离 ${h(report.layers)} 层</p>
    <p>按当前版本逐镜取帧。点击时间回到时间线。抽帧提示供取景复核，导出时另做全片检查。</p>
    ${notes.map(item=>tag(item,'warn')).join(' ')}
    <div class="cinema-board">${cards.join('')}</div>`,true);
  const elements=[...modal.querySelectorAll('.cinema-card')];
  for(const [index,el] of elements.entries()){
    if(!el.isConnected||!modal.open)return;
    const target=el.querySelector('.cinema-still');
    target.textContent='正在渲染…';
    try{
      const shot=await api('cinemaFrame',{index});
      if(!el.isConnected)return;
      const img=document.createElement('img');img.src='data:image/jpeg;base64,'+shot.image;img.alt='镜头 '+(index+1);
      target.replaceChildren(img);
      el.querySelector('.cinema-note').textContent=shot.issues.join(' · ')||'抽帧未见明显异常';
    }catch(err){target.textContent='本镜头预览失败 · '+err.message}
  }
}
function footageSummary(s){
  const report=state.artDirection?.director?.polish;
  if(!report)return '';
  const used=report.selected.filter(m=>m.startFrame===s.startFrame);
  return (report.cinema?btn('cinemaBoard','导演分镜与抽帧审片','primary mini'):'')+`<details open><summary>实景精修 · ${report.candidates} 项候选</summary>
    ${used.map(m=>`<p>${h(m.label)} · 入点 ${fmt(m.sourceIn)}<br><small>${h(m.source)}</small></p>`).join('')}
    ${report.needsReview?tag('公开页面素材请复核内容与授权','warn'):''}
    ${report.issues.map(x=>`<p>${h(x.label)} ${h(x.issue)}</p>`).join('')}
    <small>全部来源记录在工程 timeline/sources.json</small></details>`;
}
async function tasks(){
  if(!project){await home();toast('请先打开项目');return}
  shell('tasks',btn('nav','继续编辑','link','edit','edit')+btn('audit','检查快照')+crewButton()+
    btn('export','导出 MP4','primary','','down',project.crewStatus?.blocked));
  const target=pid,base=rid;
  const [queue,data]=await Promise.all([api('jobs'),api('open')]);
  if(page!=='tasks'||target!==pid||base!==rid)return;
  jobs=queue;project.drafts=data.drafts;project.deliveries=data.deliveries;
  main.innerHTML=`<div class="between"><h1>任务与交付</h1>${btn('budget','预算设置')}</div>
      ${state?.artDirection?.director?.polish?.needsReview?tag('使用了公开页面素材，发布前请核实画面和授权','warn'):''}
    <div class="pair section"><div><div id="jobs"></div></div><div id="reviews"></div></div>`;
  renderJobs();renderReview();
}
const stages={audit:'确定性审计',review:'审片检查',capture:'逐帧渲染',mix:'侧链混音',deliver:'合成与交付'};
const statuses={queued:'排队中',running:'执行中',cancelling:'取消中',completed:'已完成',cancelled:'已取消',failed:'失败','over-budget':'超出预算'};
function renderJobs(){
  if(!$('#jobs')||!jobs)return;
  $('#jobs').innerHTML=`<div class="panel"><div class="between"><h3>项目预算</h3>${tag('本地 · SSE','ok')}</div>
  <p class="mt">实际 ${jobs.actual} / ${jobs.limits.total} 分　预留 ${jobs.reserved} 分</p>
  <small>单次上限 ${jobs.limits.single} 分 · 本地渲染免费</small></div>
  <h2 class="section">任务队列</h2><div class="stack">${jobs.jobs.map((j,i)=>`<div class="panel job" data-job="${j.id}" data-status="${j.status}">
    <div class="between"><b>${j.metadata.kind==='audit'?'审片':'固定快照导出'} · ${h(j.metadata.revisionId)}</b>
      ${tag(statuses[j.status]||j.status,j.status==='completed'?'ok':'warn')}</div>
    <progress value="${j.progress}" max="1"></progress><div class="between"><small>${j.steps.map(k=>(j.finished.includes(k)?'✓ ':'')+h(stages[k]||k)).join(' / ')}</small><b>${Math.round(100*j.progress)}%</b></div>
    <small>${j.framesCompleted?j.framesCompleted+' / '+j.metadata.frames+' 帧 · ':''}已计费 ${j.actual} 分</small>
    ${['queued','running'].includes(j.status)?btn('cancel','取消','link mini',j.id):j.retryable?btn('retry','重试','mini',j.id):''}
    ${j.error?`<p class="bad">${h(j.error)}</p>`:''}
    ${j.review?reportHTML(j.review,i):''}</div>`).join('')||'<p>等待提交审片或导出任务。</p>'}</div>`;
}
function reportHTML(r,i){
  return `<div class="field">${tag(r.ok?'技术检查通过':'需处理 '+r.issues.length+' 项',r.ok?'ok':'warn')}
  <p>几何 ${r.geometryFrames} 帧 · 跳帧 ${r.comparisons.length} 次 · 差异 ${r.comparisons.reduce((a,b)=>a+b.changedPixels,0)} 像素</p>
  ${r.warnings?.length?'<p>'+tag('人工变换提示 '+r.warnings.length,'warn')+btn('confirmWarnings','查看并确认','mini',i)+'</p>':''}
  ${r.audio?.warning?tag(r.audio.warning,'warn'):''}
  <small>${r.audio?h(r.audio.integratedLufs)+' LUFS · '+h(r.audio.truePeakDb)+' dBTP':''}</small>
  <div style="max-height:230px;overflow:auto">${r.issues.map((x,k)=>Number.isInteger(x.frame)?
    btn('issue',x.kind+' · '+x.nodeId+' · 第 '+x.frame+' 帧','link mini',i+':'+k):`<p>${h(x.kind+' '+(x.reason||''))}</p>`).join('')}</div></div>`;
}
function renderReview(){
  if(!$('#reviews'))return;
  $('#reviews').innerHTML=`<h2>审片与交付</h2><div class="stack mt">
  <div class="panel"><div class="between"><h3>已交付版本</h3>${btn('history','版本记录','link mini',pid)}</div>
  ${project.deliveries.map(deliveryLine).join('')||'<p class="mt">暂无成片</p>'}</div>
  <h3>助手草稿 · ${project.drafts.length}</h3>
  ${project.drafts.map(d=>`<div class="panel" data-draft="${h(d.id)}">
    ${tag(d.status==='ready'?'待确认':d.status,'warn')}<p>${d.status==='scene-conflict'?'同场景已修改，保留人工版本。请基于最新版本重新提议。':''}</p>
    <div class="pair"><h3>当前人工版</h3><h3>助手草稿</h3></div>
    ${(d.diff||[]).map(x=>x.changes.map(c=>`<small>${h(x.sceneId+c.path)}</small><div class="pair"><pre>${json(c.human)}</pre><pre>${json(c.draft)}</pre></div>`).join('')).join('')}
    <div class="wrap">${d.diff?.length?btn('compare','接缝对比','mini',d.id):''}
      ${btn('accept','接受草稿','primary mini',d.id,'',d.status!=='ready'||frozen())}
      ${btn('discard','放弃草稿','mini',d.id)}</div></div>`).join('')||'<p>当前没有待处理的助手草稿。</p>'}</div>`;
}
async function playVideo(video,query,status,autoplay){
  const url=await blob(query,video);
  if(!url)return;
  video.onerror=()=>{status.textContent='视频解码失败，请关闭后重试。'};
  video.onloadeddata=()=>{status.textContent=''};
  video.src=url;
  if(autoplay){
    try{await video.play()}catch(e){
      if(video.isConnected&&!video.error)status.textContent='请点击播放器中的播放按钮。';
    }
  }
}
let lastPreview;
async function preview(did,currentOnly=false){
  const sceneId=did?project.drafts.find(x=>x.id===did).diff[0].sceneId:current().sceneId;
  const id=pid,revision=rid,params={sceneId,draft:did,currentOnly,padding:currentOnly?0:1.5};
  const cacheKey=JSON.stringify([id,revision,params]);
  const title=currentOnly?'本段预览 · '+revision:'接缝预览';
  dialog(title,'<p role="status">正在准备画面和声音，首次预览需要渲染。关闭后可稍后再打开。</p>');
  const status=modal.querySelector('[role=status]');
  // Reopening the same immutable revision joins the pending render. Drafts can change.
  if(did||lastPreview?.key!==cacheKey)lastPreview={key:cacheKey,request:api('preview',params)};
  const pending=lastPreview;
  try{
    const r=await pending.request;
    if(!status.isConnected)return;
    const keys=currentOnly?['after']:['before','after'];
    const labels=did?['当前人工版','助手草稿']:['上一版','当前版本'];
    modal.className=currentOnly?'':'wide';
    modal.querySelector('h2').textContent=title+' · '+r.start+' – '+(r.end-1)+' 帧';
    status.textContent='正在加载视频…';
    status.insertAdjacentHTML('beforebegin',`<div class="${currentOnly?'':'pair'}">${keys.map((key,i)=>`<div>
      ${currentOnly?'':'<h3>'+labels[i]+'</h3>'}<video id="${key}" controls playsinline></video></div>`).join('')}</div>`);
    await Promise.all(keys.map(async key=>{
      const video=$('#'+key),q={pid:id,preview:r.preview};
      const poster=await blob({...q,file:key+'.png'},video);
      if(!poster)return;
      video.poster=poster;
      await playVideo(video,{...q,file:key+'.mp4',play:1},status,currentOnly);
    }));
  }catch(e){
    if(lastPreview===pending)lastPreview=null;
    if(status.isConnected)status.textContent='预览失败 · '+e.message;
  }
}
async function handle(b){
  const a=b.dataset.act,id=b.dataset.id;
  if(precisionActions[a])return precisionActions[a](id,b);
  if(a==='close')return close();
  if(a==='nav'){
    // Leaving a field can start an autosave just before the navigation click.
    if(id==='home'&&pendingEdit)await pendingEdit;
    if(id==='home'&&gesture?.mode==='keys')await finishTransform();
    close();if(id==='home')return home();if(id==='motion')return motion();if(id==='tasks')return tasks();
    if(!state)return createForm();return editor();
  }
  if(a==='new')return createForm();
  if(a==='autoCut')return autoForm();
  if(a==='crewPanel'){if(!$('#screen'))editor();return crewDialog()}
  if(a==='crewDoc'){
    const pre=$('#crewDoc'),docs=await api('crewPack');
    pre.textContent=crewLabels[id]+' · '+id+'.json\n'+JSON.stringify(docs[id],null,2);
    pre.hidden=false;pre.scrollTop=0;return;
  }
  if(a==='crewReview'){
    const result=await api('crewReview');
    close();setProject(result);editor();return crewDialog();
  }
  if(a==='cinemaBoard')return cinemaBoard();
  if(a==='cinemaSeek'){close();seek(Number(id));return}
  if(a==='polishShelf')return polishShelf(id);
  if(a==='open'||a==='history'){
    if(a==='history'&&pid===id)return historyDialog();
    return openProject(id,null,a==='history');
  }
  if(a==='snapshot'){close();return openProject(pid,id)}
  if(a==='restore'){setProject(await api('restore',{rid:id}),true);close();return editor()}
  if(a==='recoverVisual'){
    const file=$('#relink'+id).files[0];if(!file)throw Error('请选择新图片或视频');
    proposal={sha256:project.missing[id].sha256,upload:await upload(file),filename:file.name,whole:true};
    const {png,instances}=await api('recoverVisual',proposal);
    return dialog('替换缺失画面','<p>原文件无法预览。下列引用将共同改用新素材，并停用专属分体轮廓。旧快照仍需要原文件。</p><pre>'+json(instances)+'</pre><img style="max-width:100%;max-height:40vh" src="data:image/png;base64,'+png+'">'+btn('confirmRecovery','确认全部替换并另存版本','primary'));
  }
  if(a==='confirmRecovery'){
    const data=await api('recoverVisual',{...proposal,confirmed:true});
    close();setProject(data,true);return editor();
  }
  if(a==='relink'){
    const file=$('#relink'+id).files[0];if(!file)throw Error('请选择原素材');
    const out=await api('relink',{sha256:project.missing[id].sha256,upload:await upload(file)});
    setProject(out,true);return state?editor():missing();
  }
  if(a==='series')return motion(id);
  if(a==='search')return search();
  if(a==='shelfTab'){shelf.imports=id==='imports';return displayTemplates()}
  if(a==='uploadMotion')return $('#import').click();
  if(a==='returnTemplates')return motion('',true);
  if(a==='detail')return openSheet(+id);
  if(a==='filter')return search();
  if(a==='clearFilter'){
    $('[name=count]').value='';$('[name=length]').value='';return search();
  }
  if(sheet&&['use','style','adapt'].includes(a))return useSheet(a);
  if(a==='seriesView')return detail(+id,!design.player.seriesView,selectedDesign.motionParams);
  if(a==='demo')return demo();
  if(a==='board'||a==='projectBoard'){
    let result;
    if(a==='projectBoard'){
      result=await api('projectBoard',{sceneId:current().sceneId});
    }else if(sheet){
      sheet.pause();
      if($('#motionFields input:invalid'))return $('#motionFields input:invalid').reportValidity();
      result=await call('board',{selection:id==='series'?sheet.template.packageId:sheet.part.unitId,
        layout:sheet.layout,params:id==='series'?packageChanges(sheet):partChanges(sheet,sheet.data.player.units[sheet.index])});
    }else{
      if($('#motionFields input:invalid'))return $('#motionFields input:invalid').reportValidity();
      const {packageId,unitId,layout}=selectedDesign;
      const allowed=new Set(design.player.units.find(u=>unitId===packageId+':'+u.id).params.map(p=>p.key));
      const params=Object.fromEntries(Object.entries(selectedDesign.motionParams).filter(([k])=>id==='series'||allowed.has(k)));
      result=await call('board',{selection:id==='series'?packageId:unitId,layout,params});
    }
    dialog('样式板已保存',`<p>解压整个 ZIP，打开 preview.html 即可播放、调整参数和查看设计说明。</p>
      <pre>${h(result.path)}</pre>${btn('saveBoard','下载 motion.md.zip','primary',result.filename)}`);
    return;
  }
  if(a==='saveBoard'){
    const link=document.createElement('a');
    link.href=await blob({board:id});link.download=id;link.click();return;
  }
  if(a==='adapt')return createForm(selectedDesign);
  if(a==='use'){
    const allowed=new Set(design.player?.units.flatMap(u=>u.params.map(p=>p.key)));
    if(design.player&&$('#motionFields input:invalid'))return $('#motionFields input:invalid').reportValidity();
    selectedDesign.motionParams=Object.fromEntries(Object.entries(selectedDesign.motionParams).filter(([k])=>allowed.has(k)));
    return createForm(selectedDesign,!!design.player&&!selectedDesign.reasons?.some(r=>['duration','cardinality','capacity-unverified'].includes(r)));
  }
  if(a==='style')return edit('style',{design:selectedDesign,nodeId:null});
  if(a==='upgradeColors'){
    const count=state.scenes.reduce((t,s)=>t+flat(s.nodes).filter(n=>n.type==='subtitle-layer').length,0);
    return dialog('启用字幕颜色',`<p>本片 ${count} 条字幕将按当前可见的白色保存。升级前后画面相同，之后可单独改色。原快照仍保留。</p>`+
      btn('confirmColors','另存新版本','primary'));
  }
  if(a==='confirmColors')return edit('upgradeRuntime');
  if(a==='toggleHidden')return edit('set',{nodeId:id,subObjectId:subId,prop:'hidden',value:!changes(selectedNode()).hidden});
  if(a==='resetTransform')return edit('set',{nodeId:id,subObjectId:subId,prop:'transformOverride',value:null});
  if(a==='view'){view=id;return paintPanels()}
  if(a==='retryLive')return editor();
  if(a==='playMaster')return transport.master().catch(e=>transport.message('混音试听失败 · '+e.message));
  if(a==='playLive'||a==='loopLive')return transport.play(a==='loopLive').catch(e=>transport.fail(e));
  if(a==='node')return select(id,b.dataset.sub||null);
  if(a==='jump')return seek(+id);
  if(a==='lock')return edit('lock',{nodeId:id||null,subObjectId:id===selected&&b.closest('#inspector')?subId:null});
  if(a==='track'){
    const value=[...b.parentElement.querySelectorAll('.key')].map(row=>({frame:row.querySelector('[name=kf]').valueAsNumber,value:row.querySelector('[name=kv]').valueAsNumber}));
    return edit('set',{prop:'tracks.'+id,value});
  }
  if(a==='boundary')return previewEdit({kind:'boundary',endFrame:+get('boundary')});
  if(a==='captionTiming')return previewEdit({kind:'subtitleTiming',nodeId:id,first:+get('first-'+id),last:+get('last-'+id)},+get('first-'+id));
  if(a==='borrow')return edit('borrow',{first:+get('first')});
  if(a==='layout')return edit('layout',{nodeId:null,layout:state.canvas.layout==='portrait'?'landscape':'portrait'});
  if(a==='sound'){
    const [target,edge]=get('sound').split('.');return edit('sound',{target,edge,nodeId:target});
  }
  if(a==='cut'){
    const max=state.leadingSilenceFrames||0;
    dialog('片头停顿对比',`<p>检测到可选片头静音 ${max} 帧 · ${(max/60).toFixed(2)} 秒</p>
      <audio controls id="voice"></audio>
      ${input('basic 删除帧数','cut',max,'number','min="0" max="'+max+'"')}
      <div class="wrap">${btn('listen','试听剪后','mini')}${btn('resetCut','保留完整原声','mini')}${btn('applyCut','确认修剪','primary','','',!max)}</div>`);
    $('#voice').src=await blob({original:rid});return;
  }
  if(a==='listen'){$('#voice').currentTime=+get('cut')/60;return $('#voice').play()}
  if(a==='resetCut'||a==='applyCut')return edit('cut',{frames:a==='resetCut'?0:+get('cut'),nodeId:null});
  if(a==='grant'||a==='revoke'){
    await api(a,{sceneIds:$$('[name=scope]:checked').map(x=>x.value),assets:$$('[name=allow]:checked').map(x=>x.value)});
    setProject(await api('open'));paint();return toast(a==='grant'?'授权已生效':'授权已撤销');
  }
  if(a==='extract'){
    const r=await api('extract',{sceneId:current().sceneId});
    dialog('提炼设计 · 已保存到 exports',`<p>仅保留分流动势、匿名样例和配色。私有素材已按 SHA-256 移除。</p>
      <pre>${json(r.replacements)}</pre><p>${h(r.filename)}</p>
      <div class="wrap mt">${btn('download','下载 .motion','primary',r.filename)}${btn('reimport','重新导入设计库','',r.filename)}</div>`);return;
  }
  if(a==='download'||a==='reimport'){
    const url=await blob({package:id});
    if(a==='download'){const link=document.createElement('a');link.href=url;link.download=id;link.click();return}
    const file=new File([await (await fetch(url)).blob()],id);
    close();await motion();return ingest(file);
  }
  if(a==='undo'||a==='redo'){setProject(await api(a));return editor()}
  if(a==='audit'||a==='export'){
    await api(a);
    if(a==='audit'||page!=='edit')await tasks();
    return toast('已提交 '+rid);
  }
  if(a==='cancel'||a==='retry'){jobs=await api(a,{job:id});renderJobs();return}
  if(a==='budget')return dialog('预算设置',input('项目上限（分）','total',jobs.limits.total,'number')+input('单次上限（分）','single',jobs.limits.single,'number')+btn('limit','保存预算','primary'));
  if(a==='limit'){jobs=await api('budget',{total:+get('total'),single:+get('single')});close();return renderJobs()}
  if(a==='issue'){
    const [i,k]=id.split(':'),item=jobs.jobs[i].review.issues[k];
    if(rid!==item.revisionId)setProject(await api('open',{rid:item.revisionId}));
    problem=item;frame=item.frame;selected=item.componentId||item.nodeId;
    subId=item.componentId?item.nodeId:null;selectionScene=current().sceneId;
    remember.set(selectionScene,selection());view='画布';return editor();
  }
  if(a==='playScene')return preview(null,true);
  if(a==='seam'||a==='compare')return preview(a==='compare'?id:null);
  if(a==='accept'||a==='discard'){
    const data=await api(a,{draft:id});
    if(data.info.projectId!==pid)return;
    setProject(data);if(page==='tasks')return tasks();
    if(page==='edit')editor();return;
  }
  if(a==='receipt'){
    const r=await fetch('/media?'+new URLSearchParams({pid,id,file:'delivery-receipt.json'}),{headers:auth});
    return dialog('delivery-receipt.json',`<pre style="max-height:63vh">${json(await r.json())}</pre>`);
  }
  if(a==='film'){
    const x=project.deliveries.find(x=>x.id===id);
    dialog('成片 · '+x.revisionId,`<video id="movie" controls playsinline></video>
      <p role="status">正在准备兼容播放副本，首次打开需要转码…</p>
      ${x.revisionId!==rid?'<p>当前编辑版本为 '+h(rid)+'，此成片来自 '+h(x.revisionId)+'。</p>':''}
      <p>请连续看听后记录本版本验收结论。</p>${input('验收意见','notes')}
      <div class="wrap">${btn('approve','确认通过','primary',id)}${btn('return','退回修改','',id)}${btn('snapshot','回溯快照','link',x.revisionId)}</div>`);
    const video=$('#movie'),status=modal.querySelector('[role=status]');
    video.insertAdjacentHTML('afterend','<div class="between"><small>兼容性试听副本 · 回执对应原片</small>'+btn('master','下载无损原片','link mini',id,'down')+'</div>');
    try{await playVideo(video,{id,file:'video.mp4',play:1},status,true)}
    catch(e){if(status.isConnected)status.textContent='成片加载失败 · '+e.message}
    return;
  }
  if(a==='master'){
    const link=document.createElement('a');link.href=await blob({id,file:'video.mp4'});
    link.download=id+'.mp4';link.click();return;
  }
  if(a==='approve'||a==='return'){
    const x=project.deliveries.find(x=>x.id===id);
    await api('owner-review',{id,rid:x.revisionId,notes:get('notes'),decision:a==='approve'?'accepted':'returned'});
    close();return tasks();
  }
}
document.addEventListener('click',e=>{
  const b=e.target.closest('[data-act]');if(!b||b.disabled)return;
  // Playback opens a modal synchronously. Closing it must allow rejoining a pending render.
  if(['playScene','seam','film'].includes(b.dataset.act)){run(()=>handle(b));return}
  b.disabled=true;run(()=>handle(b)).finally(()=>{if(b.isConnected)b.disabled=false});
});
document.addEventListener('keydown',e=>{
  if(page!=='edit'||modal.open||!transport||gesture||busy||e.target.closest('input,textarea,select,[contenteditable]'))return;
  if(e.code==='Space'&&!e.repeat){
    e.preventDefault();
    transport.play().catch(e=>transport.fail(e));
  }else if([',','.'].includes(e.key)||(e.altKey&&['ArrowRight','ArrowLeft'].includes(e.key))){
    e.preventDefault();seek(frame+(['.','ArrowRight'].includes(e.key)?1:-1));
  }
});
run(home);
