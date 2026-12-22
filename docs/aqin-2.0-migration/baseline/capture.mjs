import fs from 'node:fs';import path from 'node:path';import {pathToFileURL} from 'node:url';import {createHash} from 'node:crypto';
const {sandbox,launch}=await import(pathToFileURL(path.resolve('aqin2/audit.mjs')));
const out=process.argv[2], browser=await launch(),hash=x=>createHash('sha256').update(x).digest('hex');
let result={};
try{for(const sub of fs.readdirSync(out).filter(s=>/^[0-9]{2}-[A-Z]-/.test(s))){
const dir=path.join(out,sub), files=new Map(fs.readdirSync(dir).map(f=>[f,fs.readFileSync(path.join(dir,f))]));
const clips=JSON.parse(files.get('clips.json')), {width,height}=clips[0].info,errors=new Set();
const host=await sandbox(browser,files,'sequence.html',{width,height},errors);
try{await host.page.evaluate(()=>window.motionDemo.ready);
for(const {info:u} of clips){
const key=sub+'-'+u.id;const samples=[];
for (const f of [u.start, u.start+Math.floor(u.frameCount*.46),u.end-1]){
const audio=await host.page.evaluate(async n=>{await window.motionDemo.renderAt(n/60);await document.fonts.ready;return window.SFX},f);
const png=Buffer.from(await host.capture(),'base64');fs.writeFileSync(path.join(dir,u.id+'-'+f+'.png'),png);
samples.push([f,hash(png),hash(JSON.stringify(audio||[]))]);
}
result[key]=samples;}
if(errors.size) throw Error([...errors].join(';'));
console.log(sub,Object.keys(result).length);
}finally{await host.close()}}
}finally{await browser.close();fs.writeFileSync(path.join(out,'samples.json'),JSON.stringify(result,null,2))}
if(Object.keys(result).length!==101)throw Error('incomplete');
