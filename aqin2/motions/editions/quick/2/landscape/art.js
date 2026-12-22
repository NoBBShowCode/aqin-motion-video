const recipes={};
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
  const b = mk(sc.el, `<div class="tag tc" style="${c}"><b class="brand" style="font-weight:inherit"></b>&nbsp;&nbsp;<span></span></div>`, 1856, 52, { ax: 1 });
  b.style.display='none';
  sc._tags = [a, b];
  return (t) => { place(a, { o: pr(t, sc.s + .05, sc.s + .3) }); place(b, { o: pr(t, sc.s + .05, sc.s + .3) }); b.querySelector('span').textContent = tc(t); };
}
const tc = t => { const fps = CONFIG.fps || 60, frame = Math.floor(t * fps + 1e-6), sec = Math.floor(frame / fps); return [Math.floor(sec / 3600), Math.floor(sec / 60) % 60, sec % 60, frame % fps].map(n => String(n).padStart(2, '0')).join(':'); };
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
function setFrame(imgEl, src) { if (imgEl._src !== src) { imgEl._src = src; imgEl.src = media(src); _pending.add(imgEl); } }
/* ---- talk (口播) frame mapping ----
   Preferred: talkmap.js defines TALKF (folder names) + TALKMAP[frame60] = [folderIdx, srcFrame1based]  (scripts/align_talk.py)
   Fallback:  a single pre-built sequence talk/t_00001.jpg … at CONFIG.fps (legacy single-sequence layout) */
const HAS_MAP = typeof TALKMAP !== 'undefined' && Array.isArray(TALKMAP) && TALKMAP.length > 0;
const TALK_N = HAS_MAP ? TALKMAP.length : (CONFIG.talkFrames || 0);
const talkSrc = t => {
  if (!TALK_N) {
    if (CONFIG.demo === true) return 'assets/demo-presenter.svg';
    throw Error('No talk frames: prepare talkmap.js + talk/ or set talkFrames for a legacy sequence. Use demo:true only for an explicitly labeled preview.');
  }
  const i = clamp(Math.floor(t * CONFIG.fps + 1e-6), 0, TALK_N - 1);
  if (!HAS_MAP) return `talk/t_${String(i + 1).padStart(5, '0')}.jpg`;
  const m = TALKMAP[i]; return `talk/${TALKF[m[0]]}/f_${String(m[1]).padStart(5, '0')}.jpg`;
};
/* frame-sequence helper: dir, frame count, fps, time, start time, loop */
const seqSrc = (dir, i, n) => `sc/${dir}/f_${String(clamp(i, 1, n)).padStart(4, '0')}.jpg`;
function seqAt(dir, n, fps, t, t0, loop = true) { let i = Math.floor((t - t0) * fps + 1e-6); i = loop ? ((i % n) + n) % n : clamp(i, 0, n - 1); return seqSrc(dir, i + 1, n); }

/* ================= shared layout and motion building blocks ================= */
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
    d.style.cssText = `position:absolute;left:${(i % COLS) * (TW + GP)}px;top:${Math.floor(i / COLS) * (TH + GP)}px;width:${TW}px;height:${TH}px;border-radius:5px;background-image:url(sc/wall/${String(i).padStart(3, '0')}.jpg);background-size:${TW * 4}px ${TH * 4}px;background-color:#111`;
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
function raceAt(e, t, o = 1) {
  const NS = RACE_K.length - 2; let i = 0; while (i < NS && t >= RACE_K[i + 1]) i++;
  const p = i + clamp((t - RACE_K[i]) / (RACE_K[i + 1] - RACE_K[i]));
  e._p.style.left = Math.min(100, p / NS * 100) + '%'; place(e, { o });
}


(() => {
  const A = s => String(s).replace(/\*(.+?)\*/g, '<span style="color:var(--blue2)">$1</span>');
  const AL = s => String(s).replace(/\*(.+?)\*/g, '<span style="color:var(--blue)">$1</span>');
  const BG = { paper: 'var(--paper)', ink: '#0A0A0A', blue: 'var(--blue)' };
  const GRID = { paper: 'grid', ink: 'gridD', blue: 'gridB' };
  const FONT = "-apple-system,'SF Pro Display','PingFang SC',sans-serif";

  function base(o, def) {
    const theme = o.bg || def.bg;
    const sc = new Scene(o.t0, o.t1, BG[theme], { grid: GRID[theme], trans: o.trans === undefined ? def.trans : o.trans, tc: BG[theme] === 'var(--blue)' ? '#2462EA' : BG[theme] });
    const tag = tags(sc, o.tag || def.tag || '', '', theme === 'ink');
    const hasRace = CONFIG.race && CONFIG.race.keys && CONFIG.race.keys.length > 2 && o.race !== false;
    const R = hasRace ? race(sc.el, theme !== 'paper') : null;
    const camMode = o.cam || def.cam || 'corner';
    let cam = null;
    if (camMode === 'right') cam = camCard(sc.el, 470, 836);
    if (camMode === 'corner') cam = camCard(sc.el, 250, 250, '', true);
    const tick = t => {
      tag(t); if (R) raceAt(R, t);
      if (camMode === 'right') camAt(cam, t, { x: 1570, y: 510, s: .9 * (.94 + .06 * EZ.spring(pr(t, o.t0, o.t0 + .45))) });
      if (camMode === 'corner') camAt(cam, t, { x: 1745, y: 180, s: .75 * (.8 + .2 * EZ.spring(pr(t, o.t0, o.t0 + .5))), o: EZ.out(pr(t, o.t0, o.t0 + .3)) });
    };
    if (def.whoosh !== false && o.t0 > 0) S(o.t0, 'whoosh', .5);
    return { sc, tick, theme, textX: camMode === 'right' ? 690 : 960, out: o.t1 - .35 };
  }

  /* 01 开场大标题：第一句砸入 + 闪屏 + 震动，右侧口播卡（第一帧就有人） */
  recipes.hero = o => {
    const b = base(o, { bg: 'paper', tag: '// 01 — 开场', cam: 'right', trans: null, whoosh: false });
    const n = o.lines.length, gap = n > 1 ? 230 : 0;
    const L = o.lines.map(([s], i) => mk(b.sc.el, `<div style="font:800 ${i === n - 1 ? 190 : 150}px ${FONT};letter-spacing:-6px;line-height:1">${AL(s)}</div>`, b.textX, 540 - gap * (n - 1) / 2 + i * gap, { ax: .5, ay: .5 }));
    const sub = o.sub ? mk(b.sc.el, `<div class="tag" style="font-size:26px">${o.sub}</div>`, b.textX, 900, { ax: .5 }) : null;
    b.sc.update = t => {
      b.tick(t);
      L.forEach((e, i) => { const at = o.lines[i][1], p = pr(t, at, at + .28), q = 1 - EZ.out5(p); place(e, { s: 1 + (1 + i * .3) * q, o: clamp(p * 4), blur: q * 15 }); });
      if (sub) show(sub, t, o.lines[n - 1][1] + .6, { k: 'up' });
    };
    b.sc.cam = t => { let sx = 0, sy = 0; o.lines.forEach(([, at]) => { const [a, c] = shake(t, at, .3, 16); sx += a; sy += c; }); return { x: 960, y: 540, sx, sy }; };
    o.lines.forEach(([, at], i) => S(at, 'hit', .85 + i * .1));
  };

  /* 02 论点：逐词大字 + 依次滑入的要点卡 */
  recipes.point = o => {
    const b = base(o, { bg: 'ink', tag: '// 02 — 论点', trans: 'flash' });
    const dark = b.theme !== 'paper';
    const h = words(b.sc.el, o.words.map(([s, at, k]) => ({ h: A(s), t: at, k })), 146, 230, 'h1', { style: dark ? 'color:#fff' : '' });
    const W = Math.min(520, (1628 - 30 * ((o.cards || []).length - 1)) / Math.max(1, (o.cards || []).length));
    const cards = (o.cards || []).map(([s], i) => mk(b.sc.el, `<div class="${dark ? 'dcard' : 'card'}" style="width:${W}px;height:170px"><div class="lb">// 0${i + 1}</div><div style="position:absolute;left:28px;top:72px;font:600 46px ${FONT}">${AL(s)}</div></div>`, 146 + i * (W + 30), 600));
    b.sc.update = t => { b.tick(t); wordsAt(h, t, { out: b.out }); cards.forEach((c, i) => show(c, t, o.cards[i][1], { k: 'right', out: b.out })); };
    o.words.forEach(([, at, k]) => k === 'slam' && S(at, 'hit', .8));
    (o.cards || []).forEach(([, at], i) => S(at, 'card', .5, -.4 + i * .4));
  };

  /* 03 数字滚动：大数字 + 单位 + 说明 + 进度条填满 */
  recipes.number = o => {
    const b = base(o, { bg: 'blue', tag: '// 03 — 数据', trans: 'wipe' });
    const fg = b.theme === 'paper' ? 'var(--ink)' : '#fff';
    const lab = mk(b.sc.el, `<div style="font:600 56px ${FONT};color:${fg};opacity:.85">${o.label || ''}</div>`, 146, 250);
    const num = mk(b.sc.el, `<div class="mono" style="font-size:230px;font-weight:700;color:${fg};letter-spacing:-8px"><span>0</span><span style="font-size:90px;letter-spacing:0;margin-left:18px">${o.unit || ''}</span></div>`, 140, 330);
    const bar = mk(b.sc.el, `<div style="width:1200px;height:14px;border-radius:7px;background:rgba(255,255,255,.2);overflow:hidden"><div style="height:100%;width:100%;background:${b.theme === 'blue' ? '#fff' : 'var(--blue)'};transform-origin:0 50%"></div></div>`, 146, 640);
    const sub = o.sub ? mk(b.sc.el, `<div style="font:500 40px ${FONT};color:${fg};opacity:.75">${A(o.sub)}</div>`, 146, 700) : null;
    const d = o.dur || 1.6, at = o.at;
    b.sc.update = t => {
      b.tick(t); show(lab, t, at - .3, { k: 'up', out: b.out }); show(num, t, at, { k: 'up', out: b.out }); show(bar, t, at, { k: 'up', out: b.out });
      num.firstChild.firstChild.textContent = (o.fmt || fmt)(counter(t, at, at + d, o.from || 0, o.value));
      bar.firstChild.firstChild.style.transform = `scaleX(${EZ.out(pr(t, at, at + d)) * (o.fill == null ? 1 : o.fill)})`;
      if (sub) show(sub, t, at + d, { k: 'up', out: b.out });
    };
    S(at, 'counter', .4, 0, { d }); S(at + d, 'ding', .6);
  };

  /* 04 对比：左边旧做法被划掉 + 盖章，右边新做法亮起 */
  recipes.compare = o => {
    const b = base(o, { bg: 'paper', tag: '// 04 — 对比', cam: 'none', trans: 'circle' });
    const col = (side, blue) => mk(b.sc.el, `<div class="card" style="width:760px;height:600px;${blue ? 'background:var(--blue);color:#fff;border:none' : ''}"><div class="lb" style="${blue ? 'color:rgba(255,255,255,.7)' : ''}">// ${blue ? 'after' : 'before'}</div><div style="position:absolute;left:44px;top:80px;font:700 70px ${FONT}">${side.title}</div>${side.items.map((s, i) => `<div style="position:absolute;left:44px;top:${210 + i * 90}px;font:500 42px ${FONT};opacity:${blue ? 1 : .6}">${blue ? '→ ' : '· '}${s}</div>`).join('')}</div>`, 0, 0, { ax: .5, ay: .5 });
    const L = col(o.left, false), Rt = col(o.right, true);
    L._x = 530; L._y = 560; Rt._x = 1390; Rt._y = 560;
    const strike = mk(b.sc.el, `<div style="width:700px;height:10px;background:#E5484D;border-radius:5px"></div>`, 180, 560, { ay: .5 });
    const stamp = o.stamp ? mk(b.sc.el, `<div style="border:8px solid #E5484D;color:#E5484D;border-radius:18px;padding:6px 34px;font:800 96px ${FONT}">${o.stamp}</div>`, 530, 560, { ax: .5, ay: .5 }) : null;
    const [la, ra, sa] = [o.leftAt, o.rightAt, o.strikeAt];
    b.sc.update = t => {
      b.tick(t);
      show(L, t, la, { k: 'left', out: b.out }); show(Rt, t, ra, { k: 'right', out: b.out, s: 1 + .03 * EZ.spring(pr(t, ra, ra + .6)) });
      const p = EZ.out5(pr(t, sa, sa + .25)); place(strike, { sx: p, o: p > 0 ? 1 - pr(t, b.out, b.out + .3) : 0, r: -8 });
      if (stamp) show(stamp, t, sa + .35, { k: 'slam', r: -12, out: b.out });
    };
    b.sc.cam = t => { const [sx, sy] = shake(t, sa + .35, .3, 12); return { x: 960, y: 540, sx, sy }; };
    S(la, 'card', .5, -.5); S(ra, 'card', .6, .5); S(sa, 'slash', .7); if (stamp) S(sa + .35, 'stamp', .9);
  };

  /* 05 步骤：横向时间线逐段点亮（知识讲解、教程） */
  recipes.steps = o => {
    const b = base(o, { bg: 'paper', tag: '// 05 — 步骤', trans: 'wipe' });
    const dark = b.theme !== 'paper', n = o.steps.length, X0 = 200, X1 = 1720, gx = (X1 - X0) / Math.max(1, n - 1);
    const title = mk(b.sc.el, `<div class="h2" style="${dark ? 'color:#fff' : ''}">${AL(o.title || '')}</div>`, 146, 200);
    const line = mk(b.sc.el, `<div style="width:${X1 - X0}px;height:6px;border-radius:3px;background:${dark ? '#262626' : 'var(--line)'}"><div style="height:100%;background:var(--blue);border-radius:3px;transform-origin:0 50%"></div></div>`, X0, 560, { ay: .5 });
    const nodes = o.steps.map(([s, at], i) => mk(b.sc.el, `<div style="display:flex;flex-direction:column;align-items:center;gap:26px"><div style="width:84px;height:84px;border-radius:50%;background:var(--blue);color:#fff;display:flex;align-items:center;justify-content:center;font:700 40px ${FONT}">${i + 1}</div><div style="font:600 44px ${FONT};${dark ? 'color:#fff' : ''};text-align:center;white-space:normal;width:${Math.min(420, gx - 20)}px">${AL(s)}</div></div>`, X0 + gx * i, 518, { ax: .5, ay: 0 }));
    b.sc.update = t => {
      b.tick(t); show(title, t, o.t0 + .15, { k: 'up', out: b.out }); show(line, t, o.t0 + .2, { k: 'up', out: b.out });
      let p = 0; o.steps.forEach(([, at], i) => { if (i > 0) p = Math.max(p, (i - 1 + EZ.inout(pr(t, at - .4, at))) / Math.max(1, n - 1)); });
      line.firstChild.firstChild.style.transform = `scaleX(${p})`;
      nodes.forEach((e, i) => show(e, t, o.steps[i][1], { k: 'pop', out: b.out }));
    };
    o.steps.forEach(([, at], i) => S(at, 'pop', .6, -.6 + 1.2 * i / Math.max(1, n - 1)));
  };

  /* 06 金句：整屏大字砸下，慢推，缓出（观点高潮） */
  recipes.quote = o => {
    const b = base(o, { bg: 'blue', tag: '', cam: 'none', trans: 'flash' });
    const fg = b.theme === 'paper' ? 'var(--ink)' : '#fff';
    const lines = o.lines || [o.text];
    const acc = s => String(s).replace(/\*(.+?)\*/g, b.theme === 'blue' ? '<span style="color:#0A0A0A">$1</span>' : '<span style="color:var(--blue)">$1</span>');
    const q = mk(b.sc.el, `<div style="font:800 ${o.size || 150}px/1.15 ${FONT};color:${fg};letter-spacing:-5px;text-align:center">${lines.map(acc).join('<br>')}</div>`, 960, 520, { ax: .5, ay: .5 });
    const by = o.by ? mk(b.sc.el, `<div class="tag" style="font-size:28px;color:${fg};opacity:.7">${o.by}</div>`, 960, 860, { ax: .5 }) : null;
    b.sc.update = t => { b.tick(t); const push = 1 + .04 * pr(t, o.at, o.t1); show(q, t, o.at, { k: 'slam', d: .45, s: push, out: b.out }); if (by) show(by, t, o.at + .5, { k: 'up', out: b.out }); };
    b.sc.cam = t => { const [sx, sy] = shake(t, o.at + .1, .35, 18); return { x: 960, y: 540, sx, sy }; };
    S(o.at, 'hit', 1); S(o.at, 'crash', .5);
  };

  /* 07 软件演示：mac 窗口放录屏 + 右侧功能卡依次打勾（工具测评） */
  recipes.demo = o => {
    const b = base(o, { bg: 'ink', tag: '// 07 — 演示', cam: 'none', trans: 'circle' });
    const win = macWin(b.sc.el, 1080, 640, o.title || 'App');
    win._x = 700; win._y = 560;
    if (!o.seq && !o.image) win._img.outerHTML = `<div style="position:absolute;inset:0;background:linear-gradient(135deg,#1f2a44,#0f1320);display:flex;flex-direction:column;gap:22px;padding:60px">${[.7, .45, .9, .55, .35].map(w => `<div style="height:26px;width:${w * 100}%;border-radius:13px;background:rgba(255,255,255,.12)"></div>`).join('')}<div class="tag" style="margin-top:auto;color:#6d9bff">// 录屏占位：传 seq 或 image</div></div>`;
    else if (o.image) win._img.src = o.image;
    const img = win.querySelector('.body img');
    const feats = (o.features || []).map(([s]) => mk(b.sc.el, `<div class="dcard" style="width:520px;height:120px;display:flex;align-items:center;gap:22px;padding:0 28px"><div class="check">✓</div><div style="font:600 38px ${FONT}">${AL(s)}</div></div>`, 1300, 0));
    feats.forEach((f, i) => { f._y = 560 - (feats.length * 140 - 20) / 2 + i * 140; });
    b.sc.update = t => {
      b.tick(t); show(win, t, o.t0 + .1, { k: 'zoom', out: b.out });
      if (o.seq && img) setFrame(img, seqAt(o.seq.dir, o.seq.n, o.seq.fps || 30, t, o.t0, true));
      feats.forEach((f, i) => show(f, t, o.features[i][1], { k: 'right', out: b.out }));
    };
    (o.features || []).forEach(([, at], i) => S(at, 'check', .6, .4, { n: i }));
  };

  /* 08 清单：逐条出现并打勾（盘点、要点总结） */
  recipes.checklist = o => {
    const b = base(o, { bg: 'paper', tag: '// 08 — 清单', trans: 'wipe' });
    const dark = b.theme !== 'paper';
    const title = mk(b.sc.el, `<div class="h2" style="${dark ? 'color:#fff' : ''}">${AL(o.title || '')}</div>`, 146, 170);
    const rows = o.items.map(([s], i) => mk(b.sc.el, `<div style="display:flex;align-items:center;gap:30px"><div class="check" style="width:64px;height:64px;font-size:36px">✓</div><div style="font:600 58px ${FONT};${dark ? 'color:#fff' : ''}">${AL(s)}</div></div>`, 146, 340 + i * 118));
    b.sc.update = t => {
      b.tick(t); show(title, t, o.t0 + .1, { k: 'up', out: b.out });
      rows.forEach((r, i) => { const at = o.items[i][1]; show(r, t, at, { k: 'left', out: b.out }); const c = r.firstChild.firstChild; c.style.transform = `scale(${(.3 + .7 * EZ.spring(pr(t, at + .15, at + .6))).toFixed(3)})`; });
    };
    o.items.forEach(([, at], i) => { S(at, 'swipe', .4); S(at + .15, 'check', .5, 0, { n: i }); });
  };

  /* 09 片尾制作说明：终端逐字打出（口播结束后约 5 秒） */
  recipes.outro = o => {
    const b = base(o, { bg: 'ink', tag: '// 制作说明', cam: 'none', trans: 'blur' });
    const head = mk(b.sc.el, `<div style="font:700 72px ${FONT};color:#fff">${AL(o.title || '本视频制作说明')}</div>`, 160, 200);
    const lines = mk(b.sc.el, `<div style="font:500 40px/1.8 ${FONT};color:#bbb">${(o.lines || []).map(A).join('<br>')}</div>`, 160, 320);
    const term = mk(b.sc.el, `<div class="term" style="width:1600px;min-height:220px;white-space:pre-wrap"><span style="color:#6d9bff">$</span> <span class="ty"></span><span class="cur">▍</span></div>`, 160, 640);
    const ty = term.querySelector('.ty'), cur = term.querySelector('.cur'), P = o.prompt || '', t2 = o.t0 + 1.0, t3 = Math.min(o.t1 - .8, t2 + P.length * .045);
    b.sc.update = t => {
      b.tick(t); show(head, t, o.t0 + .15, { k: 'up' }); show(lines, t, o.t0 + .4, { k: 'up' }); show(term, t, o.t0 + .7, { k: 'up' });
      ty.textContent = P.slice(0, Math.round(P.length * pr(t, t2, t3))); cur.style.opacity = Math.floor(t * 2) % 2 ? 1 : .2;
    };
    if (P) S(t2, 'typing', .35, 0, { d: t3 - t2 });
  };
})();
