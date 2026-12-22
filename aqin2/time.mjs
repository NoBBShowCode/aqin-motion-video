// Output is global, choreography is scene-local. Only holds absorb a duration change.
export function timeMap({startFrame, endFrame, protectedMotionWindows = [], elasticHoldWindows = [], cuePins = []}) {
  const duration = endFrame - startFrame;
  const spans = [...protectedMotionWindows.map(w => ({...w, hold: false})),
                 ...elasticHoldWindows.map(w => ({...w, hold: true}))].sort((a,b) => a.startFrame-b.startFrame);
  if (!spans.length) return [{outputFrame:startFrame, sourceFrame:0}, {outputFrame:endFrame, sourceFrame:duration}];
  let cursor = 0, fixed = 0;
  for (const w of spans) {
    if (w.startFrame !== cursor || !Number.isInteger(w.endFrame) || w.endFrame <= cursor)
      throw Error('invalid-window-partition');
    if (!w.hold) fixed += w.endFrame-cursor;
    cursor = w.endFrame;
  }
  if(cuePins.length){
    // Pinned targets are scene-local. Partition at the pins and allocate only
    // unprotected time between adjacent anchors, preserving a 1:1 action clock.
    const all=[{source:0,target:0},...cuePins,{source:cursor,target:duration}];
    const mapped=[{sourceFrame:0,outputFrame:startFrame}];
    for(let i=1;i<all.length;i++){
      const a=all[i-1],b=all[i];
      if(!Number.isInteger(b.source)||!Number.isInteger(b.target)||b.source<a.source||
         b.target<a.target||b.source>cursor||b.target>duration)throw Error('invalid-cue-order');
      const parts=spans.map(s=>({...s,startFrame:Math.max(s.startFrame,a.source),
        endFrame:Math.min(s.endFrame,b.source)})).filter(s=>s.startFrame<s.endFrame);
      const locked=parts.reduce((n,w)=>n+(w.hold?0:w.endFrame-w.startFrame),0);
      const free=b.source-a.source-locked, room=b.target-a.target-locked;
      if(room<0||(!free&&room))throw Error('cue-would-distort-motion');
      let used=0;
      for(const w of parts){
        if(w.hold)used+=w.endFrame-w.startFrame;
        mapped.push({sourceFrame:w.endFrame,outputFrame:startFrame+a.target+w.endFrame-a.source-used+
          Math.round(used*room/(free||1))});
      }
    }
    return mapped;
  }
  const elastic = cursor-fixed;
  if (duration < fixed) throw Error('insufficient-action-duration');
  if (!elastic && duration !== fixed) throw Error('no-elastic-hold');
  const knots = [{outputFrame:startFrame, sourceFrame:0}];
  let held = 0;
  for (const w of spans) {
    if (w.hold) held += w.endFrame-w.startFrame;
    const outputFrame = startFrame+w.endFrame-held+Math.round(held*(duration-fixed)/(elastic || 1));
    knots.push({sourceFrame:w.endFrame, outputFrame});
  }
  return knots;
}

function interpolate(knots, value, from, to) {
  // At a collapsed hold, the entering action owns the seam.
  const i = knots.findIndex(k => k[from]>value);
  if (i < 0) return knots.at(-1)[to];
  if (!i) return knots[0][to];
  const a = knots[i-1], b = knots[i];
  return a[to]+(b[to]-a[to])*(value-a[from])/(b[from]-a[from]);
}
export const sourceAt = (knots, frame) => interpolate(knots, frame, 'outputFrame', 'sourceFrame');
export const outputAt = (knots, frame) => Math.round(interpolate(knots, frame, 'sourceFrame', 'outputFrame'));

export function startOffset(scene, node, knots) {
  if(!node.startCueId) return 0;
  const anchor=scene.anchors?.find(a=>(a.cueId??a.id)===node.startCueId);
  if(!anchor || anchor.clock!=='edited-narration') throw Error('missing-node-cue');
  return ['presenter-window','subtitle-layer','media-frame'].includes(node.type)
    ?anchor.frame-scene.startFrame:sourceAt(knots,anchor.frame);
}

export function eventsAt(project) {
  const result=[];
  for(const e of project.soundEvents??[]) {
    if(!e.boundTrackAnchor){result.push(e);continue}
    const s=project.scenes.find(x=>x.sceneId===e.boundSceneId);
    if(!s)throw Error('unknown sound scene');
    const knots=timeMap(s);
    if(e.boundTrackAnchor==='motion.frame'){
      const frame=e.motionFrame;
      if(!Number.isInteger(frame)||frame<0||frame>=knots.at(-1).sourceFrame)throw Error('invalid-motion-frame');
      const outputFrame=outputAt(knots,frame);
      if(outputFrame>=s.endFrame)throw Error('invalid-sound-anchor');
      result.push({...e,outputFrame});
      continue;
    }
    const cue=s.anchors?.find(a=>(a.cueId??a.id)===e.boundTrackAnchor);
    let outputFrame=cue?.frame;
    if(outputFrame==null){
      const [id,edge]=e.boundTrackAnchor.split('.');
      const flatten=nodes=>nodes.flatMap(n=>[n,...flatten(n.children??[])]);
      const node=flatten(s.nodes).find(n=>n.nodeId===id);
      if(!node||!['start','landed'].includes(edge))throw Error('missing-track-anchor');
      const frames=Object.entries(node.tracks??{}).filter(([key])=>key!=='opacity')
        .flatMap(([,track])=>track.map(k=>k.frame));
      if(frames.some(f=>!Number.isInteger(f)||f<0||f>=s.endFrame-s.startFrame))throw Error('invalid-keyframe');
      const end=Math.max(0,...frames);
      const local=startOffset(s,node,knots)+(edge==='start'?node.inFrame??0:end);
      outputFrame=['presenter-window','subtitle-layer','media-frame'].includes(node.type)
        ?s.startFrame+local:outputAt(knots,local);
    }
    if(!Number.isInteger(outputFrame)||outputFrame<s.startFrame||outputFrame>=s.endFrame)throw Error('invalid-sound-anchor');
    result.push({...e,outputFrame});
  }
  return result;
}

export function seededRandom(seed, tag) {
  let h = 2166136261;
  for (const c of seed+'|'+tag) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  h ^= h<<13; h ^= h>>>17; h ^= h<<5;
  return (h>>>0)/4294967296;
}
