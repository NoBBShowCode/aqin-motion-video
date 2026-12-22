// Reopen each revision using exactly the modules read from the project.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {audit,launch} from '../audit.mjs';

const root=process.argv[2], destination=process.argv[4]??root;
let browser=await launch();
async function capture(project,options){
  // A GPU process may become unresponsive under memory pressure. Retry only
  // the interrupted still, from the pinned JSON and module in a fresh browser.
  for(let attempt=0; ;attempt++){
    let timer;
    try {
      return await Promise.race([audit(browser,project,options),new Promise((_,reject)=>{
        timer=setTimeout(()=>reject(Error("stalled-still")),90000);
      })]);
    } catch(error) {
      if(attempt || error.message!=='stalled-still')throw error;
      console.warn('restarting stalled browser');
      await browser.close();
      browser=await launch();
    } finally {clearTimeout(timer)}
  }
}
const folders=fs.readdirSync(root).filter(name=>fs.statSync(path.join(root,name)).isDirectory()).sort();
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
try{
  for(const entry of folders){
    console.log(entry,"render");
    const dir=path.join(root,entry), frames=[];
    for(const i of [0,1]){
      const project=JSON.parse(fs.readFileSync(path.join(dir,i+'.json')));
      const node=project.scenes[0].nodes[0];
      const bytes=fs.readFileSync(path.join(dir,node.component));
      assert.equal(hash(bytes),node.componentSha256);
      const files=new Map([[node.component,bytes]]);
      const stillFrame=Math.floor(project.canvas.durationFrames*.46);
      const {png}=await capture(project,{files,stillFrame});
      const data=Buffer.from(png,'base64');
      assert.equal(data.subarray(1,4).toString(),'PNG');
      assert.equal(data.readUInt32BE(16),project.canvas.width);
      assert.equal(data.readUInt32BE(20),project.canvas.height);
      fs.mkdirSync(path.join(destination,entry),{recursive:true});
      fs.writeFileSync(path.join(destination,entry,i+'.png'),data);
      frames.push(hash(data));
    }
    assert.notEqual(frames[0],frames[1],entry);
    console.log(entry,'PASS');
  }
  assert.equal(folders.length,Number(process.argv[3]));
}finally{await browser.close()}
