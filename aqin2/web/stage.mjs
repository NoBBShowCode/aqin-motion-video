// Runs only inside the opaque-origin sandbox. The private port carries data,
// never authenticated URLs, host credentials or arbitrary filesystem requests.
window.addEventListener('message', async event => {
  if(event.source!==parent)return;
  const idle=window.requestIdleCallback.bind(window);
  const blocked=()=>{throw Error('blocked in live stage')};
  for(const name of ['open','fetch','WebSocket','WebTransport','RTCPeerConnection','EventSource','XMLHttpRequest',
    'Worker','SharedWorker','Date','setInterval','setTimeout','requestAnimationFrame','requestIdleCallback']){
    Object.defineProperty(window,name,{value:blocked,configurable:false,writable:false});
  }
  for(const [obj,key] of [[Math,'random'],[Crypto.prototype,'getRandomValues'],[Crypto.prototype,'randomUUID'],[Performance.prototype,'now']]){
    Object.defineProperty(obj,key,{value:blocked,configurable:false,writable:false});
  }
  const port=event.ports[0];
  const url=(data,type)=>URL.createObjectURL(new Blob([data],{type}));
  const script=source=>url(source,'text/javascript');
  const {project,modules,time,runtime,font,images,videos}=event.data;
  const assets=project.assets=Object.create(null);
  const instances=new Map(), recent=new Map();
  let draft,clear=new Map();
  const fail=e=>port.postMessage({error:e.message||String(e)});
  try {
    const family=new FontFace('Aqin',font);
    document.fonts.add(await family.load());
    for(const [key,data] of Object.entries(images))
      assets[key]={src:URL.createObjectURL(data)};
    for(const key of Object.keys(videos)){
      const frames=Object.create(null);
      assets[key]={video:true,frames:new Proxy(frames,{
        get(target,index){
          const id=key+'/'+String(index);
          if(clear.has(id))return clear.get(id);
          if(!target[index])return;
          if(!recent.has(id)){
            if(recent.size>=48){
              const first=recent.keys().next().value;
              URL.revokeObjectURL(recent.get(first));recent.delete(first);
            }
            recent.set(id,URL.createObjectURL(target[index]));
          }
          return recent.get(id);
        }
      })};
    }
    const engine=await import(script(runtime.replace("'./time.mjs'",JSON.stringify(script(time)))));
    for(const [key,data] of Object.entries(event.data.fonts??{}))
      (project.fonts??={})[key]=URL.createObjectURL(data);
    const driver={
      module(name,instance){
        if(!Object.hasOwn(modules,name))throw Error('missing-component');
        if(!instances.has(instance))instances.set(instance,import(script(modules[name])));
        return instances.get(instance);
      },
      draft(scene,node){
        if(scene.sceneId===draft?.sceneId&&node.nodeId===draft.nodeId)return draft;
      },
      override(scene,node){
        if(scene.sceneId===draft?.sceneId&&node.nodeId===draft.nodeId)return draft.transformOverride;
      }
    };
    await engine.mount(project,driver);
    // Old 07-A compiles its WebGL renderer on the first renderAt call. Warm
    // the per-module shader cache during proxy preparation, without adding
    // scenes to the stage or keeping any extra timeline mounts alive.
    const warm=project.scenes.flatMap(scene=>scene.nodes.filter(node=>
      node.type==='component'&&scene.designRefs?.some(ref=>ref.packageId==='07-A'))
      .map(node=>({node,scene})));
    async function prepare3D(){
      for(const {node,scene} of warm){
        await new Promise(r=>idle(r,{timeout:500}));
        const id=scene.sceneId+'/'+node.nodeId;
        if(instances.has(id))continue;
        const mod=await driver.module(node.component,id);
        const holder=document.createElement('div');
        mod.mount(holder,assets);
        mod.renderAt(0,node.props,{fps:60,outputFrame:scene.startFrame,sceneDuration:scene.endFrame-scene.startFrame});
        holder.replaceChildren();
      }
      port.postMessage({shaders:true});
    }
    let warming=false;
    port.onmessage=async ({data})=>{
      try{
        if(data.video){
          const {key,first,last,file}=data.video;
          const bytes=new Uint8Array(data.bytes);
          const stream=new Blob([bytes],{type:'image/jpeg'});
          let start=0,index=first;
          for(let end=1;end<bytes.length;end++){
            if(bytes[end-1]===255&&bytes[end]===217){
              assets[key].frames[index++]=stream.slice(start,end+1,'image/jpeg');
              start=end+1;
            }
          }
          if(index!==last||start!==bytes.length)throw Error('invalid-proxy-stream');
          port.postMessage({ready:file});
          return;
        }
        if(data.signatureInit){
          const setup=await import(script('export default '+data.signatureInit.source));
          await setup.default(data.signatureInit.data);
          port.postMessage({signatureReady:true});return;
        }
        draft=data.draft;
        clear=new Map((data.clear??[]).map(x=>[x.key+'/'+x.index,x.src]));
        const signature=window.__motiongitSignature;
        signature?.before();
        const boxes=await window.renderAt(data.frame);
        if(data.signature&&signature){
          const {x,y,w,h}=signature.slot;
          const probe=document.createElement('canvas');
          probe.width=w;probe.height=h;
          const ctx=probe.getContext('2d');
          ctx.fillStyle='#f2f5fa';ctx.fillRect(0,0,w,h);
          for(const source of document.querySelectorAll('#stage section:not([hidden]) canvas,#stage section:not([hidden]) img')){
            const r=source.getBoundingClientRect();
            if(r.width&&r.height)ctx.drawImage(source,r.x-x,r.y-y,r.width,r.height);
          }
          await signature.draw(data.frame/60,await createImageBitmap(probe));
        }
        port.postMessage({frame:data.frame,serial:data.serial,boxes});
        if(!warming){
          warming=true;
          prepare3D().catch(fail);
        }
      }catch(e){fail(e)}
    };
    port.postMessage({ready:true});
  }catch(e){fail(e)}
},{once:true});
