// Public template controller. All positions below are measured on a 540 × 960 gate.
// Clock is frame-indexed. No client media, timers, network or storage.
function createPerformance(container, info, props) {
  const canvas = document.createElement('canvas');
  canvas.width=info.width; canvas.height=info.height;
  canvas.style.cssText='position:absolute;display:block;inset:0;width:100%;height:100%;object-fit:contain';
  container.replaceChildren(canvas);
  const ctx=canvas.getContext('2d');
  const p=Object.fromEntries(info.params.map(t=>[t.key,props[t.key]??t.value]));
  const palette={roofTint:p.accent==='#ed1015'?null:p.accent,
    pierTint:p.blue==='#125bd4'?null:p.blue,baseTint:p.stone==='#9a9a9a'?null:p.stone};
  const clamp=x=>Math.min(1,Math.max(0,x));
  const read=(v,t)=>{
    const k=Math.floor(t);
    if(k<0)return v[0];
    return k>=v.length-1?v.at(-1):v[k]+(t-k)*(v[k+1]-v[k]);
  };
  const sans='"Microsoft YaHei","PingFang SC",Aqin,sans-serif';
  let regions;
  function region(id,x,y,w,h,role='foreground-text',evidence={}){
    const x0=Math.max(0,x),y0=Math.max(0,y);
    const width=Math.min(540,x+w)-x0,height=Math.min(960,y+h)-y0;
    if(width>0&&height>0)regions.push({id,semanticRole:role,...evidence,
      box:{left:x0*2,top:y0*2,width:width*2,height:height*2}});
  }
  function label(id,s,x,y,size,width,color='#fff',font='bold '+size+'px '+sans,stroke=0){
    ctx.font=font;ctx.textAlign='left';ctx.textBaseline='top';ctx.fillStyle=color;
    ctx.fillText(s,x,y,width);
    if(stroke){ctx.lineWidth=stroke;ctx.strokeStyle=color;ctx.strokeText(s,x,y,width)}
    region(id,x,y,Math.min(width,ctx.measureText(s).width)+2,size+5,'foreground-text',{drawnText:s});
  }
  function renderHouse(step,t,u) {
    const closing=step.kind==='return',n=info.count;
    const a=closing?clamp((t-7)/11):0;
    const alpha=closing?[1-.74*a,1-.68*a,1]:[clamp((t+.5)/14),clamp((t-5)/15),clamp((t-7)/15)];
    const z=closing?1:1+.07155*u;
    const pillars=Sculpture.draw(ctx,0,palette,alpha,{zoom:z,count:n});
    const dx=closing?0:read([-560,-560,-560,-560,-560,-265,-213,-165,-87,-58,-36,-19,-8,-2,0],t);
    const xx=(38-270)*z+270+dx;
    label('brand',p.brand,xx,(57-480)*z+480,28,330,p.accent);
    label('headline',p.headline,xx,(98-480)*z+480,83,388);
    label('subtitle',p.subhead,xx,(187-480)*z+480,83,404);
    label('category',p.category,xx,(281-480)*z+480,23,403,'#d1d1d2','23px '+sans);
    region('house',100,320,425,483,'foreground-card',{pillars});
    const points=closing?[[p.foundation,691,163,719,clamp((t-23)/12)]]:
      [[p.position,399,188,443,clamp((t-20)/12)],
       [p.pillars,562,171,596,clamp((t-29)/12)]];
    for(const [i,[s,y,b,c,o]] of points.entries()){
      if(!o)continue;
      ctx.save();ctx.globalAlpha=o;
      label('callout-'+i,s,27,y-10,19,111);
      ctx.beginPath();ctx.moveTo(27,y+15);ctx.lineTo(b-25,y+15);
      ctx.lineTo((b-270)*z+270,(c-480)*z+480);ctx.strokeStyle='#ffffffab';ctx.lineWidth=.85;ctx.stroke();
      ctx.beginPath();ctx.arc((b-270)*z+270,(c-480)*z+480,2.7,0,Math.PI*2);ctx.fill();ctx.restore();
    }
  }
  function renderChapter(step,t,u) {
    const n=step.number,track=chapterTracks[n-1];
    Sculpture.draw(ctx,n,palette,[1,1,1],{zoom:1+track.zoom*u});
    region('monolith',0,0,220,761,'foreground-card');
    if(t<track.enter)return;
    const x=229+read(track.x,t-track.enter);
    label('section','Part.0'+n,x,190,54,277,p.accent,'italic 54px "Times New Roman",serif');
    if(!['1','2'].includes(p.lines??'2'))throw Error('标题行数须为 1 或 2');
    for(let i=0;i<Number(p.lines??2);i++)label('line-'+i,p['q'+n+i],x,251+i*84,68,292,'#fff',
      '68px SimSun,"Songti SC","Noto Serif SC",serif',2.2);
  }
  return {stage:canvas,ready:Promise.resolve(),fit(){},events:[],bounds:()=>regions,
    render(f){
      const step=info.steps.find(s=>f<s.end)||info.steps.at(-1);
      const local=Math.max(0,f-step.start),u=clamp(local/(step.end-step.start-1));
      regions=[];
      ctx.save();ctx.setTransform(2,0,0,2,0,0);
      ctx.clearRect(0,0,540,960);
      const t=local*28/60;
      if(step.kind==='chapter')renderChapter(step,t,u);else renderHouse(step,t,u);
      ctx.restore();
      return regions;
    }};
}
