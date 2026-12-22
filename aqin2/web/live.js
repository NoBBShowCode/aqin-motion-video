// One transport per editor/revision. AudioContext owns elapsed time, including
// when a slow renderer misses a vsync. A single queued seek replaces older work.
let transport;
class LiveStage {
  constructor(screen,revision){
    this.screen=screen;
    this.revision=revision;
    this.controller=new AbortController();
    this.ready=new Set();
    this.sources=[];
    this.serial=0;
    this.open().catch(e=>this.fail(e));
  }
  get active(){return !this.controller.signal.aborted&&this.screen.isConnected}
  message(text){
    if(this.active)$('#liveState').textContent=text;
  }
  fail(error){
    if(!this.active)return;
    this.stop();
    this.failed=true;
    this.screen.querySelectorAll('.hit').forEach(el=>el.remove());
    this.message('实时预览失败 · '+error.message);
    $('#retryLive').hidden=false;
  }
  async resource(name){
    const response=await fetch('/media?live='+encodeURIComponent(name),{headers:auth,signal:this.controller.signal});
    if(!response.ok)throw Error((await response.json()).error);
    return response;
  }
  async open(){
    const data=this.data=await call('live',this.revision);
    if(!this.active)return;
    const {stage,tracks,required,...payload}=data;
    const {width,height}=payload.project.canvas;
    const iframe=this.iframe=document.createElement('iframe');
    iframe.title='当前编辑版';
    iframe.sandbox='allow-scripts';
    iframe.width=width;iframe.height=height;
    iframe.tabIndex=-1;
    const loaded=new Promise(resolve=>iframe.onload=resolve);
    iframe.srcdoc=`<!doctype html><meta charset="utf-8">
      <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'nonce-${scriptNonce}' blob:; style-src 'unsafe-inline'; img-src data: blob:; font-src blob:; connect-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'">
      <style>*{box-sizing:border-box;animation:none!important;transition:none!important}
      body{margin:0;font:600 18px Aqin,sans-serif}#stage{width:100vw;height:100vh;overflow:hidden;position:relative;background:#f2f5fa}span{white-space:pre}</style>
      <main id="stage"></main><script nonce="${scriptNonce}">${stage}<\/script>`;
    const safe=this.screen.querySelector('.signatureZone');
    this.screen.replaceChildren(iframe);
    if(safe)this.screen.append(safe);
    this.observer=new ResizeObserver(([entry])=>{iframe.style.transform='scale('+entry.contentRect.width/width+')'});
    this.observer.observe(this.screen);
    const {port1,port2}=new MessageChannel();
    this.port=port1;
    port1.onmessageerror=()=>this.fail(Error('预览数据读取失败'));
    port1.onmessage=({data})=>this.receive(data);
    const font=this.resource(payload.font).then(r=>r.arrayBuffer());
    const images=await Promise.all(Object.entries(payload.images).map(async ([id,file])=>
      [id,await (await this.resource(file)).blob()]));
    payload.images=Object.fromEntries(images);
    payload.font=await font;
    payload.fonts=Object.fromEntries(await Promise.all(Object.entries(payload.fonts??{}).map(async ([id,file])=>
      [id,await (await this.resource(file)).blob()])));
    await loaded;
    if(!this.active)return;
    iframe.contentWindow.postMessage(payload,'*',[port2,payload.font]);
    this.parts=Object.entries(data.videos).flatMap(([key,parts])=>parts.map(part=>({...part,key})));
    this.audio=new AudioContext({sampleRate:48000});
    this.limiter=this.audio.createDynamicsCompressor();
    this.limiter.threshold.value=-8;
    this.limiter.ratio.value=12;
    this.limiter.connect(this.audio.destination);
    const buffers=new Map();
    const decode=async file=>this.audio.decodeAudioData(await (await this.resource(file)).arrayBuffer());
    for(const t of tracks)if(!buffers.has(t.file))buffers.set(t.file,decode(t.file));
    await Promise.all(tracks.map(async track=>{track.buffer=await buffers.get(track.file)}));
    if(!this.active)return;
    this.audioReady=true;
    waveform(tracks);
    this.progress();
    for(const video of this.parts){
      if(!this.active)return;
      const bytes=await (await this.resource(video.file)).arrayBuffer();
      port1.postMessage({video,bytes},[bytes]);
    }
  }
  progress(){
    if(!this.active||this.failed)return;
    const total=this.parts.length;
    this.warm=!!(this.mounted&&this.shaders&&this.ready.size===total&&this.audioReady);
    this.screen.dataset.warm=String(this.warm);
    this.message(this.warm?(this.skipped?'代理预览 · 已跳帧':'实时试听 · 代理已就绪'):
      '正在准备试听和代理 '+this.ready.size+' / '+total);
  }
  receive(data){
    if(data.signatureReady){this.signatureReady=true;this.request(frame,true);return}
    if(!this.active||this.failed)return;
    if(data.error)return this.fail(Error(data.error));
    if(data.shaders){this.shaders=true;this.progress();return}
    if(data.ready){
      if(data.ready===true){
        this.mounted=true;
        if(viewport.signature&&hasSignature()){this.loadingSignature=true;api('signature').then(signatureInit=>{
          if(this.active)this.port.postMessage({signatureInit});
        }).catch(e=>{this.loadingSignature=false;this.message(e.message)})}
      }
      else this.ready.add(data.ready);
      this.progress();
    }else{
      this.drawing=false;
      if(data.serial===this.serial||(this.playing&&this.sent.playback)){
        this.iframe.style.visibility='visible';
        this.screen.dataset.frame=data.frame;
        this.screen.dataset.quality=this.sent.clear?'clear':'proxy';
        this.screen.dataset.serial=data.serial;
        this.lastBoxes=data.boxes;
        if(!this.playing)showHits(data.boxes);
        if(this.sent.refine&&!this.playing)this.refine(data.frame,data.serial);
      }
    }
    this.flush();
  }
  flush(){
    if(!this.active||!this.mounted||this.failed||this.drawing||!this.queued)return;
    if(this.data.required[this.queued.scene].some(f=>!this.ready.has(f)))return;
    this.drawing=true;
    this.sent=this.queued;
    this.queued=null;
    this.port.postMessage({...this.sent,signature:viewport.signature&&this.signatureReady});
  }
  request(target,refine=false,draft=null){
    const scene=state.scenes.find(s=>s.startFrame<=target&&target<s.endFrame).sceneId;
    if(!this.playing&&this.drawing&&this.sent.frame!==target){
      this.iframe.style.visibility='hidden';
      this.screen.querySelectorAll('.hit').forEach(e=>e.remove());
    }
    this.queued={frame:target,serial:++this.serial,scene,refine,draft,playback:this.playing};
    this.flush();
    return this.serial;
  }
  async refine(target,serial){
    try{
      const scene=this.sent.scene;
      const clear=this.data.required[scene].length?
        await call('liveClear',{...this.revision,frame:target}):[];
      if(!this.active||serial!==this.serial)return;
      if(!clear.length){this.screen.dataset.quality='clear';return}
      this.queued={frame:target,serial,scene,clear,draft:this.sent.draft};
      this.flush();
    }catch(e){
      if(serial===this.serial)this.message('清晰帧加载失败 · '+e.message);
    }
  }
  stop(){
    this.playing=false;
    cancelAnimationFrame(this.tick);
    for(const source of this.sources)source.stop();
    this.sources=[];
    if(!this.active)return;
    $('[data-act=playLive]').textContent='播放当前编辑版（实时）';
    if(this.lastBoxes)showHits(this.lastBoxes);
  }
  async master(){
    if(!this.warm||this.preparingMaster)return;
    this.stop();
    this.preparingMaster=true;
    this.message('正在按导出配方混音');
    try{
      if(!this.masterTrack){
        const info=await call('masterPreview',this.revision);
        if(!this.active)return;
        const bytes=await (await this.resource(info.file)).arrayBuffer();
        const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
        if([...hash].map(b=>b.toString(16).padStart(2,'0')).join('')!==info.sha256)throw Error('混音文件已改变');
        const buffer=await this.audio.decodeAudioData(bytes);
        if(buffer.sampleRate!==48000||buffer.length!==info.samples)throw Error('混音采样时钟不匹配');
        this.masterTrack={at:0,buffer};
        this.screen.dataset.masterDigest=info.sha256;
      }
      if(this.active&&!this.playing)await this.play(false,true);
    }finally{this.preparingMaster=false}
  }
  async play(loop=false,master=false){
    if(this.playing){this.stop();this.request(frame,true);return}
    if(!this.warm){if(!this.failed)this.message('正在准备试听和代理');return}
    this.playing=true;
    this.serial++;
    this.queued=null;
    await this.audio.resume();
    if(!this.active||!this.playing)return;
    const scene=current(),end=loop?scene.endFrame:state.canvas.durationFrames;
    const first=loop?scene.startFrame:(frame===end-1?0:frame);
    const start=this.audio.currentTime+.025;
    this.message(master?'成片混音 · 画面为代理':'分轨试听 · 画面为代理');
    for(const t of master?[this.masterTrack]:this.data.tracks){
      const offset=Math.max(0,(first-t.at)/60);
      if(t.at>=end||offset>=t.buffer.duration)continue;
      const source=this.audio.createBufferSource(),gain=this.audio.createGain();
      source.buffer=t.buffer;
      gain.gain.value=master?1:auditionGain(t);
      t.output=gain;
      source.connect(gain).connect(master?this.audio.destination:this.limiter);
      source.start(start+Math.max(0,(t.at-first)/60),offset,(end-Math.max(first,t.at))/60);
      this.sources.push(source);
    }
    this.start=start;
    this.first=first;
    this.skipped=false;
    $('[data-act=playLive]').textContent='暂停';
    this.screen.querySelectorAll('.hit').forEach(e=>e.remove());
    let last=first-1;
    const update=()=>{
      if(!this.playing||!this.active)return;
      const next=first+Math.max(0,Math.floor((this.audio.currentTime-start)*60));
      if(next>=end){
        this.stop();
        if(loop){updatePlayhead(first);this.play(true).catch(e=>this.fail(e))}
        else seek(end-1);
        return;
      }
      if(next!==last){
        if(next>last+1&&!this.skipped){this.skipped=true;this.progress()}
        last=next;
        updatePlayhead(next);
        // Submit one frame ahead for composition at the next display refresh.
        this.request(Math.min(end-1,next+1));
      }
      this.tick=requestAnimationFrame(update);
    };
    update();
  }
  dispose(){
    this.stop();
    this.controller.abort();
    this.observer?.disconnect();
    this.port?.close();
    this.audio?.close();
  }
}
