import assert from 'node:assert/strict';
import test from 'node:test';
import {choice,tunedBrowser} from '../tune.mjs';

test('only accelerate on identical output and a repeatable improvement',()=>{
  const record=(t,digest='ok')=>({ms:Array(7).fill(t),digest});
  assert.equal(choice(record(10),record(5)),'auto');
  assert.equal(choice(record(10),record(9)),'off');
  assert.equal(choice(record(10),record(1,'changed')),'off');
  assert.equal(choice(record(10),record(0)),'off');
});
test('probe on a software-only host uses CPU without a benchmark',async()=>{
  const launches=[];
  const fake={launch:async options=>{
    launches.push(options.args);
    return {newBrowserCDPSession:async()=>({send:async()=>({gpu:{auxAttributes:{glRenderer:'SwiftShader'}}}),detach:async()=>{}}),
      close:async()=>{}};
  }};
  const result=await tunedBrowser(fake,{}, {probe:true});
  assert.equal(result.graphics.mode,'cpu');
  assert.equal(result.benchmark,undefined);
  assert.ok(launches.at(-1).includes('--disable-gpu'));
});
