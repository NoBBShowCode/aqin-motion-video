// A vertically stacked adaptation of the quick-start point/compare/steps layouts.
export function dispatch({labels = ['客服','库存'], title='任务分流', subtitle='分给两个团队',
                          startFrame=0, duration=120, presenter, evidence, accent='#1D4ED8'}={}) {
  const count = labels.length;
  if (count < 2 || count > 4) throw Error('dispatch requires 2–4 lanes');
  const node = (id, type, semanticRole, x,y,width,height, props={}) =>
    ({nodeId:id, type, semanticRole, x,y,width,height, ...props});
  const step = 224/count;
  const nodes = [
    node('heading','text','foreground-text',24,28,214,64,{text:title,fontSize:28}),
    node('presenter','presenter-window','presenter-face',254,20,86,86,{assetId:presenter}),
    node('spine','connector','background-decor',26,148,3,184,{fill:accent}),
    node('lanes','group','background-decor',38,128,302,224,{
      children:labels.map((text,i) => node('lane-'+i,'card','foreground-card',0,step*i,296,step-10,{
        text, fill:'#FFFFFF', color:accent, fontSize:20,
        tracks:{y:[{frame:0,value:80},{frame:42,value:step*i}], x:[{frame:0,value:-10},{frame:42,value:0}]}
      }))
    }),
    node('signal','component','foreground-card',0,0,360,640,{
      component:'signal.mjs', props:{accent, count, offset:0}
    }),
    node('record','media-frame','evidence-media',24,376,312,128,
         {assetId:evidence,isSchematic:!evidence,trimStartFrame:0,clock:'asset-source'}),
    node('subtitle','subtitle-layer','subtitle-safe-zone',18,532,324,60,{text:subtitle,fontSize:20})
  ];
  return {sceneId:'dispatch',startFrame,endFrame:startFrame+duration,nodes,
          protectedMotionWindows:[{startFrame:0,endFrame:42}],
          elasticHoldWindows:[{startFrame:42,endFrame:120}]};
}
