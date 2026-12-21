'use strict';
const {board,demos,canvas}=guide;
document.documentElement.style.setProperty('--aspect',canvas.width+'/'+canvas.height);
document.body.classList.toggle('tall',canvas.width<canvas.height);
byId('dimensions').textContent=canvas.width+' × '+canvas.height+' · 60 fps';
const sequence=makeDemo(byId('sequence'),demos[0]);
byId('allPause').onclick=()=>sequence.querySelector('.play').click();
for(const demo of demos.slice(1)){
  const section=make(byId('clips'),'section');
  section.className='tile';
  make(section,'h3',demo.title);
  make(section,'p',demo.description);
  makeDemo(section,demo);
}
function update(){
  for(const demo of players)demo.setParams();
  document.documentElement.style.setProperty('--accent',values.accent);
  byId('typeSample').textContent=values.title||values.concept||values[demos[0].params[0].key];
  byId('inputs').querySelectorAll('[data-preset]').forEach((btn,i)=>{
    btn.setAttribute('aria-pressed',Object.keys(values).every(k=>values[k]===demos[0].presets[i].values[k]));
  });
}
const presets=make(byId('inputs'),'div');
for(const p of demos[0].presets){
  const btn=make(presets,'button',p.label);
  btn.dataset.preset=p.label;
  btn.onclick=()=>{
    Object.assign(values,p.values);
    for(const el of byId('inputs').querySelectorAll('input'))el.value=values[el.dataset.key];
    sequence.seek(demos[0].initialTime);
    update();
  };
}
if(demos[0].params.length>6){
  const box=byId('inputs'), menu=make(box,'select');
  menu.style.cssText='width:100%;min-width:0;padding:8px;border:1px solid #ccd5e6;border-radius:8px';
  menu.setAttribute('aria-label','调整镜头组');
  for(const clip of demos.slice(1))make(menu,'option',clip.title);
  function showClip(){
    const clip=demos[1+menu.selectedIndex];
    for(const el of box.querySelectorAll('label')){
      el.style.display=clip.params.some(p=>p.key===el.querySelector('input').dataset.key)?'':'none';
    }
    sequence.seek(demos.slice(1,1+menu.selectedIndex).reduce((t,x)=>t+x.duration,0)+clip.initialTime);
  }
  menu.onchange=showClip;
  const deepLink=/^#clip-(\d+)$/.exec(location.hash);
  if(deepLink&&demos[+deepLink[1]])menu.selectedIndex=+deepLink[1]-1;
  queueMicrotask(showClip);
}
for(const p of demos[0].params){
  const label=make(byId('inputs'),'label',p.label);
  label.style.overflowWrap='anywhere';
  const input=make(label,'input');
  input.type=p.type;input.dataset.key=p.key;input.value=p.value;
  if(p.maxLength)input.maxLength=p.maxLength;
  input.oninput=()=>{
    if(!input.value.trim())return;
    values[p.key]=input.value;
    if(p.type==='text'){
      const i=demos.slice(1).findIndex(d=>d.params.some(x=>x.key===p.key));
      const start=demos.slice(1,i+1).reduce((sum,d)=>sum+d.duration,0);
      sequence.seek(start+demos[i+1].initialTime);
    }
    update();
  };
}
if(demos[0].params.length<=6){
  const i=demos.findIndex(d=>'#'+d.id===location.hash);
  if(i>0)sequence.seek(demos.slice(1,i).reduce((sum,d)=>sum+d.duration,0)+demos[i].initialTime);
}
byId('typeNote').textContent=board.typography;
let timer;
for(const color of board.palette){
  const swatch=make(byId('colors'),'button',color);
  swatch.style.setProperty('--color',color);
  swatch.dataset.color=color;
  swatch.onclick=async()=>{
    try{await navigator.clipboard.writeText(color);byId('toast').textContent='已复制 '+color}
    catch{byId('toast').textContent=color}
    clearTimeout(timer);timer=setTimeout(()=>byId('toast').textContent='',1600);
  };
}
function jump(parent,time){
  const btn=make(parent,'button');
  btn.dataset.time=time;
  btn.onclick=()=>{
    active?.pause();
    sequence.seek(time);
    sequence.scrollIntoView({block:'center',behavior:'instant'});
  };
  return btn;
}
for(const stage of board.stages){
  const btn=jump(byId('stages'),stage.start);
  btn.dataset.end=stage.end;
  make(btn,'span',stage.start.toFixed(2)+' s');
  make(btn,'strong',stage.label);
}
for(const ref of board.frames){
  const btn=jump(byId('frames'),ref.timeSeconds);
  const stage=board.stages.find(s=>ref.timeSeconds>=s.start&&ref.timeSeconds<s.end);
  const img=make(btn,'img');
  img.src=ref.path;img.alt=stage.label;
  make(btn,'span',stage.label);
  make(btn,'small',ref.timeSeconds.toFixed(2)+' s');
}
for(const rule of guide.rules)make(document.querySelector('.rules ol'),'li',rule);
byId('notice').textContent=guide.notice;
for(const btn of document.querySelectorAll('[data-tab]'))btn.onclick=()=>{
  active?.pause();
  for(const key of ['source','board'])byId(key+'-view').hidden=btn.dataset.tab!==key;
  document.querySelectorAll('[data-tab]').forEach(t=>t.setAttribute('aria-pressed',t===btn));
};
update();
if(parent!==window){
  parent.postMessage({type:'motion:ready'},'*');
  new ResizeObserver(()=>parent.postMessage({type:'motion:height',height:document.documentElement.scrollHeight},'*')).observe(document.body);
}
document.body.dataset.guideReady='true';
