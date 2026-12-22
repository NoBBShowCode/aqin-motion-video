  /* ---------- core helpers ---------- */
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, x) => a + (b - a) * x;
const pr = (t, a, b) => clamp((t - a) / (b - a));
const hash = n => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const noise = t => { const i = Math.floor(t), f = t - i, u = f * f * (3 - 2 * f); return lerp(hash(i), hash(i + 1), u) * 2 - 1; };
const EZ = {
  out: x => 1 - Math.pow(1 - x, 3),
  out5: x => 1 - Math.pow(1 - x, 5),
  expo: x => x >= 1 ? 1 : 1 - Math.pow(2, -10 * x),
  inout: x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2,
  in: x => x * x * x,
  back: x => { const c1 = 1.6, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); },
  // critically-damped spring feel (Apple-like)
  spring: x => x >= 1 ? 1 : 1 - Math.exp(-7 * x) * Math.cos(8.5 * x) * (1 - x * 0.2),
};
const $ = id => document.getElementById(id);
const fmt = n => Math.round(n).toLocaleString('en-US');

function mk(parent, html, x = 0, y = 0, opt = {}) {
  const d = document.createElement('div');
  d.className = 'e ' + (opt.cls || '');
  if (opt.style) d.style.cssText += opt.style;
  d.innerHTML = html; parent.appendChild(d);
  d._x = x; d._y = y; d._ax = opt.ax == null ? 0 : opt.ax; d._ay = opt.ay == null ? 0 : opt.ay;
  place(d, { o: 0 }); return d;
}
function img(parent, src, x, y, h, opt = {}) {
  return mk(parent, `<img src="assets/${src}" class="${opt.ic || 'ch'}" style="height:${h}px;display:block">`, x, y, Object.assign({ ax: .5, ay: 1 }, opt));
}
function place(e, o = {}) {
  const x = o.x == null ? e._x : o.x, y = o.y == null ? e._y : o.y;
  const s = o.s == null ? 1 : o.s, sx = (o.sx == null ? 1 : o.sx) * s, sy = (o.sy == null ? 1 : o.sy) * s;
  e.style.transform = `translate(${x.toFixed(2)}px,${y.toFixed(2)}px) translate(${-e._ax * 100}%,${-e._ay * 100}%) rotate(${(o.r || 0).toFixed(3)}deg) scale(${sx.toFixed(4)},${sy.toFixed(4)})`;
  e.style.transformOrigin = `${e._ax * 100}% ${e._ay * 100}%`;
  const op = o.o == null ? 1 : o.o;
  e.style.opacity = op.toFixed(3);
  e.style.visibility = op <= 0.002 ? 'hidden' : 'visible';
  e.style.filter = o.blur ? `blur(${o.blur.toFixed(2)}px)` : '';
}
/* entrance/exit presets */
function show(e, t, t0, opt = {}) {
  const d = opt.d || 0.55, x = pr(t, t0, t0 + d), k = opt.k || 'up';
  let o = clamp(x * 3), tx = 0, ty = 0, s = 1, r = opt.r || 0, blur = 0;
  const E = EZ.expo(x), dist = opt.dist || 50;
  if (k === 'up') { ty = (1 - E) * dist; blur = (1 - E) * 6; }
  if (k === 'down') { ty = -(1 - E) * dist; }
  if (k === 'left') { tx = -(1 - E) * (opt.dist || 160); }
  if (k === 'right') { tx = (1 - E) * (opt.dist || 160); }
  if (k === 'pop') { s = 0.6 + 0.4 * EZ.spring(x); o = clamp(x * 5); }
  if (k === 'zoom') { s = 1 + (1 - E) * 0.25; blur = (1 - E) * 14; }
  if (k === 'slam') { s = 1 + (1 - EZ.out5(x)) * 1.2; o = clamp(x * 5); blur = (1 - x) * 10; }
  if (k === 'blur') { blur = (1 - E) * 18; s = 1 + (1 - E) * .05; }
  if (k === 'mask') { o = 1; e.style.clipPath = `inset(${(1 - E) * 100}% 0 0 0)`; ty = (1 - E) * 30; }
  if (opt.out != null) {
    const y = pr(t, opt.out, opt.out + (opt.od || 0.35)), Y = EZ.in(y);
    o *= 1 - y; ty -= Y * (opt.oy || 0); tx += Y * (opt.ox || 0); s *= 1 - (opt.os || 0) * Y; blur += (opt.ob == null ? 8 : opt.ob) * Y;
  }
  place(e, { x: (opt.x == null ? e._x : opt.x) + tx, y: (opt.y == null ? e._y : opt.y) + ty, s: s * (opt.s || 1), r, o: o * (opt.o == null ? 1 : opt.o), blur, sx: opt.sx, sy: opt.sy });
  return x;
}
/* word-by-word text reveal. html segments separated by '|' ; returns element */
function words(parent, segs, x, y, cls = 'h1', opt = {}) {
  const e = mk(parent, `<div class="${cls}" style="${opt.style || ''}">${segs.map((s, i) => { const br = /<br>$/.test(s.h); const h = s.h.replace(/<br>$/, ''); return `<span class="w" style="display:inline-block;${s.st || ''}">${h}</span>${br ? '<br>' : ''}`; }).join('')}</div>`, x, y, { ax: opt.ax || 0, ay: opt.ay || 0 });
  e._w = [...e.querySelectorAll('.w')]; e._segs = segs; return e;
}
function wordsAt(e, t, opt = {}) {
  place(e, { o: opt.o == null ? 1 : opt.o, x: opt.x, y: opt.y, s: opt.s });
  e._w.forEach((w, i) => {
    const s = e._segs[i], t0 = s.t, x = pr(t, t0, t0 + (s.d || .45)), E = EZ.expo(x);
    let op = clamp(x * 3);
    let tf = `translateY(${((1 - E) * (s.k === 'slam' ? 0 : 38)).toFixed(1)}px)`;
    if (s.k === 'slam') tf += ` scale(${(1 + (1 - EZ.out5(x)) * .9).toFixed(3)})`;
    if (s.k === 'pop') tf = `scale(${(0.5 + 0.5 * EZ.spring(x)).toFixed(3)})`;
    if (opt.out != null) { const y = pr(t, opt.out + i * (opt.stag || 0.02), opt.out + i * (opt.stag || 0.02) + .3); op *= 1 - y; tf += ` translateY(${(-EZ.in(y) * 30).toFixed(1)}px)`; }
    w.style.opacity = op.toFixed(3); w.style.transform = tf;
    w.style.filter = x < 1 ? `blur(${((1 - E) * 10).toFixed(1)}px)` : '';
  });
}
/* scenes */
const SCENES = [];
class Scene {
  constructor(s, e, bg, opt = {}) {
    this.s = s; this.e = e; this.opt = opt;
    this.el = document.createElement('div'); this.el.className = 'sc'; this.el.style.background = bg; $('world').appendChild(this.el);
    if (opt.grid) { const g = document.createElement('div'); g.className = opt.grid; this.el.appendChild(g); this.gridEl = g; }
    SCENES.push(this);
  }
  update(t) { }
  cam(t) { return null; }
}
function tags(sc, left, time, dark = false) {
  const c = dark ? 'color:#5c5c5c' : sc.el.style.background.includes('36, 98, 234') ? 'color:rgba(255,255,255,.65)' : '';
  const a = mk(sc.el, `<div class="tag" style="${c}">${left}</div>`, 64, 52);
  const b = mk(sc.el, `<div class="tag tc" style="${c}">${window.PACK_BRAND_HTML || ''}&nbsp;&nbsp;<span></span></div>`, 1856, 52, { ax: 1 });
  sc._tags = [a, b];
  return (t) => { place(a, { o: pr(t, sc.s + .05, sc.s + .3) }); place(b, { o: pr(t, sc.s + .05, sc.s + .3) }); b.querySelector('span').textContent = tc(window.PACK_OUTPUT_TIME); };
}
const tc = t => { const f = Math.floor((t % 1) * CONFIG.fps), s = Math.floor(t); return `00:${String(Math.floor(s/60)).padStart(2, '0')}:${String(s%60).padStart(2, '0')}:${String(f).padStart(2, '0')}`; };
// idle bob for characters
const bob = (t, k = 0, a = 5) => Math.sin(t * 2.2 + k) * a;
const breathe = (t, k = 0) => 1 + Math.sin(t * 2.0 + k) * 0.006;
/* character "hop-swap": when pose changes, squash & pop. returns scale factors */
function hopIn(t, t0, dur = .45) { const x = pr(t, t0, t0 + dur); return { s: 0.85 + 0.15 * EZ.spring(x), o: clamp(x * 6), y: (1 - EZ.spring(x)) * 40 }; }
function shake(t, t0, dur = .4, amp = 10) { const x = pr(t, t0, t0 + dur); if (x <= 0 || x >= 1) return [0, 0]; const k = (1 - x) * amp; return [k * noise(t * 45), k * noise(t * 45 + 9)]; }
function counter(t, t0, t1, v0, v1, ease = EZ.out) { return lerp(v0, v1, ease(pr(t, t0, t1))); }

/* SFX cue list collected from scenes (read by audio synth) */
const SFX = []; window.SFX = SFX;
function S(t, type, g = 1, p = 0, x = {}) { SFX.push(Object.assign({ t: +t.toFixed(3), type, g, p }, x)); }

/* ---- video-frame helper: returns promise when all pending frame imgs loaded ---- */
const _pending = new Set();
window.imgWait = () => Promise.all([..._pending].map(im => im.complete ? 0 : new Promise(r => { im.onload = im.onerror = r; }))).then(() => _pending.clear());
function setFrame(imgEl, src) { if (imgEl._src !== src) { imgEl._src = src; imgEl.src = src; _pending.add(imgEl); } }
/* ---- talk (口播) frame mapping ----
   Preferred: talkmap.js defines TALKF (folder names) + TALKMAP[frame60] = [folderIdx, srcFrame1based]  (scripts/align_talk.py)
   Fallback:  a single pre-built sequence talk/t_00001.jpg … at CONFIG.fps (legacy EP02 style) */
const HAS_MAP = typeof TALKMAP !== 'undefined';
const TALK_N = HAS_MAP ? TALKMAP.length : (CONFIG.talkFrames || 1);
const talkSrc = t => {
  const i = clamp(Math.floor(t * CONFIG.fps + 1e-6), 0, TALK_N - 1);
  if (!HAS_MAP) return `talk/t_${String(i + 1).padStart(5, '0')}.jpg`;
  const m = TALKMAP[i]; return `talk/${TALKF[m[0]]}/f_${String(m[1]).padStart(5, '0')}.jpg`;
};
/* frame-sequence helper: dir, frame count, fps, time, start time, loop */
const seqSrc = (dir, i, n) => `sc/${dir}/f_${String(clamp(i, 1, n)).padStart(4, '0')}.jpg`;
function seqAt(dir, n, fps, t, t0, loop = true) { let i = Math.floor((t - t0) * fps + 1e-6); i = loop ? ((i % n) + n) % n : clamp(i, 0, n - 1); return seqSrc(dir, i + 1, n); }

/* ================= shared building blocks (from EP02/EP04) ================= */
function camCard(parent, w, h, label = '// on air · ' + (CONFIG.account || 'Presenter'), round = false) {
  const e = mk(parent, `<div class="cam${round ? ' round' : ''}" style="width:${w}px;height:${h}px"><img>${round ? '' : `<div class="lab"><span style="color:#6d9bff">●</span> ${label}</div>`}</div>`, 0, 0, { ax: .5, ay: .5 });
  e._img = e.querySelector('img'); return e;
}
function faceAt(t) {
  const fallback = { cx: .5, cy: .42, h: .28 };
  if (typeof FACE === 'undefined' || !HAS_MAP || !TALK_N) return fallback;
  const m = TALKMAP[clamp(Math.floor(t * CONFIG.fps + 1e-6), 0, TALK_N - 1)];
  const F = m && FACE[TALKF[m[0]]];
  if (!F || !Array.isArray(F.f) || !F.f.length ||
      !['cx', 'cy', 'h'].every(k => Array.isArray(F[k]) && F[k].length === F.f.length)) return fallback;
  let lo = 0, hi = F.f.length - 1;
  while (hi - lo > 1) { const md = (lo + hi) >> 1; if (F.f[md] <= m[1]) lo = md; else hi = md; }
  const a = F.f[lo], b = F.f[hi], x = b > a ? clamp((m[1] - a) / (b - a)) : 0;
  const value = { cx: lerp(F.cx[lo], F.cx[hi], x), cy: lerp(F.cy[lo], F.cy[hi], x), h: lerp(F.h[lo], F.h[hi], x) };
  return Object.values(value).every(Number.isFinite) && value.h > 0 ? value : fallback;
}
function camAt(e, t, o) {
  setFrame(e._img, talkSrc(t)); place(e, o);
  const round = e.firstChild.classList.contains('round');
  const sm = e._sm != null ? e._sm : (e._sm = 0);          // S5 small-card mode is set by caller via e._sm (0..1)
  const k = round ? 1 : sm;
  if (k > 0) {
    const f = faceAt(t), W = e.firstChild.offsetWidth, H = e.firstChild.offsetHeight;
    // image is object-fit:cover of a 720x1280 frame; zoom so the face height ≈ 58% of the box, then centre on the face
    const cover = Math.max(W / 720, H / 1280), want = (H * .44) / (f.h * 1280 * cover);
    const z = lerp(1, clamp(want, 1, 2.6), k);
    const iw = 720 * cover * z, ih = 1280 * cover * z;
    const ox = clamp(W / 2 - f.cx * iw, W - iw, 0), oy = clamp(H * .56 - f.cy * ih, H - ih, 0);
    e._img.style.cssText = `position:absolute;left:${ox.toFixed(1)}px;top:${oy.toFixed(1)}px;width:${iw.toFixed(1)}px;height:${ih.toFixed(1)}px;max-width:none;object-fit:fill`;
  } else if (e._img.style.position) e._img.style.cssText = '';
}
function vtile(parent, w, h, r = 16, extra = '') {
  const e = mk(parent, `<div class="vt" style="width:${w}px;height:${h}px;border-radius:${r}px;${extra}"><img></div>`, 0, 0, { ax: .5, ay: .5 });
  e._img = e.querySelector('img'); return e;
}
function macWin(parent, w, h, title) {
  const e = mk(parent, `<div class="macwin" style="width:${w}px"><div class="tb"><i style="background:#ff5f57"></i><i style="background:#febc2e"></i><i style="background:#28c840"></i><span style="margin-left:14px;display:flex;align-items:center;gap:10px">${title}</span></div><div class="body" style="height:${h}px"><img></div></div>`, 0, 0, { ax: .5, ay: .5 });
  e._img = e.querySelector('.body img'); return e;
}
function buildWall(parent, COLS = 27, TW = 128, TH = 72, GP = 6) {
  if (typeof WALL === 'undefined' || !Array.isArray(WALL) || !WALL.length) throw Error('Video wall needs prepared wall.js / sc/wall assets; omit this scene when no wall media is supplied');
  const N = WALL.length, ROWS = Math.ceil(N / COLS);
  const W = COLS * (TW + GP) - GP, H = ROWS * (TH + GP) - GP;
  const e = mk(parent, `<div style="position:relative;width:${W}px;height:${H}px"></div>`, 960, 540, { ax: .5, ay: .5 });
  const cells = [];
  for (let i = 0; i < N; i++) {
    const d = document.createElement('div');
    d.style.cssText = `position:absolute;left:${(i % COLS) * (TW + GP)}px;top:${Math.floor(i / COLS) * (TH + GP)}px;width:${TW}px;height:${TH}px;border-radius:5px;background-image:url(data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxOTIwIiBoZWlnaHQ9IjEwODAiPjxyZWN0IHdpZHRoPSIxOTIwIiBoZWlnaHQ9IjEwODAiIGZpbGw9IiMxNjIxMzQiLz48cmVjdCB4PSI2MCIgeT0iNjAiIHdpZHRoPSIxODAwIiBoZWlnaHQ9Ijc1IiByeD0iMTIiIGZpbGw9IiMyNTM3NTEiLz48Y2lyY2xlIGN4PSIxMDAiIGN5PSI5OCIgcj0iMTIiIGZpbGw9IiM2ZDliZmYiLz48dGV4dCB4PSIxNDUiIHk9IjExMiIgZm9udC1mYW1pbHk9InNhbnMtc2VyaWYiIGZpbGw9IiNkZWU3ZjQiIGZvbnQtc2l6ZT0iMzgiPkxBWU9VVCBERU1PIC8gUExBQ0VIT0xERVIgTUVESUE8L3RleHQ+PHJlY3QgeD0iNjAiIHk9IjE4MCIgd2lkdGg9IjM0MCIgaGVpZ2h0PSI4MzAiIHJ4PSIxOCIgZmlsbD0iIzIxMzA0OSIvPjxyZWN0IHg9IjQ1NSIgeT0iMTgwIiB3aWR0aD0iMTQwNSIgaGVpZ2h0PSI1NTAiIHJ4PSIyMCIgZmlsbD0iIzM0NDk2MyIvPjxyZWN0IHg9IjQ5NSIgeT0iMjMwIiB3aWR0aD0iODQ1IiBoZWlnaHQ9IjUyIiByeD0iMTIiIGZpbGw9IiM4N2FlY2YiLz48cmVjdCB4PSI0OTUiIHk9IjMzMCIgd2lkdGg9IjEwMDAiIGhlaWdodD0iMjgiIHJ4PSI4IiBmaWxsPSIjNTU3Njk5Ii8+PHJlY3QgeD0iNDk1IiB5PSIzOTUiIHdpZHRoPSI3NjAiIGhlaWdodD0iMjgiIHJ4PSI4IiBmaWxsPSIjNTU3Njk5Ii8+PHJlY3QgeD0iNDk1IiB5PSI1NzAiIHdpZHRoPSIyODAiIGhlaWdodD0iNjUiIHJ4PSIxMiIgZmlsbD0iIzU0NzViMCIvPjxyZWN0IHg9IjQ1NSIgeT0iNzg1IiB3aWR0aD0iNjY1IiBoZWlnaHQ9IjIyNSIgcng9IjE2IiBmaWxsPSIjMjEzMDQ5Ii8+PHJlY3QgeD0iMTE3MCIgeT0iNzg1IiB3aWR0aD0iNjkwIiBoZWlnaHQ9IjIyNSIgcng9IjE2IiBmaWxsPSIjMjEzMDQ5Ii8+PC9zdmc+);background-size:${TW * 4}px ${TH * 4}px;background-color:#111`;
    e.firstChild.appendChild(d); cells.push(d);
  }
  e._cells = cells; e._cols = COLS; e._rows = ROWS; e._tw = TW; e._th = TH; return e;
}
function wallTick(w, t, t0, rate = 8) {       // animate sprite frames + ripple-in from the centre
  const fi = Math.floor(t * rate);
  w._cells.forEach((c, i) => {
    const k = (fi + i * 5) % 16;
    c.style.backgroundPosition = `${-(k % 4) * w._tw}px ${-Math.floor(k / 4) * w._th}px`;
    const d = Math.hypot((i % w._cols) - w._cols / 2, Math.floor(i / w._cols) - w._rows / 2) / 16;
    c.style.opacity = clamp((t - t0 - d * .5) * 5);
  });
}
function race(parent, dark = true) {   // thin race progress line at the bottom
  const c = dark ? 'rgba(255,255,255,.14)' : 'rgba(10,10,10,.10)';
  const e = mk(parent, `<div style="width:1628px;height:2px;background:${c};position:relative">
     ${(CONFIG.race.labels).map((n, i) => `<div style="position:absolute;left:${i / (CONFIG.race.labels.length - 1) * 100}%;top:-5px;width:2px;height:12px;background:${c}"></div>`).join('')}
     <div class="rp" style="position:absolute;left:0;top:-7px;width:16px;height:16px;border-radius:50%;background:var(--blue);box-shadow:0 0 18px rgba(36,98,234,.9);transform:translateX(-50%)"></div></div>`, 146, 1058);
  e._p = e.querySelector('.rp'); return e;
}
const RACE_K = CONFIG.race.keys;
function raceAt(e, t, o = 1) { t=window.PACK_OUTPUT_TIME;
  const NS = RACE_K.length - 2; let i = 0; while (i < NS && t >= RACE_K[i + 1]) i++;
  const p = i + clamp((t - RACE_K[i]) / (RACE_K[i + 1] - RACE_K[i]));
  e._p.style.left = Math.min(100, p / NS * 100) + '%'; place(e, { o });
}



  const assignFrame=setFrame;
  setFrame=(img,path)=>{
    img.dataset.binding=/talk|presenter|face/.test(path)?'voice':'screen';
    assignFrame(img,media(path));
  };
  /* Presenter geometry only. No playback-history filter and no clock retiming. */
(function (global) {
  'use strict';
  const clamp = x => Math.max(0, Math.min(1, x));
  const fields = ['x', 'y', 'w', 'h', 'r', 'o', 's', 'z', 'rx', 'ry', 'rz'];
  function compile(keys, options = {}) {
    if (!Array.isArray(keys) || !keys.length) throw Error('Presenter motion needs keys');
    const segments = [], minimum = options.minimum ?? .75;
    const speed = options.speed ?? 1100, scaleSpeed = options.scaleSpeed ?? 1.8;
    const pose = value => Object.fromEntries(fields.map(k => [k, value[k] ?? (['o','s','z'].includes(k) ? 1 : 0)]));
    const sorted = keys.map(k => ({t:k.t, d:k.d, L:pose(k.L)}));
    if (sorted.some((k,i) => !Number.isFinite(k.t) || !Number.isFinite(k.d) || k.d < 0 ||
        (i && k.t <= sorted[i-1].t) || Object.values(k.L).some(v => !Number.isFinite(v))))
      throw Error('Presenter keys must be finite, ordered and unique');
    function sample(segment, t, derivative = 0) {
      const u = clamp((t-segment.t)/segment.d), out = {};
      for (const k of fields) {
        const c = segment.coefficients[k];
        out[k] = derivative === 0 ? c.reduce((v,a,i)=>v+a*u**i,0) :
          derivative === 1 ? c.reduce((v,a,i)=>v+(i ? i*a*u**(i-1) : 0),0)/segment.d :
          c.reduce((v,a,i)=>v+(i>1 ? i*(i-1)*a*u**(i-2) : 0),0)/segment.d**2;
        if (derivative && t >= segment.t+segment.d) out[k]=0;
      }
      return out;
    }
    let previous = sorted[0].L;
    for (let i=1; i<sorted.length; i++) {
      const key=sorted[i], last=segments.at(-1);
      const from=last ? sample(last,key.t) : previous;
      const velocity=last ? sample(last,key.t,1) : pose({});
      const acceleration=last ? sample(last,key.t,2) : pose({});
      if (!last) for(const k of fields) velocity[k]=acceleration[k]=0;
      const distance=Math.hypot(key.L.x-from.x,key.L.y-from.y);
      const scale=Math.max(...['w','h'].map(k=>Math.abs(Math.log(Math.max(1,key.L[k])/Math.max(1,from[k])))));
      const d=Math.max(key.d,minimum,1.875*distance/speed,1.875*scale/scaleSpeed), coefficients={};
      for(const k of fields) {
        const a=from[k], b=velocity[k]*d, c=acceleration[k]*d*d/2, delta=key.L[k]-a;
        coefficients[k]=[a,b,c,10*delta-6*b-3*c,-15*delta+8*b+3*c,6*delta-3*b-c];
      }
      segments.push({t:key.t,d,coefficients}); previous=key.L;
    }
    return {at(t) {
      if (!Number.isFinite(t)) throw Error('Presenter time must be finite');
      let segment=null; for(const s of segments) if(t>=s.t) segment=s; else break;
      const out=segment ? sample(segment,t) : {...sorted[0].L};
      out.w=Math.max(2,out.w);out.h=Math.max(2,out.h);out.o=clamp(out.o);
      return out;
    }, segments:segments.map(({t,d})=>({t,d}))};
  }
  const cache=new WeakMap();
  function at(keys,t,options) {
    let value=cache.get(keys); if(!value || value.length!==keys.length) {
      value={length:keys.length,curve:compile(keys,options)};cache.set(keys,value);
    }
    return value.curve.at(t);
  }
  function small(root,body,x,y,size,face,carrier=body) {
    const stage=document.getElementById('stage'); if(!stage || !body) return;
    // The source decides visibility and frame identity. The portrait card has
    // one resting anchor and crop, even when source cards differ in proportion.
    carrier.style.transform=carrier.style.transform.replace(/(?:perspective|rotateX|rotateY|rotateZ|rotate)\([^)]*\)/g,'');
    body.style.width='300px';body.style.height='300px';body.style.borderRadius='50%';
    body.style.overflow='hidden';
    const im=body.querySelector('img'),f=face || {cx:.5,cy:.42,h:.28};
    if(im) {
      const sw=im.naturalWidth||720,sh=im.naturalHeight||1280;
      const cover=Math.max(300/sw,300/sh),zoom=Math.max(1,Math.min(2.6,132/(Math.max(.01,f.h)*sh*cover)));
      const iw=sw*cover*zoom,ih=sh*cover*zoom;
      Object.assign(im.style,{position:'absolute',width:iw+'px',height:ih+'px',left:Math.max(300-iw,Math.min(0,150-f.cx*iw))+'px',top:Math.max(300-ih,Math.min(0,168-f.cy*ih))+'px',objectFit:'fill',maxWidth:'none'});
    }
    const label=body.querySelector('.lab,.tlab');if(label)label.style.opacity='0';
    fit(root,body,{x,y,w:size,h:size});
  }
  function fit(root,body,pose){
    const stage=document.getElementById('stage'),sr=stage.getBoundingClientRect(),targetW=pose.w*sr.width/1080,targetH=pose.h*sr.height/1920;
    let rect=body.getBoundingClientRect();if(rect.width<.001||rect.height<.001)return;
    let base=root.style.transform;
    root.style.transformOrigin='0 0';
    const center=()=>{const r=body.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2];};
    // Measure the actual projected plane, including private 3D ancestors.
    // This bounded solve is repeated from the authored pose every frame; it
    // neither integrates a prior frame nor delays the narrator's image.
    for(let pass=0;pass<3;pass++) {
      rect=body.getBoundingClientRect();if(rect.width<.001||rect.height<.001)break;
      base=root.style.transform+' scale('+targetW/rect.width+','+targetH/rect.height+')';
      root.style.transform=base;
      for(let correction=0;correction<3;correction++) {
        const a=center(),dx=sr.left+pose.x*sr.width/1080-a[0],dy=sr.top+pose.y*sr.height/1920-a[1];
        if(Math.abs(dx)+Math.abs(dy)<.01)break;
        root.style.transform='translate(1px,0) '+base;const px=center();
        root.style.transform='translate(0,1px) '+base;const py=center();
        const ax=px[0]-a[0],ay=px[1]-a[1],bx=py[0]-a[0],by=py[1]-a[1],det=ax*by-ay*bx;
        if(Math.abs(det)<1e-9){root.style.transform=base;break;}
        base='translate('+((by*dx-bx*dy)/det)+'px,'+((-ay*dx+ax*dy)/det)+'px) '+base;
        root.style.transform=base;
      }
    }
  }
  const seamWrappers=new Map();
  function wrapper(carrier){let root=seamWrappers.get(carrier);if(!root){root=document.createElement('div');root.style.cssText='position:absolute;inset:0;transform-origin:0 0';root.className='presenter-seam-wrapper';carrier.parentNode.insertBefore(root,carrier);root.appendChild(carrier);seamWrappers.set(carrier,root);}return root;}
  function resetSeams(){for(const root of seamWrappers.values())root.style.transform='';}
  function rect(body){const stage=document.getElementById('stage').getBoundingClientRect(),r=body.getBoundingClientRect();return{x:(r.x+r.width/2-stage.x)*1080/stage.width,y:(r.y+r.height/2-stage.y)*1920/stage.height,w:r.width*1080/stage.width,h:r.height*1920/stage.height,r:parseFloat(getComputedStyle(body).borderRadius)||0};}
  function seam(carrier,body,from,elapsed,face){
    const root=wrapper(carrier);if(!from||elapsed>=1.2||elapsed<0||!body.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))return;
    const current=rect(body),u=clamp(elapsed/1.2),e=u*u*u*(u*(u*6-15)+10),pose={};
    for(const k of ['x','y','w','h','r'])pose[k]=from[k]+(current[k]-from[k])*e;
    body.style.width=pose.w+'px';body.style.height=pose.h+'px';body.style.borderRadius=Math.max(0,Math.min(pose.r,pose.w/2))+'px';
    const im=body.querySelector('img'),f=face||{cx:.5,cy:.42,h:.28};
    if(im){const sw=im.naturalWidth||720,sh=im.naturalHeight||1280,cover=Math.max(pose.w/sw,pose.h/sh),k=clamp((1.5-pose.h/pose.w)/.55),zoom=1+(Math.max(1,Math.min(2.6,pose.h*.44/(Math.max(.01,f.h)*sh*cover)))-1)*k,iw=sw*cover*zoom,ih=sh*cover*zoom;Object.assign(im.style,{position:'absolute',width:iw+'px',height:ih+'px',left:Math.max(pose.w-iw,Math.min(0,pose.w/2-f.cx*iw))+'px',top:Math.max(pose.h-ih,Math.min(0,pose.h*.54-f.cy*ih))+'px',objectFit:'fill',maxWidth:'none'});}
    fit(root,body,pose);
  }

  global.ADU_PRESENTER={version:'1.0.0',compile,at,small,wrapper,resetSeams,rect,seam};
})(typeof window === 'undefined' ? globalThis : window);

// Measure actual content with loaded fonts, keeping every word and a readable
// floor. Do not shrink the presenter/Canvas/world to accommodate text.
window.VIBRANT_FIT=(host,id)=>{
const root=host.querySelector('[data-vibrant-node=front] .sc');
const n=[...root.children].filter(e=>e.classList.contains('e'));
const fit=(e,width,min)=>{
 if(!e)return;const style=getComputedStyle(e);if(!e.dataset.vibrantBase)e.dataset.vibrantBase=style.fontSize;
 e.style.fontSize=e.dataset.vibrantBase;e.style.width='max-content';
 let size=parseFloat(e.dataset.vibrantBase);
 if(getComputedStyle(e).display==='inline')e.style.display='inline-block';
 while(e.scrollWidth>width+1&&size>min){size=Math.max(min,size-1);e.style.fontSize=size+'px';}
 if(e.scrollWidth>width+1)throw Error('Text does not fit '+id+' above '+min+'px; shorten or change group');
};
if(id==='answer-to-question'){fit(n[0].firstChild,900,80);fit(n[1].querySelector('.ht'),800,44);}
if(id==='steps-to-uniformity'){
 const lab=n[0].firstChild;fit(lab,900,18);for(const e of n.slice(1,5))fit(e.firstChild,420,28);
 fit(n[5].firstChild,700,48);fit(n[6].firstChild,940,90);fit(n[7].firstChild,880,32);
}
if(id==='echo-focus'){for(const e of n[0].firstChild.children)fit(e,960,110);fit(n[1].firstChild,920,36);}
if(id==='cost-to-verdict'){
 fit(n[0].firstChild,700,18);for(const e of n.slice(1,4)){fit(e.firstChild.children[0],250,18);fit(e.firstChild.children[1],250,26);}
 fit(n[4].firstChild,940,130);fit(n[5].querySelector('.ht'),900,44);const row=n[6].firstChild.firstChild;
 fit(row.firstChild,690,18);
}
const lines=(e,height,min)=>{
 if(!e.dataset.vibrantBase)e.dataset.vibrantBase=getComputedStyle(e).fontSize;
 let size=parseFloat(e.dataset.vibrantBase);e.style.fontSize=size+'px';
 while((e.scrollHeight>height+1||e.scrollWidth>e.clientWidth+1)&&size>min){size=Math.max(min,size-1);e.style.fontSize=size+'px';}
 if(e.scrollHeight>height+1||e.scrollWidth>e.clientWidth+1)throw Error('Paragraph does not fit '+id+' at '+min+'px; reduce copy or choose another scene');
};
if(id==='basic-keyword'){for(const e of n[0].firstChild.children)fit(e,740,72);lines(n[1].firstChild,220,32);}
if(id==='basic-points'){fit(n[0].querySelector('.ht'),900,44);for(const e of n.slice(1,3))lines(e.querySelector('span'),170,30);}
if(id==='basic-summary'){lines(n[0].firstChild,270,48);lines(n[1].firstChild,310,32);}
};

  const ADU_PRESENTER=window.ADU_PRESENTER;
