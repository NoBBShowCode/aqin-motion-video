import fs from 'node:fs';
import {spawn} from 'node:child_process';
import {createSignature} from '../scripts/output-signature.mjs';
import {eventsAt} from './time.mjs';

// Only the host supplies output paths. The browser receives no filesystem handles.
export async function encode(host,project,options,draw){
  const {width,height,durationFrames,fps}=project.canvas;
  const {first=0,last=durationFrames,output,filter,still,stillFrame,signature=true}=options;
  if(!(0<=first && first<last && last<=durationFrames))throw Error('invalid capture range');
  const overlay=signature?await createSignature(host.page,{width,height,duration:durationFrames/fps,
    fps,selector:'#stage',mode:'dom'}):null;
  const args=['-n','-v','error','-f','image2pipe','-framerate',String(fps),'-c:v','png','-i','pipe:0',
    '-vf',filter,'-map_metadata','-1','-c:v','libx264','-preset','veryfast','-qp','0','-pix_fmt','yuv420p',
    '-color_range','tv','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',
    '-frames:v',String(last-first),'-an','-movflags','+faststart',output];
  const ff=spawn('ffmpeg',args,{stdio:['pipe','ignore','pipe'],windowsHide:true});
  let diagnostic='';
  ff.stderr.setEncoding('utf8');
  ff.stderr.on('data',d=>{diagnostic=(diagnostic+d).slice(-3000)});
  ff.stdin.on('error',e=>{diagnostic+=e.message});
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
      await new Promise((ok,fail)=>ff.stdin.write(bytes,e=>e?fail(e):ok()));
      if(options.progress && (f%6===0||f===last-1))fs.writeFileSync(options.progress,String(f-first+1));
    }
    ff.stdin.end();
    if(await done!==0)throw Error('FFmpeg: '+diagnostic);
  }finally{
    if(ff.exitCode===null)ff.kill();
    await done;
  }
  return {first,last,frames:last-first,signature:{enabled:!!overlay,...overlay?.receipt},soundEvents:eventsAt(project)};
}
