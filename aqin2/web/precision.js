let subId=null,selectionScene,remember=new Map();
const viewport={zoom:0,x:0,y:0,snap:true,signature:false};
const selection=()=>({sceneId:current().sceneId,nodeId:selected,subObjectId:subId});
const selectedNode=()=>flat(current().nodes).find(n=>n.nodeId===selected);
const subs=n=>project.subObjects?.[n.componentSha256+'.mjs']||[];
const subject=n=>subs(n).find(x=>x.id===subId);
const changes=n=>subject(n)?n.subObjectOverrides?.[subId]||{}:n;
const can=(n,k)=>!subject(n)?k!=='rotate'||!current().designRefs?.some(r=>['07-A','03-A'].includes(r.packageId)):!!subject(n).capabilities[k];
function recall(){
  const sid=current().sceneId;
  if(selectionScene!==sid){
    const item=remember.get(sid);
    selected=item?.nodeId??'heading';subId=item?.subObjectId??null;selectionScene=sid;
  }
  const n=selectedNode();
  if(!n||!subject(n))subId=null;
}
function objectTree(n){
  const item=(id,name,hidden)=>'<div class="objectRow '+(selected===n.nodeId&&id===subId?'chosen':'')+'">'+
    '<button class="link" data-act="node" data-sub="'+h(id||'')+'" data-id="'+h(n.nodeId)+'">'+
    (locked(n.nodeId,id)?icon('lock'):'')+h(name)+' <small>'+h(id||n.nodeId)+'</small></button>'+
    btn('treeVisible',hidden?'显示':'隐藏','mini',JSON.stringify([n.nodeId,id]),'',frozen()||locked(n.nodeId,id))+'</div>';
  return item(null,nodeName(n),n.hidden)+'<div class="indent">'+subs(n).map(o=>item(o.id,o.label,n.subObjectOverrides?.[o.id]?.hidden)).join('')+'</div>';
}
function field(title,key,v,type='text',id=selected,options=[]){
  const sub=id===selected?subId:null;
  const attrs=' data-auto="1" data-id="'+h(id)+'" data-sub="'+h(sub||'')+'" data-key="'+h(key)+'" data-before="'+h(String(v))+'" '+(locked(id,sub)||frozen()?'disabled':'');
  const name='field-'+key+'-'+id;
  let control;
  if(options.length)control='<label>'+h(title)+'<select '+attrs+' name="'+h(name)+'">'+options.map(x=>'<option '+(x===v?'selected':'')+'>'+h(x)+'</option>').join('')+'</select></label>';
  else if(type==='boolean')control='<label><input type="checkbox" '+attrs+(v?' checked':'')+'>'+h(title)+'</label>';
  else if(type==='color'&&v.length===9)control=input(title+' · RGBA',name,v,'text',attrs);
  else control=input(title,name,v,type,attrs+(type==='number'?' step="any"':''));
  return '<div class="editline">'+control+'<small class="bad"></small></div>';
}
function propField(k,s,v){
  const label=s.label||k,key='props.'+k;
  if(s.type==='gradient')return '<fieldset><legend>'+h(label)+'</legend>'+field('角度',key+'.angle',v.angle,'number')+
    v.stops.map((x,i)=>'<div class="pair">'+field('色标 '+(i+1),key+'.stops.'+i+'.color',x.color,'color')+
    field('位置 0–1',key+'.stops.'+i+'.offset',x.offset,'number')+'</div>').join('')+'</fieldset>';
  if(s.type==='transform')return Object.entries({...neutralTransform,...v}).filter(([k])=>k!=='anchor').map(([k1,x])=>field(label+' '+k1,key+'.'+k1,x,'number')).join('');
  if(s.type==='assetRef')return field(label,key,v,'text',selected,Object.keys(state.assets));
  if(s.type==='enum')return field(label,key,v,'text',selected,s.enum);
  return field(label,key,s.type==='array'?JSON.stringify(v):v,({integer:'number',number:'number',color:'color',boolean:'boolean'})[s.type]||'text');
}
function propertyValue(el){
  const {key,id}=el.dataset;
  const n=flat(current().nodes).find(n=>n.nodeId===id);
  if(!el.value.trim()||!el.checkValidity())throw Error('请填写有效值');
  let v=el.type==='number'?el.valueAsNumber:el.type==='checkbox'?el.checked:el.value;
  if(key.startsWith('props.')&&Array.isArray(n.props[key.slice(6)]))v=JSON.parse(v);
  return v;
}
document.addEventListener('input',e=>{
  const el=e.target;
  if(!el.dataset.auto||!transport||transport.playing)return;
  const {id,key,sub}=el.dataset,n=flat(current().nodes).find(x=>x.nodeId===id);
  const draft={sceneId:current().sceneId,nodeId:id,subObjectId:sub||null};
  try{
    const v=propertyValue(el);
    if(key.startsWith('props.')){
      if(el.type!=='color')return;
      draft.props=structuredClone(n.props);
      const path=key.split('.').slice(1),last=path.pop();
      path.reduce((a,k)=>a[k],draft.props)[last]=v;
    }else if(sub)draft.change={[key]:v};
    else draft.values={[key]:v};
    transport.request(frame,false,draft);
  }catch{}
});
document.addEventListener('keydown',e=>{
  if(e.target.dataset?.auto&&!e.isComposing){
    if(e.key==='Enter')e.target.blur();
    if(e.key==='Escape'){e.target.value=e.target.dataset.before;transport.request(frame,true);e.target.blur()}
  }
});
document.addEventListener('change',e=>{
  const el=e.target;
  if(!el.dataset.auto||el.disabled)return;
  const {id,key,sub,before}=el.dataset;
  run(async()=>{
    try{
      const value=propertyValue(el);
      if((Array.isArray(value)?JSON.stringify(value):String(value))===before)return transport.request(frame,true);
      await edit('set',{nodeId:id,subObjectId:sub||null,prop:key,value});
    }catch(err){
      el.closest('.editline').querySelector('small').textContent=err.message;
      transport.request(frame,true);
    }
  });
});
function showHits(boxes){
  const el=$('#screen'),{width,height}=state.canvas;
  if(!el)return;
  el.querySelectorAll('.hit').forEach(e=>e.remove());
  const sorted=[...boxes];
  for(const component of new Set(boxes.filter(x=>x.interactiveOnly&&x.componentId).map(x=>x.componentId))){
    const items=boxes.filter(x=>x.componentId===component&&x.interactiveOnly).sort((a,b)=>a.zIndex-b.zIndex);
    let i=0;
    sorted.forEach((x,j)=>{if(x.componentId===component&&x.interactiveOnly)sorted[j]=items[i++]});
  }
  const list=sorted.filter(x=>x.box&&(!x.subObjectId||x.interactiveOnly)&&
    !(x.componentId&&!x.subObjectId&&x.semanticRole==='background-decor'&&x.nodeId==='field'&&subs(flat(current().nodes).find(n=>n.nodeId===x.componentId)||{}).length));
  const visible=$('#toVisible');
  if(visible)visible.hidden=list.some(x=>(x.componentId||x.nodeId)===selected&&(!subId||x.subObjectId===subId));
  const n=selectedNode();
  el.insertAdjacentHTML('beforeend',list.map(({nodeId,componentId,subObjectId,box:b,obb})=>{
    const key=componentId||nodeId,sub=subObjectId||null,chosen=selected===key&&sub===subId;
    const handles=chosen&&movable(n)?(can(n,'rotate')?'<i data-handle="rotate" title="旋转"></i>':'')+
      (can(n,'scale')?['tl','tr','bl','br'].map(c=>'<i class="'+c+'" data-handle="scale"></i>').join(''):''):'';
    let css='left:'+100*b.left/width+'%;top:'+100*b.top/height+'%;width:'+100*b.width/width+'%;height:'+100*b.height/height+'%';
    if(obb){
      const [a,d,,f]=obb,w=Math.hypot(d.x-a.x,d.y-a.y),l=Math.hypot(f.x-a.x,f.y-a.y);
      css='left:'+100*a.x/width+'%;top:'+100*a.y/height+'%;width:'+100*w/width+'%;height:'+100*l/height+'%;transform-origin:0 0;transform:rotate('+Math.atan2(d.y-a.y,d.x-a.x)+'rad)';
    }
    return '<button aria-label="选择 '+h(sub||key)+'" data-act="node" data-sub="'+h(sub||'')+'" data-id="'+h(key)+'" class="hit '+(chosen?'active ':'')+(locked(key,sub)?'locked ':'')+(problem?.nodeId===nodeId?'danger':'')+'" style="'+css+'">'+handles+'</button>';
  }).join(''));
}
function zone(){
  const {width:w,height:h}=state.canvas,s=Math.min(w,h)/1080;
  return {x:w-((h>w?96:64)+160)*s,y:((h>w?88:52)-10)*s,w:196*s,h:76*s};
}
const hasSignature=()=>project?.signatureEnabled??
  ((state.outputSignature??state.artDirection?.safeZones?.signature)?.enabled!==false);
function viewTools(){
  return '<div class="viewTools"><select aria-label="视口缩放" id="zoom">'+[0,.5,1,2].map(k=>'<option value="'+k+'" '+(viewport.zoom===k?'selected':'')+'>'+(k?k*100+'%':'适应窗口')+'</option>').join('')+'</select>'+
    '<label><input type="checkbox" id="snap" '+(viewport.snap?'checked':'')+'>吸附</label>'+
    (hasSignature()?'<label><input type="checkbox" id="signature" '+(viewport.signature?'checked':'')+'>显示输出角标</label>':'')+'</div>';
}
function bindViewport(el){
  const parent=el.parentElement,z=zone(),{width,height}=state.canvas;
  if(hasSignature())el.insertAdjacentHTML('beforeend','<div class="signatureZone" style="left:'+100*z.x/width+'%;top:'+100*z.y/height+'%;width:'+100*z.w/width+'%;height:'+100*z.h/height+'%"></div>');
  function apply(){
    const ratio=viewport.zoom?viewport.zoom*width/el.offsetWidth:1;
    el.style.transform='translate('+viewport.x+'px,'+viewport.y+'px) scale('+ratio+')';
  }
  const change=zoom=>{Object.assign(viewport,{zoom,x:0,y:0});$('#zoom').value=zoom;apply()};
  $('#zoom').onchange=e=>change(+e.target.value);
  $('#snap').onchange=e=>viewport.snap=e.target.checked;
  const init=async()=>{
    const t=transport;
    if(viewport.signature&&!t.signatureReady){
      if(!t.mounted||t.loadingSignature)return;
      t.loadingSignature=true;
      try{
        const signatureInit=await api('signature');
        if(t.active)t.port.postMessage({signatureInit});
      }catch(e){t.loadingSignature=false;throw e}
    }else t.request(frame,true);
  };
  if($('#signature'))$('#signature').onchange=e=>{viewport.signature=e.target.checked;run(init)};
  parent.onwheel=e=>{
    if(!e.ctrlKey)return;
    e.preventDefault();
    const levels=[0,.5,1,2];change(levels[Math.min(3,Math.max(0,levels.indexOf(viewport.zoom)-Math.sign(e.deltaY)))]);
  };
  let pan;
  parent.onpointerdown=e=>{
    if(e.button!==1)return;
    e.preventDefault();parent.setPointerCapture(e.pointerId);pan=[viewport.x-e.clientX,viewport.y-e.clientY];
  };
  parent.onpointermove=e=>{if(pan){viewport.x=e.clientX+pan[0];viewport.y=e.clientY+pan[1];apply()}};
  parent.onpointerup=parent.onlostpointercapture=()=>pan=null;
  apply();return apply;
}
function snapMove(g,e){
  $$('.guide').forEach(x=>x.remove());
  if(!viewport.snap||e.altKey||!g.box)return;
  const {width,height}=state.canvas,z=zone();
  for(const [key,start,length,limit,guides] of [
    ['dx','left','width',width,[0,width/2,width,...(hasSignature()?[z.x,z.x+z.w]:[])]],
    ['dy','top','height',height,[0,height/2,height,height*.84,height*.92,...(hasSignature()?[z.y,z.y+z.h]:[])]]]){
    const b=g.box,move=g.value[key]-g.before[key];
    if(!move)continue;
    const best=guides.flatMap(pos=>[0,.5,1].map(q=>({pos,d:pos-b[start]-q*b[length]-move}))).sort((a,b)=>Math.abs(a.d)-Math.abs(b.d))[0];
    if(Math.abs(best.d)>5)continue;
    g.value[key]+=Math.round(best.d);
    g.owner.screen.insertAdjacentHTML('beforeend','<i class="guide '+key+'" style="'+start+':'+100*best.pos/limit+'%"></i>');
  }
}
