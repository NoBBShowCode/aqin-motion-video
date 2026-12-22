import fs from 'node:fs';
import {spawn} from 'node:child_process';
import {createSignature} from './core/output-signature.mjs';
import {eventsAt} from './time.mjs';

// Only the host supplies output paths. The browser receives no filesystem handles.
export async function encode(host,project,options,draw){
  const {width,height,durationFrames,fps}=project.canvas;
  const {first=0,last=durationFrames,output,filter,still,stillFrame,signature=true}=options;
  if(!(0<=first && first<last && last<=durationFrames))throw Error('invalid capture range');
  // The signature samples only a small corner. Use the same lossless CDP
  // capture as the main frame so Playwright does not wait for stable layout
  // and fonts again for every signature probe.
  const cdp=signature?await host.page.context().newCDPSession(host.page):null;
  const probe={
    evaluate:host.page.evaluate.bind(host.page),
    async screenshot({clip}){
      const x=Math.floor(clip.x),y=Math.floor(clip.y);
      const width=Math.min(project.canvas.width,Math.ceil(clip.x+clip.width))-x;
      const height=Math.min(project.canvas.height,Math.ceil(clip.y+clip.height))-y;
      const result=await cdp.send('Page.captureScreenshot',{format:'png',optimizeForSpeed:true,
        clip:{x,y,width,height,scale:1},captureBeyondViewport:false});
      return Buffer.from(result.data,'base64');
    }
  };
  const overlay=signature?await createSignature(probe,{width,height,duration:durationFrames/fps,
    fps,selector:'#stage',mode:'dom',directSample:true}):null;
  const parts=options.parts??[{first,last,output}];
  if(!parts.length)throw Error('empty capture');
  let cursor=first;
  for(const part of parts){
    if(!Number.isInteger(part.first)||!Number.isInteger(part.last)||part.first<cursor||
       part.last<=part.first||part.last>last)throw Error('invalid part range');
    await encodePart(host,options,draw,overlay,part,fps,filter,first,still,stillFrame);
    cursor=part.last;
  }
  return {first,last,frames:parts.reduce((sum,p)=>sum+p.last-p.first,0),
    signature:{enabled:!!overlay,...overlay?.receipt},soundEvents:eventsAt(project)};
}

async function encodePart(host,options,draw,overlay,{first,last,output},fps,filter,origin,still,stillFrame){
  // Explicit memory budget for busy workstations. Keep the normal command
  // byte-for-byte identical when no cap is requested.
  const limit=process.env.AQIN_RENDER_THREADS;
  if(limit!==undefined&&!/^(?:[1-9]|[12][0-9]|3[0-2])$/.test(limit))throw Error('invalid-render-threads');
  const threads=limit?['-threads',limit]:[];
  const args=['-n','-v','error',...(limit?['-filter_threads',limit]:[]),'-f','image2pipe','-framerate',String(fps),'-c:v','png',...threads,'-i','pipe:0',
    '-vf',filter,'-map_metadata','-1','-c:v','libx264',...threads,'-preset','veryfast','-qp','0','-pix_fmt','yuv420p',
    '-color_range','tv','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',
    '-frames:v',String(last-first),'-an','-movflags','+faststart',output];
  const ff=spawn('ffmpeg',args,{stdio:['pipe','ignore','pipe'],windowsHide:true});
  let diagnostic='';
  ff.stderr.setEncoding('utf8');
  ff.stderr.on('data',d=>{diagnostic=(diagnostic+d).slice(-3000)});
  let writeError;
  ff.stdin.on('error',e=>{writeError=e;diagnostic+=e.message});
  const pending=[];
  const done=new Promise(resolve=>{
    ff.on('error',e=>{diagnostic=e.message;resolve(-1)});
    ff.on('close',resolve);
  });
  try{
    for(let f=first;f<last;f++){
      if(options.cancel && fs.existsSync(options.cancel))throw Error('cancelled');
      await overlay?.before();
      await draw(f);
      if(await host.page.evaluate(()=>!!document.querySelector('video,audio'))) throw Error('native playback forbidden');
      await overlay?.draw(f/fps);
      const bytes=Buffer.from(await host.capture(),'base64');
      if(still&&f===stillFrame)fs.writeFileSync(still,bytes,{flag:'wx'});
      // Keep at most three PNGs in flight. Observe errors even during the next capture.
      pending.push(new Promise(resolve=>ff.stdin.write(bytes,e=>{if(e)writeError=e;resolve()})));
      if(pending.length>=(limit?1:3))await pending.shift();
      if(writeError)throw writeError;
      if(options.progress && (f%6===0||f===last-1))fs.writeFileSync(options.progress,String(f-origin+1));
    }
    await Promise.all(pending);
    if(writeError)throw writeError;
    ff.stdin.end();
    if(await done!==0)throw Error('FFmpeg: '+diagnostic);
  }finally{
    if(ff.exitCode===null)ff.kill();
    await done;
  }
}
