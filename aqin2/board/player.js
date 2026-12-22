/* One project-local drawing. Its parent timeline supplies a local integer frame,
   the media bindings and typed editable values. No project-level playback here. */
function createPerformance(container,info,props,inputs={}) {
  const shadow=container.shadowRoot||container.attachShadow({mode:'open'});
  const {width,height,layout,pack,frameCount,source,id}=info;
  const pictures=__PICTURES__;
  const media=path=>{
    if(!path||path.startsWith('data:')||path.startsWith('/media/'))return path;
    const explicit=inputs.slots?.[path]??inputs.slots?.[path.replace(/f_\d+\.jpg$/, 'f_%04d.jpg')]
      ??inputs.slots?.[path.split('/')[1]];
    if(explicit)return explicit;
    if(/noise|grain/i.test(path))return pictures.noise;
    if(/handover/.test(path))return pictures.giver;
    if(/notebook|mirror_cut/.test(path))return pictures.notebook;
    if(/robot/.test(path))return pictures.receiver;
    if(/talk|presenter|face/.test(path))return inputs.voice||pictures.presenter;
    return inputs.screen||pictures.example;
  };
  const owner=container.ownerDocument;
  const inner=Object.getOwnPropertyDescriptor(Element.prototype,'innerHTML');
  function make(tag){
    const el=owner.createElement(tag);
    Object.defineProperty(el,'innerHTML',{get:inner.get,set(value){
      inner.set.call(this,String(value).replace(/(<img\b[^>]*?\bsrc\s*=\s*)(["'])(.*?)\2/gi,
        (_,prefix,q,path)=>{
          const src=media(path);
          const key=/talk|presenter|face/.test(path)?'voice':'screen';
          const bind=src===inputs[key]?' data-binding="'+key+'"':'';
          return prefix+q+src+q+bind;
        }));
    }});
    return el;
  }
  function Image(){
    const el=owner.createElement('img');
    const desc=Object.getOwnPropertyDescriptor(HTMLImageElement.prototype,'src');
    Object.defineProperty(el,'src',{get:desc.get,set(v){desc.set.call(this,media(v))}});
    return el;
  }
  shadow.innerHTML='<style></style><div id="stage"><div id="world"></div><div id="fx"></div><div id="ov"></div></div>';
  const stage=shadow.getElementById('stage');
  const css=__STYLESHEET__;
  shadow.querySelector('style').textContent=css+'#stage{position:relative;overflow:hidden;width:'+width+'px;height:'+height+'px;transform-origin:0 0}';
  const document={createElement:make,createElementNS:owner.createElementNS.bind(owner),
    getElementById:id=>shadow.getElementById(id),fonts:owner.fonts,head:shadow,
    get images(){return shadow.querySelectorAll('img')}};
  const CONFIG={width,height,brand:'Aqin',fps:60,demo:true,talkFrames:0,subtitles:false,end:frameCount/60,
    race:{keys:[0,frameCount/60,frameCount/60+1],labels:['开始','结束']}};
  const MACRO_PLAN={pack,fps:60,end_frame:frameCount,scenes:[{id,sceneId:id,output_start_frame:0,
    output_end_frame:frameCount,time_map:[{source:source.start,output_frame:0},{source:source.end,output_frame:frameCount}]}]};
  const WALL=info.wall?Array.from({length:inputs.wall?.length||389},(_,i)=>['示意 '+(i+1),'']):[];
  const TALKMAP=[[0,1]], TALKF=['speaker'],FACE={speaker:{f:[0,1],cx:[.5,.5],cy:[.42,.42],h:[.28,.28]}};
  const SUBS=[], PACK_LAYOUT={name:layout,pack,width,height},PACK_NUMBERS=info.numbers;
  const window={CONFIG,MACRO_PLAN,PACK_LAYOUT,PACK_NUMBERS,PACK_BRAND:'Aqin',PACK_BRAND_HTML:'Aqin',
    PACK_PRESENTER_LABEL:'主讲示意',PACK_WALL_UNIQUE_COUNT:WALL.length,MACRO_IS_OPENING_SCENE:true,
    MACRO_OUTPUT_T:0,MACRO_NUMBERS_BY_INSTANCE:[PACK_NUMBERS],MACRO_SOURCE_SFX:[],
    SHOWCASE_LAYOUT:{layout,width,height,presenterEndSeconds:null},DOUBAO_OUTPUT_VOX:Array(frameCount).fill(0)};
  const PACK_PLAIN_TEXT=value=>{
    const text=owner.createElement('textarea');
    text.innerHTML=value.replace(/<br\s*\/?\s*>/gi,'\n');
    return text.value;
  };
  const values=Object.fromEntries(info.params.map(p=>{
    const value=props[p.key]??p.value;
    if(typeof value!=='string'||!value.trim()||
       (p.type==='color'?!/^#[a-f0-9]{6}$/i.test(value):[...value].length>p.maxLength))throw Error('invalid-prop:'+p.key);
    return [p.key,value];
  }));
  const aText=key=>values[key].replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
    .replaceAll('"','&quot;').replaceAll("'",'&#39;');
  const accent=values.accent;
  container.style.setProperty('--accent',accent);
  stage.style.setProperty('--accent',accent);
  stage.style.setProperty('--tint','color-mix(in srgb, '+accent+' 61%, white)');
  function fit(){
    const scale=Math.min(container.clientWidth/width,container.clientHeight/height)||1;
    stage.style.transform='scale('+scale+')';
    stage.style.left=(container.clientWidth-width*scale)/2+'px';
    stage.style.top=(container.clientHeight-height*scale)/2+'px';
  }
  fit();
  /*ART*/
  /*UNITS*/
  function replaceTokens(){
    const walker=owner.createTreeWalker(stage,NodeFilter.SHOW_TEXT);
    for(let n=walker.nextNode();n;n=walker.nextNode()){
      if(n.data.includes('AQINFIELD'))n.data=n.data.replace(/AQINFIELD(\w+?)END/g,(_,name)=>values[name]??_);
      if(layout==='portrait'&&n.parentElement.closest('.e .e')&&Object.values(values).includes(n.data))
        n.parentElement.style.willChange='transform';
    }
  }
  replaceTokens();
  // The drawing is always a single scene. The outer timeline is responsible
  // for ordering scenes and stretching holds. Never resample a cue's duration.
  (() => {
    if (SCENES.length!==1 || !Number.isInteger(frameCount) || frameCount<=0) throw Error('invalid drawing');
    const scene=SCENES[0], world=$('world'), span=source.end-source.start;
    const family=pack.includes('paper')?'paper':pack.includes('editorial')?'editorial':
      pack.includes('console')?'instrument':pack.includes('showcase')?'depth':
      pack.includes('sticker')?'sticker':pack.includes('kinetic')?'kinetic':'performance';
    const counts=new Map();
    for(const cue of SFX.splice(0)){
      const time=cue.t;
      const at=time>source.end ? frameCount+Math.round((time-source.end)*60)
                               : Math.max(0,Math.round(frameCount*((time-source.start)/span)));
      if(at>=frameCount)continue;
      const key=JSON.stringify([time,cue.type,cue.d??null,cue.n??null]);
      const n=counts.get(key)??0;
      counts.set(key,n+1);
      SFX.push({...cue,t:at/60,sourceAt:time,sceneInstanceId:id,
        eventId:JSON.stringify([pack,id,key,n]),soundFamily:family});
    }
    SFX.sort((a,b)=>a.t-b.t);
    window.END=frameCount/60;
    window.PACK_NUMBERS=info.numbers;
    window.MACRO_MEDIA_ALIAS={};
    window.MACRO_VIDEO_CLOCKS=[];
    scene.el.style.display='block';
    window.renderAt=t=>{
      if(!Number.isFinite(t))throw Error('invalid local time');
      const frame=Math.min(frameCount-1,Math.max(0,Math.floor(t*60+1e-6)));
      const stamp=lerp(source.start,source.end,frame/frameCount);
      window.PACK_OUTPUT_TIME=window.MACRO_OUTPUT_T=frame/60;
      window.MACRO_TEMPLATE_SOURCE_T=stamp;
      scene.update(stamp);
      for(const n of scene.el.querySelectorAll('[style]')){
        const before=n.style.transform;
        const after=before.replace(/(?:\s+scale\(0(?:,\s*0)?\)){2,}$/,' scale(0, 0)');
        if(after!==before)n.style.transform=after;
      }
      const cam=scene.cam(stamp);
      world.style.transform=cam?'translate('+(cam.sx||0).toFixed(2)+'px,'+(cam.sy||0).toFixed(2)+
        'px) scale('+(cam.z||1).toFixed(4)+') translate('+(960-(cam.x||960)).toFixed(2)+
        'px,'+(540-(cam.y||540)).toFixed(2)+'px)':'';
      world.style.filter='';
      scene.macroTransition?.({frame,fps:60,item:MACRO_PLAN.scenes[0],nextItem:null,nextScene:null});
      window.OVERLAY?.(frame/60);
    };
    window.WALL_READY_COUNT=WALL.length;
    window.READY=owner.fonts.ready.then(()=>window.renderAt(0));
  })();

  /*LAYOUT*/
  const fill=()=>{
    for(const img of document.images){
      const key=img.dataset.binding;
      if(key && inputs[key] && img.getAttribute('src')!==inputs[key])img.src=inputs[key];
    }
  };
  const ready=window.READY.then(async()=>{
    await document.fonts.ready;
    fill();
    await Promise.all([...document.images].filter(el=>el.src).map(el=>el.decode()));
  });
  return {ready,stage,fit,events:SFX,async render(frame){
    await ready;
    await window.renderAt(Math.min(frameCount-1,Math.max(0,frame))/60);
    // Status panels and frame counters may recreate their text on each tick.
    if(stage.textContent.includes('AQINFIELD'))replaceTokens();
    fill();
    await Promise.all([...document.images].filter(el=>el.src&&!el.complete).map(el=>el.decode()));
  }};
}
