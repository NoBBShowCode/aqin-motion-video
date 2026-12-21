// 07-B. All artwork is original vector geometry. Only the project adapter may supply images.
function createPerformance(container,info,overrides={},strict=false){
 const canvas=document.createElement('canvas');
 canvas.width=1080;canvas.height=1920;
 canvas.style.cssText='position:absolute;inset:0;width:100%;height:100%;object-fit:contain';
 const c=canvas.getContext('2d',{alpha:false});
 container.replaceChildren(canvas);
 const base=Object.fromEntries(info.params.map(p=>[p.key,p.value]));
 const sans='"Microsoft YaHei","PingFang SC",Aqin,sans-serif',serif='Georgia,SimSun,"Noto Serif SC",serif';
 const white='#fffaf2',dim='#bbc0ca',black='#0d0f13',pi=Math.PI;
 const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-(1-clamp(x))**4;
 let f,n,rows,heading,red,blue,bounds,pics,progress;
 function gradient(x,y,X,Y,...colors){
   const g=c.createLinearGradient(x,y,X,Y);
   colors.forEach((v,i)=>g.addColorStop(i/(colors.length-1),v));return g
 }
 function glow(x,y,r,tone){
   const g=c.createRadialGradient(x,y,0,x,y,r);
   g.addColorStop(0,tone);g.addColorStop(1,'#00000000');rect(0,0,540,960,g)
 }
 function rect(x,y,w,h,color,r=0){
   c.fillStyle=color;c.beginPath();c.roundRect(x,y,w,h,r);c.fill()
 }
 function path(points,color,line=0){
   c.beginPath();points.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));
   if(line){c.strokeStyle=color;c.lineWidth=line;c.stroke()}
   else{c.closePath();c.fillStyle=color;c.fill()}
 }
 function oval(x,y,rx,ry,color){c.fillStyle=color;c.beginPath();c.ellipse(x,y,rx,ry,0,0,2*pi);c.fill()}
 function layer(op,draw){if(op<=0)return;c.save();c.globalAlpha*=clamp(op);draw();c.restore()}
 function text(id,s,x,y,size,w,color=white,align='center',font=sans,weight='bold'){
   if(!s||c.globalAlpha<.005)return;
   c.font=weight+' '+size+'px '+font;
   const natural=c.measureText(s).width;
   // Fit the size before applying any residual horizontal condensation.
   size=Math.max(Math.min(16,size),size*Math.min(1,w/Math.max(natural,1)));
   c.font=weight+' '+size+'px '+font;
   c.textBaseline='middle';c.textAlign=align;c.fillStyle=color;
   c.fillText(s,x,y,w);
   if(!id)return;
   const width=Math.min(w,c.measureText(s).width);
   const left=align==='center'?x-width/2:align==='right'?x-width:x;
   bounds.push({id,semanticRole:'foreground-text',drawnText:s,
     box:{left:left*2,top:(y-size*.62)*2,width:width*2,height:size*2.48}});
 }
 const label=(i,...a)=>text('entity-'+i,rows[i][0],...a);
 const sub=(i,...a)=>text('detail-'+i,rows[i][1],...a);
 const title=(...a)=>text('heading',heading,...a);
 const num=i=>String(i+1).padStart(2,'0');
 const phase=i=>ease((f-5-(info.protect-32)*i/Math.max(1,n-1))/23);
 function picture(im,x,y,w,h,r=0,fit=false){
   const k=(fit?Math.min:Math.max)(w/im.naturalWidth,h/im.naturalHeight);
   const dw=im.naturalWidth*k,dh=im.naturalHeight*k;
   c.save();c.beginPath();c.roundRect(x,y,w,h,r);c.clip();
   c.drawImage(im,x+(w-dw)/2,y+(h-dh)/2,dw,dh);c.restore()
 }
 function rail(){
   const a=ease(f/24);
   rect(34,94,469,1,'#85879470');rect(34,91,74*a,6,red);
   layer(.2+.8*a,()=>title(32,159+16*(1-a),49,475,white,'left'))
 }
 function product(i,x,y,size,turn=0){
   const k=i%2?blue:red;
   c.save();c.translate(x,y);c.rotate(turn);c.scale(size/200,size/200);
   oval(0,91,78,9,'#03040975');
   if(pics[i]){picture(pics[i],-99,-101,198,198,6,true);c.restore();return}
   const body=gradient(-70,0,70,0,'#686a70','#d6d5ce','#f9f7ef','#dedbd4','#888988');
   if(i%3===0){
     path([[-67,-91],[67,-91],[60,-73],[73,78],[60,91],[-68,88],[-73,72],[-61,-72]],body);
     for(let j=0;j<4;j++)rect(-67,-90+j*3,134,1,'#4b4b4855');
     path([[-67,87],[-36,68],[64,76],[60,91]],'#787771');
     path([[-64,-75],[-42,-53],[-60,67],[-73,72]],'#FFFFFF50');
     oval(2,-4,43,43,k);oval(15,-14,17,17,'#ffffffed');
     rect(-24,50,48,3,black);
   }else if(i%3===1){
     path([[-62,-60],[-43,83],[43,83],[62,-60]],body);
     oval(0,83,43,6,'#b5b2ab');oval(0,-59,68,12,'#e6e4dd');oval(0,-61,62,9,'#573622');
     path([[16,-61],[29,-110],[34,-108],[22,-60]],white);
     path([[-55,-24],[56,-24],[48,38],[-48,38]],k);
     for(let j=0;j<3;j++)path([[-30+j*21,23],[-15+j*21,-8],[-4+j*21,-8],[-20+j*21,23]],white)
   }else{
     rect(-72,-75,144,159,body,9);path([[-72,-69],[38,-73],[38,84],[-72,79]],k);
     path([[38,-73],[72,-68],[72,71],[38,84]],'#11121440');
     for(let j=0;j<3;j++)oval(-18,30-j*28,30-j*5,12,'#ffffffe8');
   }
   c.restore()
 }
 function facade(y,s,lit=true){
   c.save();c.translate(270,y);c.scale(s,s);
   const frame=gradient(0,-50,0,170,'#92949a','#383a3c','#08090c');
   path([[-259,16],[-179,-55],[175,-55],[259,16],[235,24],[-240,24]],frame);
   for(let j=-6;j<=6;j++)path([[j*27,-54],[j*40,15]],'#ffffff20',1);
   rect(-257,14,514,8,'#c3c6c9');rect(-246,22,492,161,'#111319');
   for(let i=0;i<6;i++){
      const x=-235+79*i;
      rect(x,37,68,136,gradient(0,37,0,180,lit?'#fff4d9':'#aeaeb4','#484849','#85837d'));
      for(let k=0;k<5;k++)rect(x,76+k*15,68,5,'#17171abc');
      path([[x,38],[x+61,38],[x,130]],'#ffffff40')
   }
   rect(-51,27,102,154,'#18191c');rect(-44,33,88,148,gradient(-44,0,43,0,'#24242a','#ccc9bb','#565658'));
   rect(-2,33,4,148,'#121417');rect(-256,182,512,8,'#aaa8a1');
   rect(-266,190,532,9,'#434444');c.restore()
 }
 function offer(){
   const step=557/n;
   glow(370,400,540,'#56555a99');
   rail();
   rows.forEach((_,i)=>{
     const a=phase(i),odd=i%2,cy=225+step*(i+.5),sz=Math.min(step*.96,254);
     layer(a,()=>{
       const x=odd?380:150;
       product(i,x+(odd?1:-1)*90*(1-a),cy,sz*(.88+.12*a),(.12+progress*.08)*(odd?1:-1));
       const tx=odd?145:390;
       label(i,tx,cy+37,29,205);
       sub(i,tx,cy-23,76,212,red,'center',serif);
     })
   })
 }
 function sku(){
   rail();
   const cols=n>5?2:1,h=Math.min(138,540/Math.ceil(n/cols)),w=470/cols;
   const top=235+Math.max(0,(530-h*Math.ceil(n/cols))*.25);
   rows.forEach((_,i)=>{
     const a=phase(i),x=35+i%cols*w,y=top+Math.floor(i/cols)*h+(1-a)*34;
     layer(a,()=>{
       rect(x,y,w-10,h-7,gradient(x,y,x+w,y,i%2?'#27282e':'#302426','#151619'),5);
       const size=Math.min(h-17,w*.31);
       product(i,x+size/2+6,y+(h-7)/2,size,-.11);
       label(i,x+size+17,y+h*.36,cols===1?31:21,w-size-39,white,'left');
       sub(i,x+size+17,y+h*.67,18,w-size-40,i%2?'#c8d8ff':'#ff9096','left');
     })
   })
 }
 function stepsChart(finance){
   rect(0,0,540,960,gradient(0,100,0,960,'#030404','#0d0f10','#555659'));
   rail();
   const w=500/n;
   rows.forEach((_,i)=>{
     const a=phase(i),x=20+w*(i+.5),y=473-(i-(n-1)/2)*Math.min(90,228/n),r=Math.min(w*.32,finance?48:45+i*8);
     layer(a,()=>{
       const top=633-(633-y)*a;
       path([[x,633],[x,top]],'#e4e3dc94',1);
       oval(x,633,r*a,r*a,red);
       if(finance){
         text(null,num(i),x,634,Math.min(43,w*.31),r*1.65,white,'center',serif,'italic');
         if(pics[i])picture(pics[i],x-31,top-109,62,62,31);
         sub(i,x,top-20,27,w-9);
         label(i,x,633+r+35,24,w-8,'#ff969d');
       }else{
         product(i,x,top-52,Math.min(112,w*.84),-.08);
         label(i,x,top+13,21,w-7);
         sub(i,x,633,31,r*1.8,white,'center',serif)
       }
     })
   })
 }
 function backers(){
   const intro=ease(f/24);
   glow(270,392,422,'#dadbdc88');
   layer(.25+.75*intro,()=>title(270,220+36*(1-intro),109,501,white,'center',serif));
   const w=497/n;
   rows.forEach((_,i)=>{
     const a=phase(i),x=21+w*(i+.5),y=382+Math.abs(i-(n-1)/2)*18+60*(1-a);
     layer(a,()=>{
       const b=Math.min(90,w*.45);
       if(pics[i])picture(pics[i],x-b,y-61,b*2,202,8);
       else{
         const suit=gradient(x-b,y,x+b,y,'#96979c','#28282b','#08090b','#3e4146');
         oval(x,y,b*.46,53,gradient(x-b/2,y,x+b/2,y,'#acaeb3','#27282e','#050609'));
         path([[x-b,y+175],[x-b*.92,y+78],[x-b*.32,y+42],[x+b*.33,y+42],[x+b*.97,y+82],[x+b,y+175]],suit);
         path([[x-b*.29,y+45],[x,y+119],[x+b*.29,y+45],[x,y+57]],'#e4e3dd');
         path([[x-4,y+58],[x+5,y+58],[x+8,y+110],[x,y+119],[x-8,y+110]],black)
       }
       rect(x-w*.46,532,w*.92,77,'#0c0d10',4);
       label(i,x,555,21,w-10);sub(i,x,585,16,w-12,'#ff818a')
     })
   });
   facade(655,.78,false);rect(216,609,108,49,red,6);rect(241,627,58,12,white,2)
 }
 function margin(){
   rect(0,0,540,960,gradient(0,0,540,930,red,'#360810','#07080a','#0a0b0f'));
   layer(.16,()=>text(null,'%',294,290,466,485,'#ffdfe0','center',serif));
   layer(.3+.7*ease(f/24),()=>title(38,175,51,464,white,'left'));
   const dy=Math.min(157,457/n);
   rows.forEach((_,i)=>{
     const a=phase(i),y=431+(i-(n-1)/2)*dy+45*(1-a);
     layer(a,()=>{
       label(i,43,y-38,22,457,'#f1ccd0','left');
       sub(i,39,y+20,n===1?101:76,460,white,'left',serif);
       rect(42,y+69,454*a,2,red)
     })
   });
   if(pics[0])picture(pics[0],36,682,465,124,4);
   else for(let i=0;i<15;i++){
     const h=(34+(i*33%66)+i*4)*ease((f-i*2)/22);
     rect(43+i*31,807-h,21,h,gradient(0,695,0,807,red,'#1e1117'))
   }
 }
 function stairs(){
   glow(281,427,418,red+'80');
   const angle=-.57+.18*ease(f/55)+progress*.05;
   function project(x,y,z){
     const b=x*Math.sin(angle)+y*Math.cos(angle),k=910/(940+b*.37);
     return [270+(x*Math.cos(angle)-y*Math.sin(angle))*k,454+(b*.54-z)*k]
   }
   const path3=(points,tint)=>path(points.map(p=>project(...p)),tint);
   const length=318;
   for(const j of [0,1,3,2])for(let i=0;i<10;i++){
     const v=j===2||j===3?i:9-i,z=(v-5)*5+(1-ease((f-j*6-v)/27))*50;
     const p=(along,side,height)=>{const d=along*length/10-length/2;
       return [[d,-158+side,height],[158-side,d,height],[-d,158-side,height],[-158+side,-d,height]][j]};
     const a=p(v,0,z),b=p(v+1,0,z),d=p(v,63,z),e=p(v+1,63,z);
     if(j===3||j===2)path3([a,b,p(v+1,0,-212),p(v,0,-212)],gradient(0,406,0,690,j===3?'#635d64':'#938c86','#131419'));
     else path3([d,e,p(v+1,63,-168),p(v,63,-168)],'#242227');
     path3([a,d,p(v,63,z-7),p(v,0,z-7)],'#88857e');
     path3([a,b,e,d],v+10*j===Math.floor(39*progress)?red:['#cec9c2','#eee9de','#fffaf0','#dedbd6'][j]);
     path([project(...a),project(...d)],'#211f2188',.9)
   }
   if(pics[0])picture(pics[0],195,400,150,102,5);
   layer(.25+.75*ease(f/30),()=>title(270,208-26*ease(f/24),83,473,white,'center',serif));
   const w=473/n;
   rows.forEach((_,i)=>layer(phase(i),()=>{
     const x=33+(i+.5)*w;
     text(null,num(i),x,687,25,w-8,red,'center',serif);
     label(i,x,725,24,w-10);sub(i,x,759,17,w-10,dim)
   }))
 }
 function shop(){
   const a=ease(f/38);
   rect(0,0,540,960,gradient(0,0,540,802,'#05060a','#444952','#181a20','#090b0e'));
   for(let i=0;i<26;i++)rect(16+i*21,0,2,651,'#ffffff0e');
   path([[0,822],[540,791],[540,960],[0,960]],gradient(0,780,0,960,'#545454','#09090c'));
   if(pics[0])picture(pics[0],0,471,540,344);
   else{
     glow(203,600,300,'#fff8cf6f');
     facade(573,1.04);
     for(let j=0;j<4;j++)path([[134*j,769],[190*j-51,905]],'#dddddd40',1)
   }
   const x=34+56*(1-a),y=217+21*(1-a);
   c.save();c.transform(1,-.125,0,1,x,y);
   rect(9,9,462,282,'#08090c');rect(0,0,462,282,'#202125');
   rect(0,0,461,3,'#868589');rect(19,19,423,244,'#111216');
   c.restore();
   // Labels follow the slanted fascia. Their visible bounds are measured in stage space.
   function sign(id,s,cy,size,color,op){
     layer(op,()=>{
       const cx=x+231,Y=y+cy-29;
       c.save();c.translate(cx,Y);c.transform(1,-.125,0,1,0,0);
       text(id,s,0,0,size,396,color);
       const b=bounds.at(-1).box;b.left+=cx*2;b.top+=Y*2-b.width*.0625;b.height+=b.width*.125;c.restore()
     })
   }
   sign('heading',heading,68,51,white,.3+.7*a);
   rows.forEach(([s,v],i)=>{
     const Y=104+151/n*(i+.5),fade=phase(i);
     sign('entity-'+i,s,Y-(v?12:0),v?Math.min(49,67/n):Math.min(83,117/n),i%2?white:red,fade);
     if(v)sign('detail-'+i,v,Y+Math.min(31,43/n),16,dim,fade)
   });
   rect(177,490,186,28,red,2);rect(198,498,144,3,white);
 }
 function identity(){
   glow(274,447,449,'#414a6199');
   const cols=n===1?1:2,w=466/cols,h=n<=2?252:180;
   rows.forEach((_,i)=>{
     const a=phase(i),x=n%2&&i===n-1?270:37+w*(i%cols+.5),y=316+(n>2?-68:0)+Math.floor(i/2)*h;
     const size=n===1?188:n>2?119:171;
     layer(a,()=>{
       const left=x+(i%2?1:-1)*(1-a)*43;
       for(let j=7;j>0;j--)text(null,rows[i][0],left+j,y+j,size,w-23,'#010308','center',serif);
       label(i,left,y,size,w-23,i%2?blue:red,'center',serif);
       sub(i,x,y+size*.53+21,20,w-10,white);
     })
   });
   const a=ease((f-21)/25);
   c.save();c.translate(270,648+40*(1-a));c.rotate(-.12*(1-a));
   rect(-170,-75,340,69,red,8);rect(-170,-16,340,87,blue,8);c.restore();
   if(pics[0])picture(pics[0],202,570,136,77,7,true);
   layer(.12+.88*a,()=>title(270,672+40*(1-a),45,309))
 }
 function quote(){
   const a=ease(f/27);
   rect(0,0,540,960,'#171819');
   for(let j=0;j<11;j++){
     path([[270+(j-5)*32,528],[270+(j-5)*111,970]],'#ffffff12',1);
     rect(0,541+j*j*4.3,540,1,'#ffffff0f')
   }
   layer(.25+.75*a,()=>title(57,147+19*(1-a),34,445,white,'left'));
   text(null,'“',38,153,59,55,red,'center',serif);
   rows.forEach((_,i)=>{
     const y=215+i*53,b=phase(i);
     layer(b,()=>{
       label(i,56+25*(1-b),y,31,rows[i][1]?247:439,red,'left');
       sub(i,495,y,19,181,white,'right')
     })
   });
   const y=377+47*(1-a);
   c.save();c.beginPath();c.rect(16,y,508,326);c.clip();
   if(pics[0])picture(pics[0],16,y,508,326,0,true);
   else{
     rect(16,y,508,326,gradient(30,y,30,y+326,'#9ca3ac','#d5ccbc','#5d5d60'));
     for(let i=0;i<14;i++)rect(21+i*39,y+66-(i*47)%53,28,212,'#42445177');
     facade(y+97,.92);
   }
   c.restore();rect(16,y-4,508*a,4,red);rect(234,746,72,3,white)
 }
 function follow(){
   const a=ease(f/31);
   glow(270,386,300,blue+'4a');
   const r=89*(.72+.28*a),y=373+52*(1-a);
   oval(270,y,r+5,r+5,white);
   if(pics[0])picture(pics[0],270-r,y-r,r*2,r*2,r);
   else{
     oval(270,y,r,r,gradient(198,y-62,344,y+60,blue,'#101931'));
     text(null,Array.from(heading)[0],270,y,r*1.12,r*1.4)
   }
   oval(270,y+r,23,23,red);
   const ok=ease((f-34)/19);
   c.save();c.translate(270,y+r);c.rotate((1-ok)*pi*.5);c.lineJoin='round';c.lineCap='round';
   path([[-9,0],[-2,ok*6],[10,-ok*8]],white,4);
   layer(1-ok,()=>path([[0,-9],[0,9]],white,4));c.restore();
   layer(.15+.85*a,()=>title(270,548,39,468));
   const w=Math.min(188,462/n);
   rows.forEach((_,i)=>layer(phase(i),()=>{
     const x=270+w*(i-(n-1)/2);
     rect(x-w/2+6,604,w-12,56,i===0?red:'#272c38',28);
     label(i,x,631,23,w-31);sub(i,x,694,17,w-12,dim)
   }))
 }
 const draw={offer,sku,basket:()=>stepsChart(false),rounds:()=>stepsChart(true),backers,margin,steps:stairs,
             facade:shop,identity,quote,follow};
 function render(frame,params={},media=[]){
   const p={...base,...overrides,...params};
   f=frame;progress=clamp(frame/(info.frameCount-1));heading=p.heading;red=p.accent;blue=p.blue;pics=media;
   rows=p.items.split('、').map(row=>row.split(/[|｜]/).map(v=>v.trim()));n=rows.length;
   bounds=[{id:'ground',semanticRole:'background-decor',box:{left:0,top:0,width:1080,height:1920}}];
   c.setTransform(2,0,0,2,0,0);rect(0,0,540,960,gradient(0,0,0,960,'#060709','#101114','#26272c'));
   const invalid=n<info.minItems||n>info.maxItems||rows.some(r=>r.length>2||info.paired&&r.length!==2||r.some(t=>!t||[...t].length>16));
   if(invalid||!heading.trim()){
     if(strict)throw Error('项数或字段格式不符合组件约定');
     text(null,info.minItems+'–'+info.maxItems+' 项，用顿号分隔',270,443,28,476);
     text(null,'名称 | 附注，每栏 1–16 字',270,499,22,464,dim);
     return bounds
   }
   draw[info.id]();
   return bounds
 }
 return {stage:canvas,ready:Promise.resolve(),fit(){},events:[],render,bounds:()=>bounds}
}
