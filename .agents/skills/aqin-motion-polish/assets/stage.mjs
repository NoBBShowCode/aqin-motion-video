// Import through stage.py. Every property in cfg and meta belongs to the pinned scene.
let bank,ctx,regions;
const cache=new Map();
export function mount(element,assets){
  const v=document.createElement('canvas');
  v.width=1080;v.height=1920;v.style.cssText="position:absolute;inset:0;width:100%;height:100%";
  element.replaceChildren(v);ctx=v.getContext("2d",{alpha:false,willReadFrequently:true});bank=assets;
}
export function getSemanticBounds(){return regions}
async function get([id,start],f){
  const media=bank[id],url=media.src??media.frames?.[start+f];
  if(!url)throw Error('Missing frame '+id+' '+(start+f));
  if(cache.get(id)?.src===url)return cache.get(id).image;
  const image=new Image();image.src=url;await image.decode();
  cache.set(id,{src:url,image});return image;
}
export async function renderAt(local,p,{outputFrame}){
  const f=outputFrame-cfg.at,D=cfg.frames,c=ctx,mode=cfg.mode;
  const images=await Promise.all(cfg.inputs.map(item=>get(item,f)));
  const clip=x=>Math.min(1,Math.max(0,x)),u=clip(f/Math.max(1,D-1));
  const smooth=(start,length)=>.5-.5*Math.cos(Math.PI*clip((f-start)/length));
  const pop=(start,length)=>1-(1-clip((f-start)/length))**4;
  const beat=smooth((p.beat??cfg.beat)-7,15),a=pop(0,21),R=p.accent,W='#fffaf2';
  c.reset();c.setTransform(2,0,0,2,0,0);
  regions=[{id:'back',semanticRole:'background-decor',box:{left:0,top:0,width:1080,height:1920}}];
  function rect(x,y,w,h,color){c.fillStyle=color;c.fillRect(x,y,w,h)}
  function photo(im,x,y,w,h,z=1,cx=.5,cy=.5,fit=false){
    const k=(fit?Math.min:Math.max)(w/im.naturalWidth,h/im.naturalHeight)*z;
    const dw=im.naturalWidth*k,dh=im.naturalHeight*k;
    c.save();c.beginPath();c.rect(x,y,w,h);c.clip();
    c.drawImage(im,x+(w-dw)*cx,y+(h-dh)*cy,dw,dh);c.restore()
  }
  function text(id,x,y,size,color,max,center=false){
    const s=p[id];if(!s||c.globalAlpha<.015)return;
    const font=n=>'bold '+n+'px "Microsoft YaHei",Aqin,sans-serif';
    c.font=font(size);size=Math.min(size,size*max/Math.max(1,c.measureText(s).width));c.font=font(size);
    c.fillStyle=color;c.textAlign=center?'center':'left';c.textBaseline='middle';c.fillText(s,x,y,max);
    const w=Math.min(max,c.measureText(s).width);
    regions.push({id,drawnText:s,semanticRole:'foreground-text',
      box:{left:2*(center?x-w/2:x),top:2*(y-.63*size),width:2*w,height:2.52*size}});
  }
  function corners(x,y,w,h){
    const g=13;
    for(const i of [-1,1])for(const j of [-1,1]){
      const X=x+i*w/2,Y=y+j*h/2;
      rect(X,Y,-g*i,-2*j,R);rect(X,Y,-2*i,-g*j,R)
    }
  }
  rect(0,0,540,960,'#101116');
  if(mode==='host'){
    photo(images[0],0,0,540,960,1+p.push*smooth(0,D)/100,p.x/100,p.y/100)
  }else if(mode==='proof'){
    photo(images[0],0,0,540,960,1.22+.05*u);
    rect(0,0,540,960,'#07090ad9');
    photo(images[0],25,105+32*(1-a),490,475,.94+.06*a,.5,.5,true)
  }else if(mode==='focus'){
    photo(images[0],0,0,540,960,1+.05*u,p.x/100,p.y/100);
    c.save();c.globalAlpha=beat;photo(images[1],0,0,540,960,1.05-.05*u,p.x/100,p.y/100);c.restore()
  }else if(mode==='album'){
    const count=images.length,cols=count<=2?count:2,rows=Math.ceil(count/cols),height=482/rows;
    for(let i=0;i<count;i++){
      const s=pop(i*Math.min(8,D/22),Math.min(28,D*.39));
      c.save();c.globalAlpha=.22+.78*s;
      const last=cols===2&&i===count-1&&count%2;
      c.translate(last?270:148+244*(i%cols),92+height*(.5+Math.floor(i/cols))+48*(1-s));
      c.rotate((i%2?1:-1)*(.074+.025*Math.sin(4*u+i)));c.scale(.85+.15*s,.85+.15*s);
      c.shadowColor='#000d';c.shadowBlur=22;c.shadowOffsetY=10;
      rect(-117,-height*.434-5,234,height*.868+10,W);c.shadowColor='transparent';
      photo(images[i],-112,-height*.434,224,height*.868,1+.025*u);
      c.restore()
    }
  }
  const g=c.createLinearGradient(0,mode==='host'?405:505,0,915);
  g.addColorStop(0,'#07080a00');g.addColorStop(.55,'#07080ac4');g.addColorStop(1,'#07080a');
  rect(0,390,540,570,g);
  if(mode==='focus'){
    text('title',38,595,34,W,463);
    corners(144+252*beat,690,208,108);
    text('first',144,690,52,beat<.5?W:'#a6a6a8',180,true);
    text('second',396,690,52,beat>=.5?W:'#a6a6a8',180,true)
  }else{
    rect(37,604,8,67*a,R);
    text('title',59,636+18*(1-a),51,W,448);
    c.save();c.globalAlpha=beat;text('second',40,713+15*(1-beat),50,R,466);c.restore()
  }
}
