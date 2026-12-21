'use strict';
const guide=JSON.parse(document.getElementById('guide-data').textContent);
const byId=id=>document.getElementById(id);
const players=[], values=Object.fromEntries(guide.demos[0].params.map(p=>[p.key,p.value]));
let active=null;
function make(parent,tag,text){
  const el=document.createElement(tag);
  if(text!==undefined)el.textContent=text;
  parent.append(el);
  return el;
}
function makeDemo(parent,demo){
  const box=byId('player').content.firstElementChild.cloneNode(true);
  box.id='demo-'+demo.id;
  box.dataset.demo=JSON.stringify(demo);
  const el=key=>box.querySelector(key), frame=el('iframe'), play=el('.play'), seek=el('.seek');
  const main=demo.id==='sequence';
  const send=message=>frame.contentWindow.postMessage(message,'*');
  const sendValues=()=>send({type:'motion-demo:params',values});
  seek.max=demo.duration;
  let t=demo.initialTime, last=0, raf;
  const draw=()=>{
    seek.value=t;
    el('output').textContent=t.toFixed(2)+' / '+demo.duration.toFixed(2)+' s';
    send({type:'motion-demo:seek',time:t,continuous:active===box});
    if(main)byId('stages').querySelectorAll('button').forEach(b=>
      b.classList.toggle('current',+b.dataset.time<=t&&t<+b.dataset.end));
  };
  function pause(){
    cancelAnimationFrame(raf);
    play.textContent='播放';
    if(main)byId('allPause').textContent='播放编排 ▷';
    if(active===box)active=null;
  }
  function tick(now){
    if(active!==box)return;
    if(last)t=Math.min(demo.duration,t+(now-last)/1000*Number(el('.speed').value));
    last=now;
    draw();
    if(t<demo.duration)raf=requestAnimationFrame(tick);
    else pause();
  }
  play.onclick=()=>{
    if(active===box)return pause();
    active?.pause();
    active=box;
    if(t>=demo.duration)t=0;
    play.textContent='暂停';
    if(main)byId('allPause').textContent='暂停编排 Ⅱ';
    last=0;
    raf=requestAnimationFrame(tick);
  };
  box.pause=pause;
  box.seek=value=>{pause();t=Math.min(demo.duration,Math.max(0,value));draw()};
  box.setParams=()=>{sendValues();draw()};
  seek.oninput=()=>box.seek(+seek.value);
  el('.reset').onclick=()=>box.seek(0);
  frame.title=demo.title;
  frame.onload=()=>send({type:'motion-demo:init'});
  window.addEventListener('message',e=>{
    if(e.source!==frame.contentWindow||e.data?.type!=='motion-demo:ready')return;
    box.dataset.ready='true';
    box.querySelectorAll('[disabled]').forEach(node=>node.disabled=false);
    box.setParams();
  });
  // Only the locally unpacked guide needs access to its sibling files. The
  // engine imports demos directly in the offline browser, never this page.
  if(location.protocol==='file:')frame.sandbox.add('allow-same-origin');
  frame.src=demo.src;
  parent.append(box);
  players.push(box);
  return box;
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)active?.pause()});
window.addEventListener('message',e=>{
  if(e.source!==parent)return;
  if(e.data?.type==='motion:visibility'&&!e.data.visible)active?.pause();
});
