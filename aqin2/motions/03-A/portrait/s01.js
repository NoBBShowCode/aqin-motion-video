(() => {
  const sc = new Scene(0, 8.80, 'var(--paper)', { grid: 'grid' });
  const T = tags(sc, '// 01 — 下一个阶段');
  const cam = camCard(sc.el, 470, 836);
  // opening TITLE — two lines, centred, punched in fast
  const tt1 = mk(sc.el, `<div style="font:700 150px -apple-system,'PingFang SC',sans-serif;letter-spacing:-4px;color:#0A0A0A;text-align:center;line-height:1">AQINFIELDu1p2END</div>`, 690, 330, { ax: .5, ay: .5 });
  const tt2 = mk(sc.el, `<div style="font:800 190px -apple-system,'PingFang SC',sans-serif;letter-spacing:-6px;color:#0A0A0A;text-align:center;line-height:1">进入<span style="color:var(--blue)">AQINFIELDu1p4END</span></div>`, 690, 560, { ax: .5, ay: .5 });
  const ttk = mk(sc.el, `<div class="mono" style="font-size:26px;color:#8C8C8C;letter-spacing:6px">AQINFIELDu1p5END</div>`, 690, 175, { ax: .5, ay: .5 });
  const flashW = mk(sc.el, `<div style="width:1920px;height:1080px;background:#2462EA"></div>`, 0, 0);
  // stage indicator 01 -> 02
  const stg = mk(sc.el, `<div style="display:flex;align-items:center;gap:22px">
     <div class="mono" style="font-size:24px;color:#8C8C8C">STAGE</div>
     <div style="position:relative;width:118px;height:84px;overflow:hidden;border-radius:14px;background:#0A0A0A">
       <div class="sn" style="position:absolute;left:0;top:0;width:100%">${['01', '02'].map(n => `<div class="mono" style="height:84px;line-height:84px;text-align:center;font-size:54px;font-weight:600;color:#fff">${n}</div>`).join('')}</div></div>
     <div style="width:420px;height:10px;border-radius:5px;background:#E7E7E4;overflow:hidden"><div class="sb" style="height:100%;width:50%;background:var(--blue);border-radius:5px"></div></div></div>`, 690, 770, { ax: .5, ay: .5 });
  const sn = stg.querySelector('.sn'), sb = stg.querySelector('.sb');
  // NLE timeline, crammed with clips; playhead crawls frame by frame
  const tl = mk(sc.el, `<div class="card" style="width:1040px;height:300px;padding:64px 26px 20px;overflow:hidden">
     <div class="lb">// 手动剪辑 · timeline</div><div class="ix fc">frame 000000</div>
     ${[0, 1, 2, 3].map(r => `<div style="position:relative;height:44px;margin-bottom:10px">${Array.from({ length: 16 }, (_, i) => { const w = 30 + ((i * 37 + r * 13) % 70); const x = (i * 61 + r * 23) % 960; return `<div style="position:absolute;left:${x}px;top:0;width:${w}px;height:44px;border-radius:7px;background:${r === 3 ? '#cfe0ff' : ['#e8e8e5', '#dcdcd8', '#d2d2ce'][r % 3]};border:1.5px solid rgba(0,0,0,.06)"></div>`; }).join('')}</div>`).join('')}
     <div class="ph" style="position:absolute;top:52px;left:120px;width:3px;height:230px;background:#E5484D"><div style="position:absolute;top:-10px;left:-9px;width:21px;height:14px;border-radius:3px;background:#E5484D"></div></div>
     </div>`, 146, 560);
  const ph = tl.querySelector('.ph'), fc = tl.querySelector('.fc');
  const strike = mk(sc.el, `<div style="width:1100px;height:10px;background:#E5484D;border-radius:5px;transform-origin:0 50%"></div>`, 120, 712);
  const stop = mk(sc.el, `<div style="border:7px solid #E5484D;color:#E5484D;border-radius:18px;padding:6px 26px;font:800 74px -apple-system,'PingFang SC';letter-spacing:6px;transform:rotate(-8deg)">别再死磕</div>`, 900, 700, { ax: .5, ay: .5 });
  // black flash: 示意 REC + 离谱
  const blk = mk(sc.el, `<div style="width:1920px;height:1080px;background:#0A0A0A"><div class="gridD" style="position:absolute;inset:0"></div></div>`, 0, 0);
  const wbg = buildWall(sc.el);
  const shade = mk(sc.el, `<div style="width:1920px;height:1080px;background:linear-gradient(90deg,rgba(10,10,10,.92) 0%,rgba(10,10,10,.78) 38%,rgba(10,10,10,.30) 72%,rgba(10,10,10,.15) 100%)"></div>`, 0, 0);
  const bot = mk(sc.el, `<div style="width:1920px;height:1080px;background:linear-gradient(0deg,rgba(10,10,10,.96) 0%,rgba(10,10,10,.88) 16%,rgba(10,10,10,0) 36%)"></div>`, 0, 0);
  const rec = mk(sc.el, `<div style="display:flex;align-items:center;gap:18px"><div class="rd" style="width:30px;height:30px;border-radius:50%;background:#E5484D;box-shadow:0 0 26px #E5484D"></div><div class="mono" style="font-size:34px;color:#fff;letter-spacing:4px">AQINFIELDu1p8END</div></div>`, 146, 250);
  const rd = rec.querySelector('.rd');
  const k1 = words(sc.el, [{ h: '看完你就知道', t: 5.45 }], 146, 360, 'h2', { style: 'color:#fff' });
  const k2 = words(sc.el, [{ h: '现在的 AI 剪辑', t: 6.1 }], 146, 470, 'h2', { style: 'color:#fff' });
  const k3 = words(sc.el, [{ h: '有多', t: 7.2 }, { h: '离谱。', t: 7.75, k: 'slam', d: .5, st: 'color:var(--accent)' }], 146, 600, 'h1', { style: 'color:#fff;font-size:150px' });
  const camR = camCard(sc.el, 250, 250, '', true);
  const R = race(sc.el, false);
  sc.update = t => {
    T(t);
    const B = pr(t, 3.85, 4.1);                                 // to black
    const c = EZ.spring(pr(t, 0, .9));
    const toC = EZ.inout(pr(t, 3.7, 4.2));                   // big card flies into the top-right circle as the wall appears
    const camIn = 1, camPop = .94 + .06 * EZ.spring(pr(t, 0, .45));   // talk card fully on screen at frame 1, gentle pop
    // The crop is derived from this frame's clock, including after a reverse seek.
    cam._sm = toC;
    camAt(cam, t, { x: lerp(1570, 1745, toC), y: lerp(510, 180, toC), o: 1 - pr(t, 4.1, 4.25), s: lerp(.9 * camPop, .3, toC) });
    cam.firstChild.style.borderRadius = lerp(28, 120, toC) + 'px';
    camAt(camR, t, { x: 1745, y: 180, o: pr(t, 4.1, 4.25) * (1 - pr(t, 8.6, 8.8)), s: .75 });
    // title punch: line 1 zooms in from huge (0.0–0.28s), line 2 slams at 1.2s; subtle 1.0→1.04 drift; both shrink up & out at 2.35s
    const p1 = pr(t, 0.0, 0.28), p2 = pr(t, 1.18, 1.44), up = EZ.inout(pr(t, 2.3, 2.75));
    const drift = 1 + .04 * pr(t, 0, 2.4);
    place(tt1, { s: (1 + 1.0 * (1 - EZ.out5(p1))) * drift * (1 - .55 * up), o: clamp(p1 * 4) * (1 - pr(t, 2.55, 2.75)), blur: (1 - EZ.out5(p1)) * 14, y: 330 - 170 * up, x: 690 - 300 * up });
    place(tt2, { s: (1 + 1.3 * (1 - EZ.out5(p2))) * drift * (1 - .55 * up), o: clamp(p2 * 4) * (1 - pr(t, 2.55, 2.75)), blur: (1 - EZ.out5(p2)) * 16, y: 560 - 250 * up, x: 690 - 300 * up });
    place(ttk, { o: pr(t, .15, .4) * (1 - pr(t, 2.3, 2.5)) });
    place(flashW, { o: .55 * Math.max(0, 1 - Math.abs(t - 1.3) / .12) });     // blue flash on "下一阶段"
    show(stg, t, 1.55, { k: 'pop', out: 2.4 });
    const f = EZ.inout(pr(t, 1.55, 2.0)); sn.style.transform = `translateY(${-84 * f}px)`; sb.style.width = (50 + 50 * f) + '%';
    show(tl, t, 2.5, { k: 'up', dist: 80, out: 3.72 });
    const fr = Math.floor(clamp(t - 2.6, 0, 9) * 24 * 1.0); ph.style.left = (120 + Math.floor((t - 2.6) * 6) * 2.2) + 'px'; fc.textContent = 'frame ' + String(Math.max(0, fr)).padStart(6, '0');
    const sx = EZ.expo(pr(t, 3.05, 3.3)); strike.style.transform = `scaleX(${sx})`; place(strike, { o: sx > 0 ? 1 - pr(t, 3.7, 3.9) : 0 });
    show(stop, t, 3.28, { k: 'slam', out: 3.72 });
    place(blk, { o: B });
    // wall background: ripples in right after the cut to black, slow push-in + drift, flares on "离谱"
    const W0 = 3.9, wz = lerp(1.32, 1.06, EZ.out(pr(t, W0, 8.8))), fl = Math.max(0, 1 - Math.abs(t - 7.85) / .45);
    if (t >= W0 - .1) wallTick(wbg, t, W0);
    place(wbg, { o: clamp((t - W0) * 4) * (1 - pr(t, 8.55, 8.8)), s: wz, x: 960 + (t - W0) * -14, y: 540 + (t - W0) * 6, r: lerp(-3, 0, EZ.out(pr(t, W0, 6))) });
    wbg.style.filter = `brightness(${(.62 + .5 * fl).toFixed(3)}) saturate(${(1 + .3 * fl).toFixed(2)})`;
    place(shade, { o: clamp((t - W0) * 4) * (1 - pr(t, 8.55, 8.8)) * (1 - .2 * fl) });
    place(bot, { o: clamp((t - W0) * 4) * (1 - pr(t, 8.55, 8.8)) });
    show(rec, t, 4.0, { k: 'left' }); rd.style.opacity = .35 + .65 * (Math.floor(t * 2.2) % 2);
    wordsAt(k1, t); wordsAt(k2, t); wordsAt(k3, t, { out: 8.55 });
    [k1, k2, rec].forEach(e => { e.style.opacity *= 1 - pr(t, 8.5, 8.75); });
    raceAt(R, t, 1 - B);
  };
  sc.cam = t => { const [sx, sy] = shake(t, 7.75, .35, 14), [ax, ay] = shake(t, 1.3, .3, 16); return { x: 960, y: 540, sx: sx + ax, sy: sy + ay, z: 1 + .025 * EZ.out(pr(t, 7.75, 8.8)) }; };
  S(0, 'hit', .9); S(0, 'whoosh', .6); S(1.3, 'hit', 1); S(1.55, 'levelup', .7); S(2.3, 'swoosh', .5); S(2.5, 'card', .6); S(2.6, 'clock', .5, 0, { d: 1.0 }); S(3.05, 'slash', .8); S(3.28, 'stamp', .9);
  S(3.85, 'whoosh', .7); S(3.9, 'sparkle', .45); S(4.0, 'alert', .6); S(5.45, 'tick', .4); S(6.1, 'tick', .4); S(7.75, 'hit', 1);
})();
