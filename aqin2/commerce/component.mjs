// Source-frame motion and output-frame recordings have independent clocks.
let show,assets;
const textures=new Map();
export function mount(container,bank){
  assets=bank;
  show=createPerformance(container,units[0],{},true);
}
async function load(key,f){
  const a=assets[key],url=a?.frames?.[f]??a?.src;
  if(!url)return null;
  let im=textures.get(key);
  if(!im||im.getAttribute('src')!==url){
    im=new Image();
    im.src=url;
    await im.decode();
    textures.set(key,im);
  }
  return im;
}
export async function renderAt(frame,props,{outputFrame}){
  const u=units[0];
  const media=await Promise.all(Array.from({length:u.multiple?u.maxItems:1},(_,i)=>load('tile'+(1+i),outputFrame)));
  media[0]??=await load('screen',outputFrame);
  if(u.id==='quote')media[0]??=await load('voice',outputFrame);
  show.render(Math.floor(frame+1e-6),props,media);
}
export function getSemanticBounds(){return show.bounds()}
