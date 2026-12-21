/* The guide, Motion studio and standalone clips share the seconds-based demo API. */
(()=>{
  const root=document.getElementById('host'), units=window.motionUnits;
  let current,params={},time=0,version=0,instance,stamp;
  const duration=units.at(-1).end/60;
  const setParams=source=>{Object.assign(params,source)};
  async function renderAt(t,continuous=false){
    const request=++version;
    time=Math.max(0,Math.min(duration,Number(t)||0));
    const frame=Math.min(units.at(-1).end-1,Math.floor(time*60+1e-6));
    const unit=units.find(x=>x.end>frame);
    const next=JSON.stringify(unit.params.map(p=>params[p.key]??p.value));
    if(continuous!==true||current!==unit||stamp!==next){
      instance=createPerformance(root,unit,params);
      current=unit;
      stamp=next;
      window.SFX=instance.events;
    }
    await instance.ready;
    if(request===version)await instance.render(frame-unit.start);
  }
  const ready=renderAt(0);
  window.motionDemo={duration,ready,renderAt,setParams};
  window.renderAt=renderAt;
  new ResizeObserver(()=>instance?.fit()).observe(root);
  const signal=()=>{if(parent!==window)parent.postMessage({type:'motion-demo:ready'},'*')};
  ready.then(signal);
  // Keep only the newest playhead while the previous unit is measuring its DOM.
  // Replacing its shadow tree before ready resolves breaks native portrait layouts.
  let pending, drawing=false;
  async function requestDraw(t,continuous=false){
    pending={t,continuous};
    if(drawing)return;
    drawing=true;
    try{
      while(pending){
        const next=pending;
        pending=null;
        await renderAt(next.t,next.continuous);
      }
    }finally{drawing=false}
  }
  addEventListener('message',async event=>{
    if(event.source!==parent||parent===window)return;
    const msg=event.data;
    await ready;
    if(msg?.type==='motion-demo:init')signal();
    if(msg?.type==='motion-demo:seek')await requestDraw(msg.time,!!msg.continuous);
    if(msg?.type==='motion-demo:params'&&msg.values){setParams(msg.values);await requestDraw(pending?.t??time)}
  });
})();
