// Opt-in catalog editor. Reset only our changes before sampling the authored clock.
let hits=[], undo=[], manual=[], previous;
export async function renderAt(frame,props,clock){
  for(const reset of undo)reset();
  undo=[];hits=[];manual=[];
  const stamp=JSON.stringify(props);
  if(stamp!==previous)activeUnit=undefined;
  previous=stamp;
  await originalDraw(frame,props,clock);
  const root=instance.stage, hostBox=host.getBoundingClientRect();
  const allowed=new Set(meta.subObjects.filter(o=>o.kind==='text').map(o=>o.id));
  const candidates=new Map(), values=new Map();
  for(const p of activeUnit.params){
    if(allowed.has(p.key)){
      const value=props[p.key];
      values.set(value,values.has(value)?null:p.key);
    }
  }
  const walk=root.ownerDocument.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  for(let n=walk.nextNode();n;n=walk.nextNode()){
    const el=n.parentElement;
    if(!el||el.childNodes.length!==1||!n.data.trim())continue;
    const id=el.dataset.aqinField||values.get(n.data.trim());
    if(!allowed.has(id)||!el.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))continue;
    const r=el.getBoundingClientRect();
    if(r.width<1||r.height<1||r.width*r.height>hostBox.width*hostBox.height*.8)continue;
    // Stroke and fill in a three-layer echo form one editable object.
    const group=el.parentElement;
    const target=group.querySelector(':scope > .o1')&&group.querySelector(':scope > .o2')&&
      [...group.children].every(n=>n.textContent.trim()===el.textContent.trim())?group:el;
    if(!candidates.has(id))candidates.set(id,target);
    else if(candidates.get(id)!==target)candidates.set(id,null);
  }
  for(const [id,el] of candidates){
    if(!el)continue;
    const b=el.getBoundingClientRect(), pivot={x:b.left-hostBox.left+b.width/2,y:b.top-hostBox.top+b.height/2};
    const change=clock.overrides[id];
    if(change){
      const before=el.getAttribute('style');
      undo.push(()=>before===null?el.removeAttribute('style'):el.setAttribute('style',before));
      if(change.hidden)el.style.visibility='hidden';
      if(change.opacity!=null)el.style.opacity=String(+getComputedStyle(el).opacity*change.opacity);
      if(change.transformOverride){
        const t=change.transformOverride, m=clock.overrideMatrix(t,pivot);
        const pt=m.transformPoint(pivot);
        const style=getComputedStyle(el);
        if(style.display==='inline')el.style.display='inline-block';
        const dx=(pt.x-pivot.x)*(el.offsetWidth||b.width)/b.width;
        const dy=(pt.y-pivot.y)*(el.offsetHeight||b.height)/b.height;
        el.style.translate=dx+'px '+dy+'px';
        el.style.rotate=(t.rotationDeg??0)+'deg';
        el.style.scale=(t.scaleX??1)+' '+(t.scaleY??1);
      }
    }
    const r=el.getBoundingClientRect(), left=r.left-hostBox.left, top=r.top-hostBox.top;
    const box={left,top,width:r.width,height:r.height};
    const obb=[[0,0],[1,0],[1,1],[0,1]].map(([x,y])=>({x:left+x*r.width,y:top+y*r.height}));
    hits.push({id,obb,pivot,zIndex:hits.length,visible:r.width>0&&r.height>0});
    if(change?.transformOverride&&r.width>0&&r.height>0)
      manual.push({id,obb,box,semanticRole:'foreground-card',drawnText:props[id]});
  }
}
export function getInteractiveBounds(){return hits}
export function getSemanticBounds(){return [...originalBounds(),...manual]}
