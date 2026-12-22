import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

// Keep the same per-host scope and fallbacks as aqin2/render_defaults.py.
export function localRenderDefaults() {
  const base = process.env.LOCALAPPDATA || path.join(os.homedir(), '.config');
  const file = path.join(base, 'Aqin', 'render-defaults.json');
  let data;
  try {
    data = JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
  } catch (error) {
    if (error.code === 'ENOENT') return {};
    throw error;
  }
  if (data?.schema !== 'aqin-render-defaults/1') throw Error('Invalid render preferences in '+file);
  if (data.hostname !== os.hostname()) return {};
  if (('gpu' in data && !['off','auto'].includes(data.gpu)) ||
      ('encoder' in data && !['auto','cpu'].includes(data.encoder)) ||
      ('incremental' in data && !['auto','off'].includes(data.incremental)) ||
      ('signature' in data && typeof data.signature !== 'boolean'))
    throw Error('Invalid render preferences in '+file);
  return data;
}

// Decide on the browser that will actually render. A physical adapter in the
// device list does not imply that this Chrome session can use it.
const software = /swiftshader|llvmpipe|softpipe|lavapipe|software (?:rasterizer|renderer|adapter)|basic (?:render|display)|\bwarp\b|microsoft remote display|gdi generic/i;
const enabled = value => ['enabled', 'enabled_on', 'enabled_force'].includes(value);

export function graphicsStatus(gpu) {
  const renderer = gpu?.auxAttributes?.glRenderer?.trim() || '';
  const features = gpu?.featureStatus;
  const canvas = features?.['2d_canvas'];
  const compositing = features?.gpu_compositing;
  if (!renderer || software.test(renderer) || gpu?.auxAttributes?.softwareRendering === true)
    return {mode:'cpu', reason:'software-or-unknown', renderer};
  if (!enabled(canvas) || !enabled(compositing))
    return {mode:'cpu', reason:'acceleration-unavailable', renderer, canvas, compositing};
  return {mode:'gpu', renderer, canvas, compositing};
}

async function probe(browser) {
  let timer;
  try {
    const info = async () => {
      const session = await browser.newBrowserCDPSession();
      try {
        const {gpu} = await session.send('SystemInfo.getInfo');
        return graphicsStatus(gpu);
      } finally {
        await session.detach();
      }
    };
    return await Promise.race([info(), new Promise((_, reject) => {
      timer = setTimeout(() => reject(Error('GPU probe timeout')), 5000);
    })]);
  } finally {
    clearTimeout(timer);
  }
}

export async function launchRenderBrowser(chromium, options, mode = process.env.AQIN_GPU || localRenderDefaults().gpu || 'auto') {
  if (!['auto','off'].includes(mode)) throw Error('AQIN_GPU must be auto or off');
  const start = (...flags) => chromium.launch({...options, args:[...(options.args ?? []), ...flags]});
  let graphics = {mode:'cpu', reason:'forced-off'};
  if (mode === 'auto') {
    let browser;
    try {
      // Respect Chrome's compatibility blocklist and keep the successful session.
      browser = await start('--enable-gpu');
      graphics = await probe(browser);
      if (graphics.mode === 'gpu') return {browser, graphics};
    } catch {
      graphics = {mode:'cpu', reason:browser ? 'probe-failed' : 'gpu-launch-failed'};
    }
    if (browser) await browser.close().catch(() => {});
  }
  const browser = await start('--disable-gpu','--disable-accelerated-2d-canvas');
  return {browser, graphics};
}
