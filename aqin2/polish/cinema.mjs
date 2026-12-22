// Scene-local, deterministic portrait camera. The host binds source offsets in cfg.
let ctx,bank,boxes;
const cache=new Map();
// Evaluate in local frames, including random seeks. Contact is exactly the editable land cue.
function pressAt(dt,pressure){
 const gain=pressure/100;
 const lift=dt<0?1-Math.min(1,Math.max(0,1+dt/11))**2:1-(1-Math.min(1,dt/13))**2;
 const impulse=dt<0||dt>=18?0:Math.exp(-dt/4.3)*Math.cos(dt*.54)*(1-dt/18)*gain;
 return {lift,impulse,ink:dt>=0,opacity:Math.min(1,(1-lift)*3)};
}
// Parallel planes in front of a pinhole camera. Depth increases away from the lens.
function dollyAt(f,beat,travel,depth){
 const u=Math.max(0,Math.min(1,f/Math.max(24,beat+12)));
 const q=u*u*(3-2*u)*travel/100;
 const distance=depth-.068*q;
 return {dx:-16*q/distance,scale:depth/distance};
}
// Choose rows by usable image area, with enough overscan for the maximum camera move.
// Evaluate candidate layouts at a fixed gutter so the grid never flips during expansion.
function productGrid(items,gap){
 const n=items.length;
 function layout(cols,gutter){
   const rows=Math.ceil(n/cols),height=(414-(rows-1)*gutter)/rows;
   return items.map((img,j)=>{
     const row=Math.floor(j/cols),count=Math.min(cols,n-row*cols);
     const width=(476-(count-1)*gutter)/count;
     const k=Math.min(width/img.naturalWidth,height/img.naturalHeight);
     const b=img.naturalWidth*k,l=img.naturalHeight*k;
     return {x:32+(j%cols)*(width+gutter)+(width-b)/2,y:312+row*(height+gutter)+(height-l)/2,b,l}
   })
 }
 let best=1,score=-1;
 for(let cols=1;cols<=n;cols++){
   const area=layout(cols,12).reduce((sum,r)=>sum+Math.sqrt(r.b*r.l),0);
   if(area>score){best=cols;score=area}
 }
 return layout(best,gap)
}
function curtainX(f,d,enter){
 // One continuous leftward pass. At the cut both slanted edges are beyond the canvas.
 const u=Math.max(0,Math.min(1,(enter?14+f:f-d+14)/28));
 return 660-1540*(u*u*(3-2*u));
}
export function mount(element,assets){
 const cv=document.createElement('canvas');cv.width=1080;cv.height=1920;cv.style.cssText='position:absolute;width:100%;height:100%;inset:0';
 element.replaceChildren(cv);ctx=cv.getContext('2d',{alpha:false,willReadFrequently:true});bank=assets;
}
export function getSemanticBounds(){return boxes}
async function load([id,start],f){
 const data=bank[id],url=data.src??data.frames[start+f];
 if(!url)throw Error('Missing media '+id+' '+(start+f));
 if(cache.get(id)?.url===url)return cache.get(id).im;
 const im=new Image();im.src=url;await im.decode();cache.set(id,{im,url});return im
}
export async function renderAt(frame,p,{outputFrame}){
 const {kind,duration:D,images}=cfg,f=Math.round(frame),t=f/60,u=f/D,pi=Math.PI;
 const media=await Promise.all(images.map(item=>load(item,f))),[im,im2,im3]=media;
 const c=ctx,w=540,h=960,R=p.accent||'#f22135',W='#fff8ee',K='#0a0a0d',G='#d1c6b9',B=p.blue||'#236be9';
 const beat=p.beat??cfg.beat??Math.round(.45*D);
 c.reset();c.setTransform(2,0,0,2,0,0);
 boxes=[{id:'field',semanticRole:'background-decor',box:{left:0,top:0,width:1080,height:1920}}];
 const sat=v=>Math.max(0,Math.min(1,v)),lin=(a,b,q)=>a+(b-a)*q;
 const go=(n=0,d=29)=>1-(1-sat((f-n)/d))**4,sw=(n=0,d=25)=>.5-.5*Math.cos(pi*sat((f-n)/d));
 const at=(a,fn)=>{if(a<=0)return;c.save();c.globalAlpha*=sat(a);fn();c.restore()};
 function move(x,y,r,s,fn){c.save();c.translate(x,y);c.rotate(r);c.scale(s,s);fn();c.restore()}
 function plane(depth,y,fn){
   const view=dollyAt(f,beat,p.travel??0,depth);
   move(270+view.dx,y,0,view.scale,()=>{c.translate(-270,-y);fn()})
 }
 const stops=(g,cols)=>{cols.forEach((v,i)=>g.addColorStop(i/(cols.length-1),v));return g};
 const grad=(x,y,X,Y,...a)=>stops(c.createLinearGradient(x,y,X,Y),a);
 const box=(x,y,d,e,col,r=0)=>{c.fillStyle=col;c.beginPath();c.roundRect(x,y,d,e,r);c.fill()};
 const circle=(x,y,r,col,th=0,end=1,start=-.25)=>{c.beginPath();c.arc(x,y,r,2*pi*start,2*pi*(start+end));if(th){c.lineWidth=th;c.strokeStyle=col;c.stroke()}else{c.fillStyle=col;c.fill()}};
 const line=(x,y,X,Y,col,th=1)=>{c.strokeStyle=col;c.lineWidth=th;c.beginPath();c.moveTo(x,y);c.lineTo(X,Y);c.stroke()};
 function poly(points,col){c.beginPath();points.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));c.closePath();c.fillStyle=col;c.fill()}
 const glow=(x,y,r,col)=>box(0,0,w,h,stops(c.createRadialGradient(x,y,0,x,y,r),[col,'#00000000']));
 function shadow(a,dy,fn){c.save();c.shadowBlur=a;c.shadowOffsetY=dy;c.shadowColor='#000000bf';fn();c.restore()}
 const wash=(y=310,d=640)=>box(0,y,540,964-y,grad(0,y,0,y+d,'#08090b00','#08090b69','#08090bea','#08090b'));
 function photo(img,x=0,y=0,b=540,l=960,z=1,ox=.5,oy=.5,fit=false,r=0){
  const k=(fit?Math.min:Math.max)(b/img.naturalWidth,l/img.naturalHeight)*z;
  c.save();c.beginPath();c.roundRect(x,y,b,l,r);c.clip();let dw=img.naturalWidth*k,dh=img.naturalHeight*k;
  c.drawImage(img,x-(dw-b)*ox,y-(dh-l)*oy,dw,dh);c.restore()
 }
 // An unsegmented photo owns the field. Feather its upper and lower edges into the title space.
 function setting(img){
   plane(2.8,523,()=>{
     const height=Math.min(1040,550*img.naturalHeight/img.naturalWidth);
     const y=534-height/2,fade=Math.min(105,height*.2);
     photo(img,-5,y,550,height,1,.5,.5);
     box(0,0,540,y+fade,grad(0,y,0,y+fade,K,K+'00'));
     box(0,y+height-fade,540,960,grad(0,y+height-fade,0,y+height,K+'00',K))
   });
   box(0,0,540,422,grad(0,0,0,422,K,'#0a0a0ddc','#0a0a0d00'));
   wash(652,220)
 }
 function type(s,x,y,fs,col=W,width=460,align='center',family='display',id){
  let face=(family==='serif'||family==='song')?'Georgia,"SimSun","Songti SC",serif':family==='mono'?'Consolas,monospace':'"Microsoft YaHei",Aqin,sans-serif';
  if(!s)return;
  const font=v=>(family==='italic'?'italic ':'')+(family==='mono'||family==='light'?'500 ':'bold ')+v+'px '+(family==='italic'?'Georgia,SimSun,serif':face);
  c.font=font(fs);fs=Math.min(fs,width/(Math.max(1,c.measureText(s).width)/fs));c.font=font(fs);
  c.textAlign=align;c.textBaseline='middle';c.fillStyle=col;c.fillText(s,x,y,width);
  if(id&&c.globalAlpha>.02){
   const ww=Math.min(width,c.measureText(s).width);
   boxes.push({id,semanticRole:'foreground-text',drawnText:s,box:{left:2*(x-(align==='center'?ww/2:align==='right'?ww:0)),top:2*(y-.62*fs),width:2*ww,height:2.48*fs}});
  }
 }
 function edge(kicker=p.k,x=32,y=87,col=W){
    box(x,y-10,32*go(0,20),4,R);type(kicker,x+43,y-7,15,col,384,'left','light')
 }
 function brackets(x,y,ww,hh,s=18,col=W){
  for(const dx of [-1,1])for(const dy of [-1,1]){
    const i=x+dx*ww/2,j=y+dy*hh/2;line(i,j,i-dx*s,j,col,2);line(i,j,i,j-dy*s,col,2)
  }
 }
 function ledger(x,y,b,l,angle,s,img,ox=.5){
  move(x,y,angle,s,()=>{
    shadow(32,14,()=>box(-b/2-4,-l/2-4,b+8,l+8,'#efede6'));
    photo(img,-b/2,-l/2,b,l,1,ox,.5)
  })
 }
 function base(){
  box(0,0,540,960,grad(22,12,470,948,'#030304','#16181c','#08090b'));
  glow(340+45*Math.sin(1.2*t),399,489,'#48505555')
 }
 function pedestal(x,y,ww,hh){
   const L=x-ww/2;
   box(L,y,ww,hh,grad(L,0,L+ww,0,'#0c0e12','#616165','#313237','#161719','#090a0e','#55565a','#0a0a0c'));
   c.fillStyle=grad(L,y-35,x,y+20,'#777b82','#eeeae8','#656974');c.beginPath();c.ellipse(x,y,ww/2,ww*.09,0,0,Math.PI*2);c.fill();
   c.beginPath();c.ellipse(x,y+5,ww/2,ww*.09,0,0,pi);c.lineWidth=2;c.strokeStyle='#fff8';c.stroke();
 }
 function receipt(x,y,theta,si,hit){
   const {lift,impulse,ink,opacity}=pressAt(f-hit,p.pressure??68);
   move(x,y+5*impulse,theta+.012*impulse,si,()=>{
    c.scale(1+.01*impulse,1-.023*impulse);
    shadow(30-10*impulse,14-6*impulse,()=>box(-75,-142,150,285,'#e7e3d9',2));
    for(let i=0;i<15;i++)poly([[-75+i*10,140],[-70+i*10,148],[-65+i*10,140]],'#e7e3d9');
    type('ORDER',0,-106,26,K,126,'center','mono');
    for(let i=0;i<13;i++)box(-62+i*10,-81,6,1,K);
    for(let j=0;j<4;j++){
      box(-60,-63+j*21,35+(j*13)%33,4,'#73716b');
      box(34,-63+j*21,25,4,K)
    }
    for(let i=0;i<34;i++)box(-60+i*3.45,65,1+i%3,42,K);
    box(-63,32,126,1,K);
    if(ink)move(0,7,-.18,1,()=>{c.strokeStyle='#bf111c';c.lineWidth=3;c.strokeRect(-54,-22,108,44);type('已下单',0,1,26,'#bf111c',94)});
    at(opacity,()=>move(9*lift,7-47*lift,-.18+.09*lift,1+.38*lift,()=>{
      shadow(4+27*lift,2+19*lift,()=>box(-60,-28,120,56,'#360b0b',6));
      box(-59,-32,118,55,grad(0,-32,0,23,'#ff6754','#a01714','#690804'),6);
      ellipse(0,-6,30,18,'#630605');ellipse(0,-10,29,17,grad(0,-28,0,7,'#ff8a66','#be1a17','#6a0805'))
    }))
   })
 }
 function title(key,x,y,size,col=W,b=465,delay=0,align='left',family='display'){
    const a=go(delay,27);at(delay===0?.16+.84*a:a,()=>shadow(14,4,()=>type(p[key],x,y+17*(1-a),size,col,b,align,family,key)))
 }
 const ring=circle,corners=brackets,eyebrow=edge,shade=wash,drum=pedestal,print=(img,x,y,b,l,angle,s=1,ox=.5)=>ledger(x,y,b,l,angle,s,img,ox);
 const ellipse=(x,y,b,d,col,th=0)=>{c.beginPath();c.ellipse(x,y,b,d,0,0,2*pi);if(th){c.lineWidth=th;c.strokeStyle=col;c.stroke()}else{c.fillStyle=col;c.fill()}};
 function cropLayer(img,cell,x,y,r,s){
   move(x,y,r,s,()=>{
     c.translate(-cell.pivot[0],-cell.pivot[1]);
     const m=new Path2D(cell.path);c.clip(m);c.drawImage(img,...cfg.registration)
   })
 }
 function reel(img,x,y,b,d,scale,r){
  move(x,y,r,scale,()=>{
    shadow(28,15,()=>box(-b/2-3,-d/2-16,b+6,d+32,'#101014',3));
    for(let j=0;j<Math.floor(b/17);j++)for(let k of [-1,1])box(-b/2+5+17*j,k*(d/2+8)-2,9,5,'#dad2c5',1);
    photo(img,-b/2,-d/2,b,d,kind==='memory'?1.31:1.04)
  })
 }
 function shutter(enter){
   move(curtainX(f,D,enter),0,.105,1,()=>{box(-15,-100,850,1220,R);box(20,-100,763,1220,K)})
 }
 base();glow(290+135*Math.cos(.8*t),394,453,'#94383278');
 const ink=grad(0,200,0,370,'#ff8475',R,'#b40719');
 if(kind==='order'){
   const a=go(0,Math.min(29,beat)),stamp=go(beat-5,15);
   const onStage=cfg.cells||cfg.regions;
   if(!onStage)setting(im);
   else plane(2.8,523,()=>{
     glow(160,525,345,'#e1352b64');
     for(let j=0;j<6;j++)ellipse(270,640,196+j*44,39+j*13,'#e7937236',.75)
   });
   if(onStage)plane(1.6,523,()=>receipt(451+23*sw(beat+10,34),419+87*(1-a),.27+.035*u,.92,Infinity));
   shadow(14,4,()=>type(p.a,270,113+6*(1-a),54,W,395,'center','song','a'));
   for(let i=11;i>=1;i--)type(p.b,266+i,253+i,178,'#790913',457,'center');
   type(p.b,266,253,178,ink,457,'center','display','b');
   if(onStage)plane(1,523,()=>{
   drum(270,654,429,149);ellipse(270,657,213,40,R,2);
   if(cfg.cells){
     const [caseItem,l,r]=cfg.cells;
     cropLayer(im,caseItem,270,455+116*(1-a)+5*Math.cos(3*t),-.06+.06*u,2.58+.17*u);
     cropLayer(im,l,158-24*u,568+88*(1-go(7)),-.26+.20*u,3.4);
     cropLayer(im,r,370+25*u,568+108*(1-go(11)),.28-.17*u,3.39)
   }else if(im){
     const width=Math.min(361,275*im.naturalWidth/im.naturalHeight),height=width*im.naturalHeight/im.naturalWidth;
     const lift=49*(1-a);
     at(.8*a,()=>ellipse(270,651,width*.47,12+lift*.19,'#070407cc'));
     shadow(16+lift*.55,6+lift*.4,()=>photo(im,270-width/2,650-height-lift,width,height))
   }
   });
   plane(.78,523,()=>receipt(109-20*sw(beat+14,29),(onStage?475:629)+95*(1-a),-.24+.06*a,.9,beat));
   if(p.c)at(stamp,()=>move(270,704,-.084,1.61-.61*stamp,()=>{
     shadow(28,9,()=>box(-139,-43,278,86,R,2));type(p.c,0,0,58,W,252,'center')
   }))
 }else if(kind==='host'){
   const n=cfg.variant||0,z=(p.zoom??8)/100;
   const zoom=z===0?1:1.015+z*(n===3||n===6?1-sw(0,D):sw(0,D));
   photo(im,0,0,540,960,zoom,(p.cx??50)/100,(p.cy??19)/100);shade(420);
   if(cfg.chapter){
     const index=cfg.chapter,alpha=go(0,26)*(1-sw(D-18,18));
     at(alpha,()=>{
       box(0,0,540,226,grad(0,0,0,213,'#07060a9e','#07060a00'));
       type('0'+index,33,82,34,W,66,'left','song');line(85,65,85,97,'#fff7',1);
       type(p.k,99,82,20,W,274,'left','light');
       for(let j=0;j<3;j++){box(35+55*j,113,48,3,'#fffb');if(j<index)box(35+55*j,113,48*(j===index-1?go(7,49):1),3,R)}
     })
   }
   if(n===4){
     const fall=sw(beat-20,23);
     at(1-fall,()=>{for(let i=0;i<2;i++){
       const q=go(i*48,22);
       at(q,()=>move(151+238*i,630+(1-q)*81+fall*100,(i?.042:-.042)+fall*.34,.95+.05*q,()=>{
         shadow(17,5,()=>box(-111,-49,222,98,'#fff8ee',3));box(-111,-49,222,5,i?B:R);
         for(let j=0;j<17;j++)box(-97+j*5,26,2+j%2,8,K);
         type(i?p.b:p.a,-98,-9,36,K,195,'left');type('0'+(i+1),93,29,14,K,26,'right','mono')
       }))
     }});
     at(go(beat-12,21),()=>move(270,668,-.052,1,()=>{box(-163,-53,326,106,R);type(p.c,0,0,79,W,292,'center')}))
   }else if(n===1||n===6){
     const q=go(beat-20,26);at(q,()=>move(414,666,-.074,1,()=>shadow(29,9,()=>box(-101,-55,202,108,R,1))));
     title('a',37,666,76,W,169,3);at(q,()=>{line(223,668,223+80*q,668,R,4);line(223+80*q,668,223+64*q,653,R,4);line(223+80*q,668,223+64*q,683,R,4)});
     title('b',496,665,81,W,180,beat-6,'right')
   }else if(p.b||p.c){
     title('a',38,604,43,W,454,0,'left','song');
     title(p.b?'b':'c',34,686,77,W,469,beat-7);box(38,747,318*go(beat,45),6,R)
   }else{const len=Math.min(466,p.a.length*58+36);at(go(0,26),()=>{move(32,665,-.035,1,()=>{box(0,-46,len,87,W,1);box(0,-46,7,87,R)})});title('a',52,658,56,K,len-28,4)}
 }else if(kind==='focus'){
   const r=cfg.phase===1?.36*go(8,48):cfg.phase===2?.36+.64*sw(0,37):sw(beat-22,44);
   photo(im,0,0,540,960,1.03+.095*u,.43,.5);
   if(im2){
     const xx=657-770*r;
     c.save();c.beginPath();c.moveTo(xx,0);c.lineTo(800,0);c.lineTo(800,960);c.lineTo(xx-100,960);c.closePath();c.clip();
     photo(im2,0,0,540,960,1.09-.04*u,.38+.07*u,.5);c.restore();
     line(xx,0,xx-100,960,'#fff0db',3)
   }
   shade(247);eyebrow(p.k,36,530);title('c',34,577,41,W,462,3,'left','song');
   const select=cfg.phase===1?0:cfg.phase===2?sw(0,32):r;
   corners(145+250*select,690,207,112,18,R);
   type(p.a,145,690,70,select<.5?W:'#a8a4a2',185,'center','display','a');
   type(p.b,395,690,70,select>.5?W:'#a8a4a2',185,'center','display','b');
 }else if(kind==='memory'){
   const a=sw(33,77),d=sw(163,46);
   photo(im,0,0,540,960,1.21,.5,.51);box(0,0,540,960,'#0a070dcf');
   glow(155,263,331,'#eb503541');
   const v=46*(1-a);
   for(let j=-1;j<=1;j++){
      const center=270+j*(401+36*d);
      reel(im,center-v,377+Math.abs(j)*27+v,378+36*d,338+19*d,.95+.05*a,-.11+.16*a-.046*d)
   }
   title('a',34,631,38,W,448,27,'left','song');title('b',30,704,77,W,467,151);
   box(36,757,311*go(166),6,R)

 }else if(['case','detail','privacy','case2','clock','camera','proof'].includes(kind)){
   const camera=kind==='camera',detail=kind==='detail',clock=kind==='clock',privacy=kind==='privacy';
   const framed=detail||kind==='proof';
   if(im){
    if(!framed)photo(im,0,0,540,960,camera?1.12:1+.09*u,.5,.4);
    else if(Math.abs(im.naturalWidth/im.naturalHeight-9/16)<.006){
      // Complete the push at full size. No extra zoom into an already tight portrait.
      const inset=.038*(p.travel??0)/100*(1-sw(0,Math.max(1,D-1)));
      if(inset>0||im.naturalWidth*16!==im.naturalHeight*9){
        photo(im,0,0,540,960,1.08);box(0,0,540,960,'#08090b92')
      }
      photo(im,0,0,540,960,1-inset,.5,.5,true)
    }
    else{
      plane(3,352,()=>photo(im,-30,-40,600,1040,1.22,.5,.4));
      box(0,0,540,960,'#100c10de');
      const width=Math.min(492,525*im.naturalWidth/im.naturalHeight),height=width*im.naturalHeight/im.naturalWidth;
      plane(1,352,()=>shadow(28,12,()=>photo(im,270-width/2,352-height/2,width,height,detail?1.06:1)))
    }
   }
   shade(framed?524:365);
   if(clock){
    const x=270,y=322,D=174,q=t*1.95;
    ring(x,y,D,'#0b0b0c39');ring(x,y,D+4,'#ffffff8a',1);
    ring(x,y,D-3,'#0f1013a8',1);
    for(let j=0;j<60;j++){
     const r=j%5?160:146,h=pi*j/30;
     line(x+r*Math.sin(h),y-r*Math.cos(h),x+166*Math.sin(h),y-166*Math.cos(h),j%5?'#fff9':'#fff',j%5?1:3)
    }
    for(let j=1;j<=4;j++){
     const h=j*pi*.5;type(''+j*3,x+124*Math.sin(h),y-124*Math.cos(h),j===4?22:18,W,58,'center','mono')
    }
    ring(x,y,174,R,6,sw(0,124)*.954);
    line(x,y,x-67,y-43,W,6);line(x,y,x+123*Math.sin(q),y-123*Math.cos(q),R,4);ring(x,y,10,'#fff9eb');ring(x,y,4,R)
   }
   if(camera||privacy){
     corners(270,camera?345:338,camera?455:393+43*(1-u),camera?466:398,24,W);
     ring(84,162,6,R);type('REC',99,163,15,W,90,'left','mono')
   }
   if(camera)at(f>=beat?1-sw(beat,10):0,()=>box(0,0,540,960,W));
   eyebrow(p.k,36,608);title('a',34,671,60,W,473,1, 'left',kind==='case'?'song':'bold');
   title('b',39,734,26,'#eee6dc',460,17,'left','fine')
 }else if(kind==='product'){
   const share=sw(Math.max(0,beat-50),Math.max(1,Math.min(beat,50)))*(p.spread??66)/100;
   const isolated=cfg.cells||cfg.regions;
   if(!isolated&&media.length===1)setting(im);
   else if(!isolated){
     // Separate photos form an editorial diptych/contact sheet, not imaginary mechanical parts.
     const grid=productGrid(media,6+10*share);
     plane(1.5,523,()=>grid.forEach(({x,y,b,l},j)=>
       shadow(14,6,()=>photo(media[j],x,y,b,l,1,.5,.5,true))))
   }else plane(2.8,523,()=>{
   glow(290,483,358,'#84433185');
   for(let j=0;j<24;j++){
     line(31+j*21,345,31+j*21,742,'#f8ddcb0e');
     if(j<20)line(31,345+j*21,513,345+j*21,'#f8ddcb10')
   }
   });
   eyebrow(p.k);title('a',34,154,52,W,453,1,'left','song');title('b',30,248,98,ink,478,12);
   const mid=524;
   if(isolated)plane(1.65,523,()=>{
     ellipse(269,690,241,48,'#ffede628',1);
     ellipse(269,690,214,39,'#ffede625',1)
   });
   if(cfg.cells){
    move(262,mid+22*(1-go(0,46)),.068-.129*u,.94+.105*u,()=>{
      c.translate(-220,-275);
      for(const [j,cell] of cfg.cells.entries()){
        const a=go(3*j,42),[x,y]=cell.shift;
        at(.16+.84*a,()=>{c.translate(x*share*1.42+(j%2?32:-41)*(1-a),y*share*1.42+63*(1-a));
          shadow(19,15,()=>{c.fillStyle='#120b0c99';c.fill(new Path2D(cell.path))});
          cropLayer(im,cell,0,0,0,1)
        })
      }
    })
   }else if(cfg.regions){
     const rects=cfg.regions;
     const bounds=k=>[Math.min(...rects.map(r=>r[k])),Math.max(...rects.map(r=>r[k]+r[k+2]))];
     const [x0,x1]=bounds(0),[y0,y1]=bounds(1),fit=Math.min(386/(x1-x0),298/(y1-y0));
     const open=1+.16*share;
     rects.forEach(([x,y,b,l],j)=>{
       const X=(x+b/2-(x0+x1)/2)*fit*open,Y=(y+l/2-(y0+y1)/2)*fit*open;
       plane(1,523,()=>shadow(13+12*share,5+7*share,()=>
         photo(media[j],270+X-b*fit/2,523+Y-l*fit/2,b*fit,l*fit,1,.5,.5,true)))
     })
   }
   if(p.c)at(go(beat-5,37),()=>{line(408,458,461,337,'#666',2);line(408,458,461,337,W);line(461,337,505,337,W);
     ring(408,458,7,W);ring(408,458,4,R);type(p.c,505,319,18,W,193,'right','bold','c')});
   if(cfg.brand)type(cfg.brand,270,750,16,G,387,'center','mono');
   if(isolated)for(let j=0;j<2;j++)at(go(54+j*30),()=>{const x=49+436*j;for(let h=0;h<17;h++)line(x,378+h*17,x+(h%4?5:11)*(j?-1:1),378+h*17,'#fff8',1)})
 }else if(kind==='community'){
   const reveal=go(beat-24,40);
   glow(315,431,410,'#a6112778');
   for(let i=0;i<4;i++)ring(270,424,180+i*50,'#ffe1c730',.8);
   for(let j=0;j<60;j++){
     const angle=pi*j/30+t*.106;
     const r=183+50*(j%3);
     ring(270+Math.sin(angle)*r,420+Math.cos(angle)*r,j%4?.9:2,j%9?'#fdd3c5a8':R)
   }
   const cells=media.length===1?[[270,198,-.05]]:media.length===2?[[138,200,-.09],[401,629,.08]]:
     media.length===3?[[129,206,-.11],[404,186,.12],[269,644,-.05]]:
     [[107,196,-.12],[390,164,.105],[43,411,-.10],[491,382,.13],[407,620,-.092],[120,644,.06]];
   media.slice(0,6).forEach((pic,i)=>{
     const [x,y,a]=cells[i],b=go(i*10,55);
     const drift=10*Math.sin(t*1.6+2*i),push=sw(178+i*13,46);
     const X=x+(x-270)*(1-b)*.72+drift,Y=y+135*(1-b)+drift*.6;
     at(b,()=>print(pic,X,Y,212,139,a+.035*Math.sin(t*.94+i),.76+.24*b+.043*push))
   });
   move(266,411,0,.83+.17*reveal+.012*Math.sin(2*t),()=>{
     shadow(64,17,()=>ring(0,0,144,grad(-130,-133,115,108,'#fff1d6','#5c3433','#fff1dc','#815751','#35252a')));
     ring(0,0,139,grad(0,-150,40,146,'#ff5b49','#cc081e','#66040f','#38030b'));ring(0,0,126,'#ffb9a357',1);
     ring(0,0,131,W,2,sw(20,160));
     type(p.k,0,-60,25,W,188,'center','song');
     at(reveal,()=>type(p.a,0,11+24*(1-reveal),78,W,211,'center'));
     at(reveal,()=>type(p.c,0,81,22,W,166,'center','fine'));
   });
   title('b',269,760,28,W,463,Math.round(D*.6),'center')
 }else if(kind==='path'){
   const flip=cfg.swap?sw(cfg.swap,36):0;
   const s=flip>.5?sw(cfg.swap+38,90):sw(10,90);
   glow(360,456,386,'#304d9288');
   eyebrow(p.k);
   const L=flip>.5?cfg.left2:p.a,T=flip>.5?p.c:p.b;
   at(1-Math.sin(flip*pi),()=>{
      type(L,34,175,56,W,473,'left','bold','source');
      type(cfg.swap&&flip>.5?'沉淀到'+T:T,31,272,84,'#ff5149',477,'left','song','result')
   });
   for(let j=0;j<16;j++)line(270+(j-8)*26,381,270+(j-8)*136,794,'#fff3ee1d');
   for(let j=0;j<9;j++)line(0,383+j*j*7,540,383+j*j*7,'#fff3ee1c');
   const lx=133,rx=393;
   drum(lx,645,211,123);drum(rx,521,215,228);
   const left=flip>.5?im2:im,right=flip>.5?im3:im2;
   if(left)print(left,lx,546,188,139,-.082,go(0,29));else ring(lx,554,37,W);
   if(right)at(s,()=>print(right,rx,439+31*(1-s),195,138,.083,s));else ring(rx,443,31*s,R);
   for(let j=0;j<=32;j++){
     const q=j/32,x=133+260*q,y=620-115*q-44*Math.sin(q*pi);
     ring(x,y,1.8,q<s?W:'#b7aeb4')
   }
   ring(133+260*s,620-115*s-44*Math.sin(s*pi),9,'#fffefa');ring(133+260*s,620-115*s-44*Math.sin(s*pi),6,R);
   box(294,550,197,61,R,1);type(T,393,580,27,W,177,'center');type(L,133,710,22,W,181,'center')
 }else if(kind==='album'){
    photo(im,0,0,540,960,1.1+.08*u,.41,.44);shade(198);
    if(media.length>2){
       const a=go(17,54);
       at(a,()=>{print(im2,163,414+(1-a)*96,270,205,-.16+.09*u,.99,.4);print(im3,395,381-(1-a)*112,217,258,.134-.071*u,.98,.46)})
    }else if(im2)reel(im2,270,391+86*(1-go()),454,257,.96+.05*u,-.093+.13*u);
    eyebrow(p.k,36,591);title('a',35,662,59,W,460,2,'left','song');title('b',37,731,27,G,451,20,'left','fine')
 }else if(kind==='sketch'){
    const z=sw(6,70);
    box(0,0,540,960,grad(0,0,501,910,'#dfd3bb','#fff9ed','#c1b297'));
    for(let i=0;i<22;i++)line(23+24*i,40,23+24*i,798,'#29201015');
    for(let j=0;j<32;j++)line(17,50+24*j,519,50+24*j,'#29201018');
    box(0,708,540,252,grad(0,708,0,874,'#0c090600','#090a0c'));
    box(37,81,25,4,R);type(p.k,72,84,17,K,411,"left");
    type(p.a,30,179,70,K,469,'left','bold','a');
    line(38,240,38+460*go(0,48),240,K,1.5);
    print(im,270,428+95*(1-go()),446,282,-.12+.15*u,.97+.07*u);
    corners(271,428,482,313,20,K);
    if(im2&&cfg.cells){
      for(let i=1;i<3;i++)at(z,()=>cropLayer(im2,cfg.cells[i],i===1?195:333,657+75*(1-z),i===1?-.17:.22,2.56));
    }else if(im2)photo(im2,141,596,258,142,1,.5,.5,true);
    else{line(35,670,505,670,K,1);for(let j=0;j<55;j++){const x=38+j*8.5;line(x,670,x,670-(j%5?8:22),K)}ring(39+455*z,670,7,R)}
    if(p.b){box(147,733,246,52,K,2);type(p.b,270,759,24,W,230,'center')}
 }
 if(p.scrim)at(p.scrim/100,()=>box(0,741,540,219,grad(0,741,0,814,'#090a0c00','#090a0c')));
 if((cfg.wipe==='out'||cfg.exit)&&f>=D-14)shutter(false);
 if((cfg.wipe==='in'||cfg.enter)&&f<14)shutter(true)
}
