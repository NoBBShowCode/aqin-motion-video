// Local, seekable 60 fps stage. The host injects meta and cfg when pinning the component.
let bank,c,regions;
const images=new Map();
export function mount(el,assets){
  bank=assets;
  const canvas=document.createElement('canvas');
  [canvas.width,canvas.height]=cfg.size;
  canvas.style.cssText='position:absolute;inset:0;width:100%;height:100%';
  el.replaceChildren(canvas);
  c=canvas.getContext('2d',{alpha:false,willReadFrequently:true});
}
export function getSemanticBounds(){return regions}
async function load(key,frame){
  const asset=bank[key],src=asset?.src??asset?.frames?.[frame];
  if(!src)throw Error('Missing shot media '+key+' @ '+frame);
  if(images.get(key)?.src===src)return images.get(key).im;
  const im=new Image();im.src=src;await im.decode();images.set(key,{src,im});return im
}
export async function renderAt(frame,p,{outputFrame}){
  const f=Math.round(frame),D=cfg.duration,k=cfg.kind,u=f/D,t=f/60;
  const media=await Promise.all(cfg.slots.map(([key,offset])=>load(key,offset+f)));
  if(k==='host')media.push(await load('voice',outputFrame));
  const [im,im2]=media,R=p.accent,W='#fff9ef',K='#0a0b0f',G='#c2c3c6';
  const w=cfg.size[0]/2,h=cfg.size[1]/2,wide=w>h,pi=Math.PI;
  const sat=q=>Math.max(0,Math.min(1,q)),ease=(n,d=24)=>1-(1-sat((f-n)/d))**4;
  const swing=(n,d=16)=>.5-.5*Math.cos(pi*sat((f-n)/d));
  const a=ease(0),beat=swing(p.beat-10,20),hit=ease(p.beat-5,15);
  const move=(x,y,r,s,fn)=>{c.save();c.translate(x,y);c.rotate(r);c.scale(s,s);fn();c.restore()};
  const fade=(v,fn)=>{if(v<=0)return;c.save();c.globalAlpha*=sat(v);fn();c.restore()};
  const grad=(x,y,X,Y,...cols)=>{const g=c.createLinearGradient(x,y,X,Y);cols.forEach((v,i)=>g.addColorStop(i/(cols.length-1),v));return g};
  const box=(x,y,b,d,col,r=0)=>{c.fillStyle=col;c.beginPath();c.roundRect(x,y,b,d,r);c.fill()};
  const line=(x,y,X,Y,col,th=1)=>{c.beginPath();c.moveTo(x,y);c.lineTo(X,Y);c.strokeStyle=col;c.lineWidth=th;c.stroke()};
  const ring=(x,y,r,col,th=0,q=1)=>{
    c.beginPath();c.arc(x,y,r,-pi/2,(2*q-.5)*pi);
    if(th){c.lineWidth=th;c.strokeStyle=col;c.stroke()}else{c.fillStyle=col;c.fill()}
  };
  function photo(pic,x,y,b,d,z=1,fit=false,cx=.5,cy=.5){
    const r=(fit?Math.min:Math.max)(b/pic.naturalWidth,d/pic.naturalHeight)*z;
    const dw=pic.naturalWidth*r,dh=pic.naturalHeight*r;
    c.save();c.beginPath();c.rect(x,y,b,d);c.clip();
    c.drawImage(pic,x+(b-dw)*cx,y+(d-dh)*cy,dw,dh);c.restore()
  }
  function card(pic,x,y,b,d,r,s=1,fit=false){
    move(x,y,r,s,()=>{
      c.shadowBlur=28;c.shadowColor='#000a';c.shadowOffsetY=12;
      box(-b/2-4,-d/2-4,b+8,d+8,W,3);c.shadowColor='transparent';
      photo(pic,-b/2,-d/2,b,d,1,fit)
    })
  }
  function label(key,x,y,size,max,col,center=false){
    const value=p[key];if(!value||c.globalAlpha<.03)return;
    const font=n=>'bold '+n+'px "Microsoft YaHei",Aqin,sans-serif';
    c.font=font(size);size=Math.min(size,size*max/Math.max(1,c.measureText(value).width));c.font=font(size);
    const len=Math.min(max,c.measureText(value).width);
    c.textBaseline='middle';c.textAlign=center?'center':'left';c.fillStyle=col;c.fillText(value,x,y,max);
    regions.push({id:'entity-'+({heading:0,after:1,before:2})[key],semanticRole:'foreground-text',drawnText:value,
      box:{left:2*(center?x-len/2:x),top:2*(y-size*.62),width:2*len,height:size*2.48}})
  }
  function bracket(x,y,width,height,r=20){
    for(const i of [-1,1])for(const j of [-1,1]){
      const X=x+width*i/2,Y=y+height*j/2;line(X,Y,X-i*r,Y,R,3);line(X,Y,X,Y-j*r,R,3)
    }
  }
  function podium(x,y){
    box(x-103,y,206,125,grad(x-103,0,x+103,0,K,'#595962','#191a20','#090a0d','#5d5e64',K));
    c.beginPath();c.ellipse(x,y,103,19,0,0,2*pi);c.fillStyle=grad(0,y-24,0,y+20,'#50545a','#edebe7','#5e6168');c.fill();
  }
  c.reset();c.setTransform(2,0,0,2,0,0);
  regions=[{id:'field',semanticRole:'background-decor',box:{left:0,top:0,width:2*w,height:2*h}}];
  box(0,0,w,h,grad(0,0,w,h,K,'#23242d',K));
  const glow=c.createRadialGradient(215,240,0,215,240,485);
  glow.addColorStop(0,R+'47');glow.addColorStop(1,'#00000000');box(0,0,w,h,glow);
  const full=k==='host'||k==='focus'||k==='camera'||k==='clock'||k==='recall';
  if(im&&full){
    const host=k==='host';
    const region=host&&wide?534:w;
    photo(im,0,0,region,h,host?1+(p.zoom??0)*swing(0,D)/100:1+.07*u,host&&wide,
      (p.cx??50)/100,(p.cy??50)/100);
    if(k==='focus'&&im2)fade(beat,()=>photo(im2,0,0,w,h,1.07-.07*u));
    if(!host)box(0,0,w,h,'#06070a42')
  }
  if(im&&!full){
    fade(.21,()=>photo(im,0,0,w,h,1.18+.08*u))
  }
  // Left-hand stage in landscape. Portrait reserves the bottom quarter for type and captions.
  c.save();
  if(wide){c.translate(38,-18);c.scale(.84,.84)}
  if(k==='receipt'){
    for(let i=0;i<2;i++){
      const side=i?1:-1;
      move(270+side*(85+38*a),314-45*a+side*32,side*.24,1,()=>{
        c.shadowColor='#0009';c.shadowBlur=24;box(-86,-142,172,284,W,2);c.shadowColor='transparent';
        for(let j=0;j<13;j++)box(-71,-114+j*14,50+((j*23)%83),j?2:7,'#39363a');
        for(let j=0;j<39;j++)box(-71+j*3.6,78,1+j%3,34,K);
        fade(hit,()=>move(4,8,-.38,1.5-.5*hit,()=>{
          ring(0,0,46,R,5);ring(0,0,39,R,1);line(-23,0,-6,17,R,6);line(-6,17,25,-17,R,6)
        }))
      })
    }
    if(im)card(im,274,480+58*(1-a),266,160,-.055,.95+.05*a,true)
  }else if(k==='proof'||k==='sketch'){
    const draft=k==='sketch';
    if(draft)for(let i=0;i<21;i++)line(22,82+i*24,514,82+i*24,'#ffffff1c');
    card(im,268,327+50*(1-a),454,384,draft?-.084+.095*u:0,.93+.07*a,true);
    if(draft){
      const j=swing(1,Math.min(60,p.beat+12));line(70,512,70+390*j,490,R,4);
      if(im2)fade(hit,()=>card(im2,388,452,182,136,.075,1.24-.24*hit,true))
    }else bracket(268,327,480-16*beat,412-16*beat)
  }else if(k==='clock'){
    const X=270,Y=316;
    ring(X,Y,193,'#0b0d177d');
    for(let j=0;j<60;j++){
      const q=pi*j/30,r=j%5?163:149;
      line(X+Math.sin(q)*r,Y-Math.cos(q)*r,X+Math.sin(q)*171,Y-Math.cos(q)*171,W,2)
    }
    ring(X,Y,182,R,6,.04+.91*swing(0,D));
    line(X,Y,X+Math.sin(t*4)*130,Y-Math.cos(t*4)*130,R,6);
    line(X,Y,X-67,Y-56,W,7);ring(X,Y,10,W)
  }else if(k==='camera'){
    bracket(270,317,454-30*beat,426-22*beat,32);
    ring(86,149,7,R);ring(270,317,85-29*beat,'#ffffffaa',2);
    for(let i=0;i<6;i++)move(270,317,pi*i/3+beat,1,()=>line(0,-130,0,-91,W,2));
    fade(.32*Math.max(0,1-Math.abs(f-p.beat)/5),()=>box(22,86,496,462,W))
  }else if(k==='parts'){
    if(media.length===1){
      card(im,239,296,361,352,-.045,.93+.07*a,true);
      const X=361,Y=394-44*beat;
      c.save();c.beginPath();c.arc(X,Y,112,0,pi*2);c.clip();
      photo(im,X-115,Y-115,230,230,1.35+.72*beat);c.restore();ring(X,Y,113,R,5);
      line(X+80,Y+80,X+127,Y+127,W,12)
    }else{
      media.forEach((pic,i)=>{
        const q=i*2*pi/media.length-.9,r=70+116*beat;
        const x=270+r*Math.cos(q),y=315+r*Math.sin(q);
        line(270,315,x,y,'#fef5e7b0',2);
        card(pic,x,y,143,125,.07*Math.sin(q),.84+.16*a,true)
      });
      ring(270,315,9,R)
    }
  }else if(k==='album'||k==='badge'){
    const medallion=k==='badge',count=media.length;
    for(let i=0;i<3;i++)ring(270,323,145+i*47,'#ffffff36',1);
    media.forEach((pic,i)=>{
      const q=i*2*pi/count-1.94+.17*u,s=ease(i*Math.min(6,D/26),23);
      const x=medallion?270+184*Math.cos(q):i===count-1&&count%2?270:150+i%2*239;
      const y=medallion?323+199*Math.sin(q):80+(Math.floor(i/2)+.5)*465/Math.ceil(count/2);
      card(pic,x,y+65*(1-s)+6*Math.sin(t+i),medallion?165:211,medallion?116:Math.min(236,398/Math.ceil(count/2)),
        (i%2?1:-1)*(.09-.04*u),.52+.48*s)
    });
    if(medallion){
      if(!count)for(let i=0;i<34;i++){
        const q=i*2*pi/34+t*.31,r=148+i%3*34;
        ring(270+Math.cos(q)*r,323+Math.sin(q)*r,i%5?3:8,i%3?W:R)
      }
      const r=101+18*hit;
      ring(270,323,r+5,grad(162,201,375,453,W,'#50545c',W));
      ring(270,323,r,grad(230,209,270,433,R,'#580510'));ring(270,323,r-8,'#ffdfdfb0',1)
    }
  }else if(k==='path'){
    for(let i=0;i<13;i++)line(270+(i-6)*17,195,270+(i-6)*75,562,'#ffffff22');
    [0,1].forEach(i=>{
      const x=143+249*i,y=398-94*i;podium(x,y);
      if(media[i])card(media[i],x,y-78,157,114,i?.072:-.06,.94+.06*a,true);
      else {ring(x,y-53,44,i?R:W);ring(x-9,y-65,19,'#ffffff52')}
    });
    for(let i=0;i<20;i++)ring(149+12*i,444-4.6*i,3,i<20*beat?R:W)
  }else if(!im&&k==='focus'){
    [0,1].forEach(i=>{
      const v=i?beat:1-beat,x=148+244*i,y=337;
      ring(x,y,96,'#ffffff11');ring(x,y,86,v>.5?R:G,3);ring(x,y,52+23*v,v>.5?R:'#656978')
    })
  }else if(k==='recall'&&!im){
    for(let i=0;i<5;i++)ring(270,320,68+34*i,'#fff6e885',2,.18+.8*swing(i*6,54));
    ring(270,320,54+12*hit,R);ring(270,320,31,W,2)
  }
  c.restore();
  if(wide)box(435,0,525,540,grad(435,0,930,0,'#090a0d00','#090a0dec',K));
  box(0,wide?300:425,w,h,grad(0,wide?300:425,0,h,'#090a0d00','#090a0dcc',K));
  const tx=wide?534:38,ty=wide?195:634,max=wide?388:465;
  if(k==='badge'){
    label('heading',wide?265:270,wide?253:323,43,wide?154:187,W,true)
  }else{
    box(tx,ty-54,54*a,4,R);
    label('heading',tx,ty+16*(1-a),wide?45:53,max,W)
  }
  if(k==='focus'||k==='path'){
    const x=wide?618:143,y=wide?299:724,delta=wide?202:249;
    if(k==='focus')bracket(x+beat*delta,y,wide?183:211,84);
    else line(x+82,y,x+delta-82,y,R,3);
    label('before',x,y,43,wide?161:190,beat>.5?G:W,true);
    label('after',x+delta,y,43,wide?161:190,beat>.5?W:G,true)
  }else{
    const y=wide?278:715;
    fade(hit,()=>label('after',tx,y+11*(1-hit),wide?53:64,max,k==='badge'?W:R));
    if(k==='recall')box(tx,y+44,max*.7*hit,5,R)
  }
  const wipe=cfg.enter&&f<12?1-swing(0,12):cfg.exit?swing(D-13,12):0;
  if(wipe>0){
    const x=cfg.enter&&f<12?-w-118+(w+110)*wipe:w+84-(w+110)*wipe;
    move(x,0,.068,1,()=>{box(0,-160,w+115,h+320,R);box(18,-160,w+75,h+320,K)})
  }
}
