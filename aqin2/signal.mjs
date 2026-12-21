// Layer B. The canvas occupies the stage, but just the moving markers are foreground.
export const meta = {componentId:'lane-signal',version:'1.0.0',editablePropsSchema:{
  accent:{type:'color'},count:{type:'integer',min:2,max:4},offset:{type:'integer',min:-640,max:640}
}};
let ctx, phase;
export function mount(container, assets, env) {
  const canvas=document.createElement('canvas');
  canvas.width=360; canvas.height=640;
  container.append(canvas);
  ctx=canvas.getContext('2d');
  phase=env.seededRandom('dispatch');
}
export function getSemanticBounds(frame,{count,offset}) {
  const t=Math.min(1,frame/42);
  return Array.from({length:count},(_,i)=>({
    id:'signal-'+i,semanticRole:'foreground-card',
    box:{left:20+Math.sin(t*Math.PI)*phase*8, top:offset+128+80*(1-t)+t*224*i/count+112/count-12,
         width:14,height:14}
  }));
}
export function renderAt(frame,props) {
  ctx.clearRect(0,0,360,640);
  ctx.fillStyle=props.accent;
  for(const {box:b} of getSemanticBounds(frame,props)){
    ctx.beginPath();ctx.arc(b.left+7,b.top+7,7,0,Math.PI*2);ctx.fill();
  }
}
