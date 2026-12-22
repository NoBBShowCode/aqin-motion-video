// Embedded into an explicitly upgraded module. Coordinates entering layer()
// belong to its current drawing space, overrides always belong to output pixels.
let hits;
export function getInteractiveBounds(){return hits}
function layerTools(c,regions,media,clock){
  hits=[];
  const slots=clock.motionBindings;
  const slot=im=>slots[media.indexOf(im)]??{};
  const definitions=new Map(meta.subObjects.map(o=>[o.id,o]));
  let active;
  function layer(id,x,y,w,h,draw,text){
    const def=definitions.get(id);
    if(!def||active)return draw();
    const o=clock.overrides[id]??{};
    if(o.hidden||o.opacity===0||!c.globalAlpha)return;
    const base=c.getTransform(),center=base.transformPoint({x:x+w/2,y:y+h/2});
    const pivot=o.transformOverride?.anchor??def.pivot??{x:center.x,y:center.y};
    const matrix=clock.overrideMatrix(o.transformOverride,pivot).multiply(base);
    const obb=[[x,y],[x+w,y],[x+w,y+h],[x,y+h]].map(([x,y])=>{
      const pt=matrix.transformPoint({x,y});return {x:pt.x,y:pt.y};
    });
    const X=obb.map(p=>p.x),Y=obb.map(p=>p.y);
    const box={left:Math.min(...X),top:Math.min(...Y),width:Math.max(...X)-Math.min(...X),height:Math.max(...Y)-Math.min(...Y)};
    c.save();c.setTransform(matrix);c.globalAlpha*=o.opacity??1;
    active=id;
    try{
      draw();
      if(box.width>.01&&box.height>.01&&c.globalAlpha>.02){
        hits.push({id,pivot,obb,visible:true,zIndex:hits.length});
        regions.push({id,box,obb,semanticRole:text?'foreground-text':'background-decor',drawnText:text});
      }
    }finally{active=null;c.restore()}
  }
  function photoLayer(im,x,y,w,h,draw){
    layer('slot-'+media.indexOf(im),x,y,w,h,draw);
  }
  function gradient({angle,stops}){
    const a=angle*Math.PI/180,x=Math.cos(a)*87.5,y=Math.sin(a)*87.5;
    const g=c.createLinearGradient(273-x,272.5-y,273+x,272.5+y);
    for(const s of stops)g.addColorStop(s.offset,s.color);
    return g;
  }
  return {layer,slot,photoLayer,gradient};
}
