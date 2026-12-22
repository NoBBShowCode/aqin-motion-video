let proposal;
let audition={};
let timelineZoom=1,trackLocks=new Set();
function resetTimeline(){audition={};proposal=null;timelineZoom=1;trackLocks.clear()}
function auditionGain(t){
  const a=audition[t.track]||{};
  return a.muted||(!a.solo&&Object.values(audition).some(x=>x.solo))?0:t.gain;
}
const captionValue=(n,k)=>n.styleOverrides?.[k]??state.artDirection?.subtitleStyle?.[k]??n[k];
const textOf=s=>s.ownershipRefs.map(r=>state.contentEvidence.units.find(u=>u.id===r)?.text).join('');
const timed=(s,n)=>{
  const cue=s.anchors?.find(a=>a.cueId&&a.cueId===n.startCueId)?.frame??s.startFrame;
  return [cue+(n.inFrame??0),Math.min(s.endFrame,cue+(n.outFrame??s.endFrame))];
};
const allCaptions=()=>state.scenes.flatMap(s=>flat(s.nodes).filter(n=>n.type==='subtitle-layer').map(n=>({s,n,key:s.sceneId+'/'+n.nodeId})));
function options(name,label,values,current){
  return '<label>'+label+'<select name="'+name+'">'+values.map(([v,t])=>'<option value="'+h(v)+'" '+(v===current?'selected':'')+'>'+h(t)+'</option>').join('')+'</select></label>';
}
const check=(name,title,checked=false)=>'<label><input type="checkbox" name="'+name+'" '+(checked?'checked':'')+'>'+h(title)+'</label>';
const checked=name=>!!$('[name="'+name+'"]')?.checked;
const num=(name,label,value,step='any')=>input(label,name,value,'number','step="'+step+'"');
function storyTools(s){
  return '<div class="field"><b>'+h(s.sceneId)+' · '+(s.endFrame-s.startFrame)+' 帧</b><p>'+h(textOf(s))+'</p>'+
    (s.supportingRefsStatus==='needs-review'?tag('图文待复核','warn')+btn('reviewStory','确认图文依据','mini'):'')+
    '<div class="wrap">'+btn('sceneEdit','拆分 / 合并 / 调边界','mini')+btn('sceneStyle','交换或复用视觉','mini')+btn('addOverlay','叠加 B-roll','mini')+'</div></div>';
}
function extraTools(n){
  const o=subject(n),target=changes(n);
  let body='';
  if(o||!subs(n).length&&!n.tracks?.opacity)body+=field('不透明度 0–1','opacity',target.opacity??1,'number');
  if(n.type==='media-frame'||o?.capabilities.replaceAsset)body+=btn('replaceAsset','替换素材与裁切','mini');
  if(n.type==='subtitle-layer'){
    const t=timed(current(),n);
    body+=btn('captionStyle','统一字幕样式','mini')+btn('timing','时码 '+t[0]+' – '+t[1],'mini');
  }
  if(n.type==='media-frame'&&!n.startCueId)body+=btn('timing','调整素材时码','mini');
  return body;
}
function impact(details,command){
  if(details.scenes)return (details.removedEvents?.length?'<p class="bad">将同时移除随原动作触发的音效 '+h(details.removedEvents.join('、'))+'。如需保留，请先将音效改为固定时刻。</p>':'')+details.scenes.map(s=>'<p><b>'+h(s.sceneId)+' · '+s.start+' – '+s.end+
    ' 帧</b> '+(s.review==='needs-review'?tag('图文待复核','warn'):'')+'<br>'+h(s.text.join(' '))+'</p>').join('');
  if(details.instances)return '<p>涉及 '+h(details.instances.map(x=>x.filter(v=>v!=null).join(' / ')).join('、'))+'</p>'+
    (details.width?'<p>'+h(details.sourceName)+' · '+details.width+' × '+details.height+
      (details.frames?' · '+details.frames+' 帧':'')+(details.alpha?' · 含透明通道':'')+'</p>':'')+
    (details.reviewEvidence?tag('已核对未标注 SDR 的解码色差','ok'):'')+
    '<details><summary>素材身份与色彩记录</summary><pre>'+json(details)+'</pre></details>';
  if(details.objects)return '<p>此镜升级后可编辑 '+details.objects.length+' 个对象和 '+details.fields.length+
    ' 项参数。历史版本继续使用原组件。</p><small>'+h(details.objects.join(' · '))+'</small>';
  if(details.matched)return ['locked','exceptions'].map((k,i)=>details[k].length?'<p>'+(i?'保留例外':'已锁定')+
    ' '+h(details[k].join('、'))+'</p>':'').join('');
  if(details.track){
    const fields={gain:'音量',gainDb:'增益 dB',offset:'取材起点（秒）',volume:'配乐音量',filename:'配乐文件',
      frame:'固定帧',binding:'跟随动作',mute:'导出静音',fadeTail:'片尾淡出'};
    const changes=Object.entries(command).filter(([k,v])=>fields[k]&&v!==''&&!(k==='frame'&&command.binding));
    return changes.length?changes.map(([k,v])=>'<p>'+fields[k]+'　'+h(typeof v==='boolean'?v?'是':'否':v)+'</p>').join(''):'<p>只切换口播增益锁。口型与原声时序始终绑定。</p>';
  }
  return '<p>起始帧 '+details.first+'　结束帧 '+details.last+'（不含）</p>';
}
async function previewEdit(change,at=frame){
  if(frozen())throw Error('历史版本只读');
  const command={...selection(),...change};
  const result=await api('propose',{command,frame:at});
  proposal={command,token:result.token};
  const details=result.result;
  const summary=command.kind==='styleBatch'?'匹配 '+details.matched+' 条 · 预计改动 '+details.changed+' 条 · 锁定 '+details.locked.length+' 条 · 局部例外 '+details.exceptions.length+' 条':'第 '+at+' 帧 · '+rid;
  dialog('确认修改','<p>'+h(summary)+'</p><div class="compareStill">'+result.pictures.map((x,i)=>'<figure><img src="data:image/png;base64,'+x+'"><figcaption>'+(i?'修改后':'当前版本')+'</figcaption></figure>').join('')+
    '</div>'+impact(details,command)+btn('commitEdit','确认并保存','primary','','',details.changed===0),true);
}
function styleDialog(){
  const n=selectedNode(),v=k=>captionValue(n,k),a=allCaptions();
  const fonts=[['Aqin','Noto Sans SC'],['AqinMono','Noto Sans Mono · 中文回退 Noto Sans SC'],
    ...Object.entries(state.assets).filter(([k])=>transport?.data?.fontChoices?.[k]).map(([k,x])=>[k,x.sourceName||k])];
  const row=(k,control)=>'<div class="styleRow"><input type="checkbox" name="use-'+k+'" aria-label="应用 '+k+'">'+control+'</div>';
  const hi=v('highlight')||{};
  dialog('统一字幕样式',options('scope','应用范围',[['one','当前条'],['selection','勾选字幕'],['scene','当前分镜'],['all','全片']],'one')+
    '<details><summary>选择字幕</summary><div class="captionList">'+a.map(x=>check('cap-'+x.key,x.key+' · '+x.n.text,x.n===n)).join('')+'</div></details>'+
    check('overwrite','覆盖局部例外，锁定项仍保留')+
    '<p>只应用勾选的属性。修改输入值时自动勾选。</p><div class="pair">'+
    row('font',options('styleFont','字体',fonts,v('font')||'Aqin'))+row('fontSize',num('size','字号',v('fontSize')||48))+
    row('fontWeight',num('weight','字重',v('fontWeight')||700))+row('color',input('文字颜色','captionColor',v('color')||'#FFFFFF'))+
    row('stroke',input('描边','stroke',v('stroke')||'3px #142545'))+row('background',input('底板 RGBA','background',v('background')||'#09090BB0'))+
    row('textAlign',options('align','对齐',[['left','左对齐'],['center','居中'],['right','右对齐']],v('textAlign')||'center'))+
    row('wrap',options('wrap','自动折行',[['auto','允许折行'],['none','单行']],v('wrap')||'auto'))+
    row('y',num('pos','纵向位置',v('y')))+row('highlight',input('强调词','word',hi.word||'')+input('强调色','highlightColor',hi.color||'#ED1533')+num('onset','出现帧（相对字幕）',hi.onsetFrame||0))+
    '</div><div id="overflow"></div>'+btn('applyStyle','预览样式','primary')+btn('inheritStyle','恢复继承','mini'),true);
  modal.querySelectorAll('.styleRow').forEach(row=>row.oninput=e=>{if(e.target.type!=='checkbox')row.firstChild.checked=true;estimate()});
  modal.querySelectorAll('[name=scope],.captionList input').forEach(el=>el.onchange=estimate);
  estimate();
}
async function estimate(){
  const out=$('#overflow'),font=get('styleFont');
  if(!out)return;
  const attach=async (name,file)=>{
    if(document.fonts.check('20px '+name)&&[...document.fonts].some(x=>x.family===name))return;
    const face=new FontFace(name,await (await transport.resource(file)).arrayBuffer());
    document.fonts.add(await face.load());
  };
  if(transport?.data?.font)await attach('Aqin',transport.data.font);
  const source=transport?.data?.fontChoices?.[font];
  if(source)await attach(font,source);
  if(!out.isConnected)return;
  const measure=document.createElement('span');
  Object.assign(measure.style,{position:'absolute',visibility:'hidden',lineHeight:'1.24',fontSize:get('size')+'px',
    fontFamily:font+',Aqin',fontWeight:get('weight'),overflowWrap:'anywhere',whiteSpace:get('wrap')==='auto'?'pre-wrap':'pre'});
  modal.append(measure);
  const scope=modal.querySelector('[name=scope]').value;
  const rows=allCaptions().filter(({s,n,key})=>scope==='all'||scope==='one'&&n===selectedNode()||
    scope==='scene'&&s===current()||scope==='selection'&&checked('cap-'+key)).map(({s,n})=>{
    measure.style.width=n.width+'px';measure.textContent=n.text;
    const range=new Range();range.selectNodeContents(measure);
    const rects=[...range.getClientRects()],width=Math.max(...rects.map(x=>x.width));
    const y=checked('use-y')?+get('pos'):captionValue(n,'y');
    return {frame:timed(s,n)[0],ratio:width/n.width,lines:rects.length,bad:width>n.width||rects.length>2||y+(n.height+measure.offsetHeight)/2>state.canvas.height*.95};
  }).sort((a,b)=>b.ratio-a.ratio);
  measure.remove();
  const bad=rows.filter(x=>x.bad);
  out.innerHTML=tag('预计越界 '+bad.length,bad.length?'warn':'ok')+
    [1,2].map(lines=>rows.find(x=>x.lines===lines)).filter(Boolean).map(x=>btn('captionJump','最宽 '+x.lines+' 行','mini',x.frame)).join('')+
    bad.map(x=>btn('captionJump','第 '+x.frame+' 帧','mini',x.frame)).join('');
}
function applyStyle(inherit=false){
  const style={font:get('styleFont'),fontSize:+get('size'),fontWeight:+get('weight'),color:get('captionColor'),
    stroke:get('stroke'),background:get('background'),textAlign:get('align'),wrap:get('wrap'),y:+get('pos'),
    highlight:{word:get('word'),color:get('highlightColor'),onsetFrame:+get('onset')}};
  for(const k of Object.keys(style))if(!checked('use-'+k)||inherit)delete style[k];
  return previewEdit({kind:'styleBatch',style,scope:modal.querySelector('[name=scope]').value,selection:allCaptions().filter(x=>checked('cap-'+x.key)).map(x=>x.key),overwrite:checked('overwrite'),inherit},timed(current(),selectedNode())[0]);
}
const mediaFile='<label>本地文件<input type="file" id="newVisual" accept="image/png,image/jpeg,image/webp,video/*"></label>';
const times=([a,b])=>'<div class="pair">'+num('beginAt','开始帧',a,1)+num('endAt','结束帧（不含）',b,1)+'</div>';
const readTimes=()=>({first:+get('beginAt'),last:+get('endAt')});
async function uploadVisual(){
  const file=$('#newVisual').files[0];
  return file?{upload:await upload(file),filename:file.name}:{};
}
function replaceDialog(){
  const n=selectedNode(),idx=subject(n)?.slot,b=idx==null?n:n.motionBindings[idx];
  const refs=[];
  for(const s of state.scenes)for(const x of flat(s.nodes)){
    const list=x.type==='media-frame'?[x]:x.contractVersion===2?x.motionBindings:[];
    list.forEach((item,i)=>{
      if(item!==b&&item.assetId===b.assetId)refs.push([s.sceneId,x.nodeId,x.type==='component'?i:null]);
    });
  }
  dialog('替换素材与裁切','<small>只使用画面，保留工程原声。视频剩余时长不足或 HDR 色彩未经核对时停止入库。</small>'+mediaFile+
    (b.contour?check('whole','确认停用原分体轮廓遮罩，使用透明 PNG 或整图并保留主入场',b.whole):'')+
    num('trim','取材起点',b.trimStartFrame||0,1)+options('fit','显示方式',[['','沿用原设置'],['cover','填充'],['contain','适应']],b.fitMode||'')+
    '<div class="pair">'+num('focusX','裁切焦点 X',b.focalPoint?.x??.5)+num('focusY','裁切焦点 Y',b.focalPoint?.y??.5)+'</div>'+
    '<p>同时替换其他引用（默认只改本实例）</p>'+refs.map((r,i)=>check('ref'+i,r.join(' / '))).join('')+btn('submitMedia','并排预览','primary'));
  proposal={refs,idx};
}
function trackAudio(track,id,proposedFrame){
  const p=state.audioPlan,m=p.music||{};
  if(track==='voice')return dialog('口播 · 时序锁定',num('gain','人声增益（−6 至 +6 dB）',p.voice?.gainDb||0)+
    btn('toggleVoice',p.voiceLocked===false?'锁定增益':'解锁增益','mini')+btn('saveVoice','保存增益','primary','','',p.voiceLocked!==false));
  if(track==='music')return dialog('配乐','<label>绑定或替换配乐<input type="file" id="newVisual" accept="audio/*"></label>'+
    num('volume','音量（0–1）',m.volume??p.musicVolume??.5)+num('offset','取材起点（秒）',m.assetOffsetSeconds??m.offset??0)+btn('saveMusic','核对配乐','primary'));
  if(track==='effects')return dialog('音效轨',num('gain','总音量（0–1.5）',p.sfxMasterGain??1)+btn('saveEffects','保存','primary'));
  const e=project.events.find(x=>x.eventId===id);
  const s=state.scenes.find(x=>x.sceneId===e.boundSceneId)||current();
  dialog('音效 · '+id,num('gain','音量',e.gain??1)+check('mute','导出静音',e.mute)+
    options('bind','触发方式',[['','固定时刻'],...s.anchors.filter(x=>x.cueId).map(x=>[x.cueId,'跟随 '+x.cueId]),
      ...flat(s.nodes).flatMap(n=>['start','landed'].map(k=>[n.nodeId+'.'+k,'跟随 '+n.nodeId+' · '+k]))],proposedFrame==null?e.boundTrackAnchor||'':'')+
    (proposedFrame==null?'':'<p class="bad">尾音超出片尾。请前移触发帧或选择片尾平滑淡出。</p>')+num('fire','固定帧',proposedFrame??e.outputFrame,1)+check('fade','片尾平滑淡出',e.fadeTail)+btn('saveEvent','检查尾音','primary',id));
}
function sceneDialog(style){
  const s=current(),others=state.scenes.filter(x=>x!==s).map(x=>[x.sceneId,x.sceneId+' · '+textOf(x)]);
  const target=options('styleTarget','参考分镜',others);
  const protect=(s.protectedMotionWindows||[]).map(x=>x.startFrame+'–'+x.endFrame).join('、');
  const boundaries=allCaptions().filter(x=>x.s===s).slice(1).map(x=>timed(s,x.n)[0]);
  dialog('编辑分镜 · '+s.sceneId,'<p>'+h(textOf(s))+'</p><p>原动作保护窗 '+h(protect||'无')+' · 可核对字幕边界 '+h(boundaries.join('、')||'无')+'</p>'+
    (style?target+btn('swap','交换视觉样式','primary')+btn('reuse','复用到当前镜','mini'):
    num('splitAt','拆分帧',boundaries[0]||frame,1)+options('strategy','后半段（组件镜头必选）',[['','请选择'],['presenter','切回真人'],['hold','延续落定'],['style','替换样式']])+target+btn('split','预览拆分','mini')+
    '<hr>'+num('seamAt','与下一镜的边界',s.endFrame,1)+btn('shiftSeam','预览边界','mini')+'<hr>'+
    btn('join','无损合并下一镜','mini')+options('keepVisual','视觉覆盖合并',[['','选择保留的视觉'],['first','保留前镜'],['last','保留后镜']])+btn('absorb','合并下一镜','mini')));
}
async function jumpVisible(){
  const scene=current(),owner=transport,id=selected,sub=subId;
  const found=()=>owner.lastBoxes?.some(x=>(x.componentId||x.nodeId)===id&&(!sub||x.subObjectId===sub));
  if(changes(selectedNode()).hidden||selectedNode().hidden)return toast('请先显示对象');
  for(let f=scene.startFrame;f<scene.endFrame;f++){
    if(!owner.active||owner.failed||subId!==sub||id!==selected)return;
    seek(f,false,false);
    const until=performance.now()+3000;
    while(owner.active&&+owner.screen.dataset.frame!==f&&performance.now()<until)await new Promise(requestAnimationFrame);
    if(found())return seek(f);
  }
  toast('本镜内未找到可见帧');
}
const precisionActions={
  confirmWarnings:id=>{
    const job=jobs.jobs[id],seen=new Map();
    for(const w of job.review.warnings)if(!seen.has(w.sceneId+w.nodeId+w.kind))seen.set(w.sceneId+w.nodeId+w.kind,w);
    dialog('审片提示',Array.from(seen.values()).map(w=>'<p>'+h(w.sceneId+' · '+w.nodeId+' · '+w.frame+' 帧 · '+(w.kind==='occlusion'?'遮挡字幕或人脸':'超出画布'))+'</p>').join('')+btn('ackWarnings','确认已知悉并忽略','primary',job.id));
  },
  ackWarnings:async id=>{await api('ackWarnings',{job:id});close();toast('已记录此审片任务的确认')},
  toVisible:jumpVisible,upgrade:()=>previewEdit({kind:'upgrade'}),
  treeVisible:id=>{
    const [nodeId,subObjectId]=JSON.parse(id);
    const n=flat(current().nodes).find(n=>n.nodeId===nodeId);
    return edit('set',{nodeId,subObjectId,prop:'hidden',value:!(subObjectId?n.subObjectOverrides?.[subObjectId]:n)?.hidden});
  },
  commitEdit:async()=>{
    const data=await api('commit',proposal);
    close();setProject(data);editor();toast('已保存 · '+rid);
  },
  sceneEdit:()=>sceneDialog(false),sceneStyle:()=>sceneDialog(true),
  reviewStory:()=>previewEdit({kind:'review'}),join:()=>previewEdit({kind:'join'}),
  absorb:()=>previewEdit({kind:'absorb',keep:get('keepVisual')}),
  split:()=>previewEdit({kind:'split',strategy:get('strategy'),target:get('styleTarget'),frame:+get('splitAt')},+get('splitAt')),
  shiftSeam:()=>previewEdit({kind:'boundary',endFrame:+get('seamAt')},+get('seamAt')),
  swap:()=>previewEdit({kind:'swap',target:get('styleTarget')}),reuse:()=>previewEdit({kind:'reuse',target:get('styleTarget')}),
  addOverlay:()=>dialog('添加 B-roll',mediaFile+times([frame,current().endFrame])+btn('insertOverlay','预览叠加','primary')),
  insertOverlay:async()=>previewEdit({kind:'overlay',...await uploadVisual(),...readTimes()},+get('beginAt')),
  replaceAsset:replaceDialog,submitMedia:async()=>{
    const {idx,refs}=proposal;
    const patch={slot:idx,whole:checked('whole'),targets:refs.filter((r,i)=>checked('ref'+i)),trimStartFrame:+get('trim')};
    if(get('fit'))patch.fitMode=get('fit');
    if(['focusX','focusY'].some(k=>$('[name='+k+']').defaultValue!==get(k)))patch.focalPoint={x:+get('focusX'),y:+get('focusY')};
    return previewEdit({kind:'replace',...patch,...await uploadVisual()});
  },
  timing:()=>dialog('调整时码',times(timed(current(),selectedNode()))+btn('saveTiming','预览调整','primary')),
  saveTiming:()=>previewEdit({kind:selectedNode().type==='subtitle-layer'?'subtitleTiming':'overlayTiming',...readTimes()},+get('beginAt')),
  captionStyle:styleDialog,applyStyle:()=>applyStyle(),inheritStyle:()=>applyStyle(true),
  captionJump:id=>{close();seek(+id);const x=allCaptions().find(x=>timed(x.s,x.n)[0]===+id);if(x)select(x.n.nodeId)},
  toggleVoice:()=>previewEdit({kind:'voiceLock'}),saveVoice:()=>previewEdit({kind:'voice',gainDb:+get('gain')}),
  saveMusic:async()=>previewEdit({kind:'music',...await uploadVisual(),offset:+get('offset'),volume:+get('volume')}),
  saveEffects:()=>previewEdit({kind:'effects',gain:+get('gain')}),
  saveEvent:id=>previewEdit({kind:'event',eventId:id,gain:+get('gain'),binding:get('bind'),frame:+get('fire'),mute:checked('mute'),fadeTail:checked('fade'),
    sceneId:project.events.find(e=>e.eventId===id).boundSceneId||current().sceneId}),
  trackAudio:id=>trackAudio(id),
  audition:(id,b)=>{
    const [track,k]=id.split('/');
    const a=audition[track]??={};
    a[k]=!a[k];b.classList.toggle('chosen',a[k]);
    for(const t of transport.data.tracks)if(t.output)t.output.gain.value=auditionGain(t);
  }
};
function waveform(tracks){
  const duration=state.canvas.durationFrames;
  for(const t of tracks){
    const el=$('canvas[data-wave="'+t.track+'"]');
    if(!el||!t.buffer)continue;
    const c=el.getContext('2d'),samples=t.buffer.getChannelData(0);
    const x=t.at*el.width/duration,width=Math.max(1,Math.ceil(t.buffer.duration*60*el.width/duration));
    c.strokeStyle=t.track==='effects'?'#c5583d':'#358776';c.beginPath();
    for(let i=0;i<width;i++){
      let peak=0;
      for(let j=Math.floor(i*samples.length/width);j<(i+1)*samples.length/width;j+=5)peak=Math.max(peak,Math.abs(samples[j]));
      const h=Math.min(14,peak*38);
      c.moveTo(x+i,15-h);c.lineTo(x+i,15+h);
    }
    c.stroke();
  }
}
function movePlayhead(f){
  const cursor=$('#trackHead');
  if(cursor){
    const view=cursor.parentElement.parentElement;
    const ratio=f/state.canvas.durationFrames,x=ratio*cursor.parentElement.clientWidth,w=view.clientWidth;
    const scroll=x<view.scrollLeft||x>=view.scrollLeft+w;
    cursor.style.left=100*ratio+'%';
    if(scroll)view.scrollLeft=Math.max(0,x-w*.25);
  }
}
function timeline(){
  const duration=state.canvas.durationFrames;
  const block=(kind,id,a,b,text,editable)=>'<button type="button" class="clip '+kind+'" data-kind="'+kind+'" data-ref="'+h(JSON.stringify(id))+'" data-lo="'+a+'" data-hi="'+b+'" style="left:'+100*a/duration+'%;width:'+100*(b-a)/duration+'%" title="'+h(text)+'">'+
    (editable&&kind!=='scene'?'<i data-side="left"></i>':'')+h(text)+(editable?'<i data-side="right"></i>':'')+'</button>';
  let scenes='',subs='',media='',effects='';
  state.scenes.forEach((s,i)=>{
    scenes+=block('scene',[s.sceneId],s.startFrame,s.endFrame,(i+1)+' · '+textOf(s),i+1<state.scenes.length);
    for(const n of flat(s.nodes)){
      const id=[s.sceneId,n.nodeId],t=timed(s,n);
      if(n.type==='subtitle-layer')subs+=block('sub',id,...t,n.text,true);
      if(n.type==='media-frame'&&!n.startCueId)media+=block('media',id,...t,state.assets[n.assetId]?.sourceName||n.assetId||'素材',true);
    }
  });
  for(const e of project.events)effects+=block('cue',[e.eventId],e.outputFrame,e.outputFrame+1,(e.boundTrackAnchor?'◆ 跟随 ':'● 固定 ')+e.outputFrame,false);
  const labels=[],tracks=[];
  function row(title,body,track){
    const key=track||['scene','media','sub'][tracks.length];
    const lock='<button type="button" class="mini trackLock '+(trackLocks.has(key)?'chosen':'')+'" data-lane="'+key+'" title="锁定本轨时间轴拖动" aria-pressed="'+trackLocks.has(key)+'">'+icon('lock')+'</button>';
    labels.push('<div>'+lock+(track?btn('trackAudio',title,'mini',track)+['muted','solo'].map((k,i)=>btn('audition',i?'独听':'静音','mini '+(audition[track]?.[k]?'chosen':''),track+'/'+k)).join(''):title)+'</div>');
    const wave=track?'<canvas '+(track==='voice'?'id="wave"':'')+' data-wave="'+track+'" width="3600" height="30"></canvas>':'';
    tracks.push('<div class="track" data-track="'+key+'">'+wave+body+'</div>');
  }
  row(btn('sceneEdit','主画面','mini')+btn('sceneStyle','换样式','mini'),scenes);
  row(btn('addOverlay','叠加素材 +','mini'),media);
  row('字幕',subs);
  row('口播','','voice');
  if(project.musicMode!=='embedded-in-source-mix')row('配乐',project.musicMode==='track'?'<div class="musicClip">♫ '+h(state.audioPlan.music.assetId)+'</div>':'点击配乐添加本地音乐','music');
  else labels[3]=labels[3].replace('口播','混音');
  row('音效',effects,'effects');
  $('#timeline').insertAdjacentHTML('beforeend','<div class="multi"><div class="trackNames">'+labels.join('')+'</div><div class="scrollTracks"><div id="tracks" style="min-width:'+Math.max(900,duration*.6)+'px">'+tracks.join('')+'<i id="trackHead"></i></div></div></div>');
  const el=$('#tracks');
  function zoom(value){
    timelineZoom=value;
    el.style.minWidth=Math.max(900,duration*.6)*value+'px';
    movePlayhead(frame);
  }
  const scale=document.createElement('select');
  scale.setAttribute('aria-label','时间轴缩放');
  for(const v of [.5,1,2,4,8])scale.add(new Option(v*100+'%',v,false,v===timelineZoom));
  $('#time').after(scale);scale.className='scaleTimeline';
  scale.onchange=()=>zoom(+scale.value);zoom(timelineZoom);
  for(const b of $$('.trackLock'))b.onclick=()=>{
    const key=b.dataset.lane,lock=!trackLocks.has(key);
    if(lock)trackLocks.add(key);else trackLocks.delete(key);
    b.classList.toggle('chosen',lock);b.setAttribute('aria-pressed',lock);
    toast(lock?'已锁定本轨时间轴拖动':'已解除本轨拖动锁定');
  };
  const cuts=[...state.scenes.map(s=>s.startFrame),duration];
  el.onpointerdown=e=>{
    if(e.button!==0)return;
    const bar=e.target.closest('.clip'),side=e.target.dataset.side;
    const x=e.clientX,rect=el.getBoundingClientRect();
    const at=Math.max(0,Math.min(duration-1,Math.floor((x-rect.left)*duration/rect.width)));
    if(!bar){seek(at);return}
    e.preventDefault();
    const {kind,lo,hi,ref}=bar.dataset,[sid,nid]=JSON.parse(ref);
    const original=bar.style.cssText;
    const release=()=>{bar.onpointermove=bar.onpointerup=bar.onpointercancel=null;bar.style.cssText=original};
    const cue=kind==='cue'?project.events.find(x=>x.eventId===sid):null;
    const buffer=cue&&transport.data?.tracks.find(t=>t.eventId===sid)?.buffer;
    const tail=buffer?Math.round(buffer.duration*60):Math.ceil((cue?.d||0)*60);
    const lane=bar.parentElement.dataset.track;
    let a=+lo,b=+hi;
    bar.setPointerCapture(e.pointerId);
    bar.onpointermove=p=>{
      if((kind==='scene'&&!side)||frozen()||trackLocks.has(lane))return;
      let delta=Math.round((p.clientX-x)*duration/rect.width);
      if(delta&&!p.altKey&&viewport.snap){
        const edges=side==='left'||cue?[+lo]:side==='right'?[+hi]:[+lo,+hi];
        const limit=6*duration/rect.width;
        let best=Infinity;
        for(const cut of cuts)for(const edge of edges){
          const offset=cut-edge-delta;
          if(Math.abs(offset)<Math.abs(best)&&Math.abs(offset)<=limit&&cut!==edge)best=offset;
        }
        if(Number.isFinite(best))delta+=best;
      }
      a=+lo+(side==='right'?0:delta);b=+hi+(side==='left'?0:delta);
      bar.style.left=100*a/duration+'%';bar.style.width=Math.max(0,100*(b-a)/duration)+'%';
      $('#time').textContent=cue&&a+tail>duration&&!cue.fadeTail?'尾音超出片尾 · 前移或淡出':a+' – '+b+' 帧';
    };
    bar.onpointercancel=release;
    bar.onpointerup=()=>{
      release();seek(+lo);
      if(nid)select(nid);
      if(a===+lo&&b===+hi){
        if(kind==='cue')trackAudio('cue',sid);
        return;
      }
      run(async()=>{
        if(kind==='cue'){
          const item=cue;
          if(a+tail>duration&&!item.fadeTail&&!item.mute)return trackAudio('cue',sid,a);
          return previewEdit({kind:'event',eventId:sid,frame:a,gain:item.gain??1,mute:item.mute,fadeTail:item.fadeTail});
        }
        if(kind==='scene')return previewEdit({kind:'boundary',sceneId:sid,endFrame:b},b);
        return previewEdit({kind:kind==='sub'?'subtitleTiming':'overlayTiming',sceneId:sid,nodeId:nid,first:a,last:b},a);
      });
    };
  };
}
