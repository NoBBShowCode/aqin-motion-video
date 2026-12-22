import test from 'node:test';
import assert from 'node:assert/strict';
import {graphicsStatus, launchRenderBrowser} from '../scripts/render_browser.mjs';

const gpu = {
  auxAttributes:{glRenderer:'ANGLE (Intel, UHD Graphics 630, D3D11)'},
  featureStatus:{'2d_canvas':'enabled', gpu_compositing:'enabled_on'},
  devices:[{deviceString:'Intel UHD Graphics 630'}, {deviceString:'Microsoft Basic Render Driver'}]
};
const options = {headless:true, chromiumSandbox:true, args:['--force-color-profile=srgb']};
function fake(info, failure) {
  const calls = [];
  const chromium = {
    async launch(opts) {
      calls.push(opts.args);
      assert.equal(opts.chromiumSandbox, true);
      if (failure === 'launch' && calls.length === 1) throw Error('gpu startup');
      return {
        close:async () => calls.push('close'),
        newBrowserCDPSession:async () => ({
          async send(method) {
            assert.equal(method, 'SystemInfo.getInfo');
            if (failure === 'probe') throw Error('unsupported');
            return {gpu:info};
          },
          detach:async () => calls.push('detach')
        })
      };
    }
  };
  return {calls, chromium};
}
const accelerated = [...options.args, '--enable-gpu'];
const disabled = [...options.args, '--disable-gpu', '--disable-accelerated-2d-canvas'];

test('keeps a confirmed hardware browser even when a secondary adapter is software', async () => {
  const {calls,chromium} = fake(gpu);
  const {graphics} = await launchRenderBrowser(chromium, options, 'auto');
  assert.equal(graphics.mode, 'gpu');
  assert.deepEqual(calls, [accelerated,'detach']);
});

test('no renderer, software and disabled features do not count as acceleration', () => {
  assert.equal(graphicsStatus().mode,'cpu');
  for (const glRenderer of ['', 'SwiftShader Device', 'llvmpipe', 'Microsoft Basic Render Driver', 'WARP'])
    assert.equal(graphicsStatus({...gpu,auxAttributes:{glRenderer}}).mode,'cpu');
  for (const key of ['2d_canvas','gpu_compositing'])
    assert.equal(graphicsStatus({...gpu,featureStatus:{...gpu.featureStatus,[key]:'disabled_software'}}).mode,'cpu');
});

test('unusable session is closed before a single CPU retry', async () => {
  for (const failure of [undefined,'launch','probe']) {
    const {calls,chromium} = fake({},failure);
    const {graphics} = await launchRenderBrowser(chromium,options,'auto');
    assert.equal(graphics.mode,'cpu');
    assert.deepEqual(calls, failure === 'launch' ? [accelerated,disabled] : [accelerated,'detach','close',disabled]);
  }
});

test('off goes directly to CPU and CPU startup failures remain visible', async () => {
  const {calls,chromium} = fake(gpu);
  const {graphics} = await launchRenderBrowser(chromium,options,'off');
  assert.equal(graphics.reason,'forced-off');
  assert.deepEqual(calls,[disabled]);
  await assert.rejects(launchRenderBrowser({launch:async()=>{throw Error('no Chrome')}},options,'auto'),/no Chrome/);
});
