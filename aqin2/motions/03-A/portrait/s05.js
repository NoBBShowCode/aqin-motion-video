(() => {
  const sc = new Scene(52.70, 69.40, '#0A0A0A', { grid: 'gridD', trans: 'blur', td: .5 });
  const T = tags(sc, '// 05 — 震撼，也是打击', '', true);
  const cam = camCard(sc.el, 470, 836);
  const camR = camCard(sc.el, 250, 250, '', true);
  const s1 = words(sc.el, [{ h: '不仅是', t: 54.1 }, { h: '震撼，', t: 54.45, st: 'color:#fff' }], 146, 320, 'h1', { style: 'color:#6B6B6B;font-size:120px' });
  const s2 = mk(sc.el, `<div class="h1" style="color:#fff;font-size:180px;position:relative">也是打击。<svg class="ck" width="560" height="220" viewBox="0 0 560 220" style="position:absolute;left:30px;top:10px"><path d="M220 0 L250 70 L210 100 L270 150 L240 220" fill="none" stroke="#E5484D" stroke-width="7" stroke-dasharray="300" stroke-dashoffset="300"/><path d="M250 70 L320 90" fill="none" stroke="#E5484D" stroke-width="5" stroke-dasharray="100" stroke-dashoffset="100"/></svg></div>`, 146, 470);
  const ckP = [...s2.querySelectorAll('path')];
  const id = mk(sc.el, `<div style="display:flex;align-items:center;gap:22px">
     <img src="assets/app-logo.png" style="width:120px;height:120px;border-radius:28px;box-shadow:0 12px 30px rgba(0,0,0,.5)">
     <div><div class="mono" style="font-size:24px;color:#777">AQINFIELDu5p5END</div><div style="font:600 96px -apple-system,'PingFang SC';color:#fff;letter-spacing:-1px">AQINFIELDu5p6END</div></div></div>`, 146, 400);
  // software window
  const win = macWin(sc.el, 1040, 668, `<img src="assets/app-logo.png" style="width:24px;height:24px;border-radius:6px">AQINFIELDu5p7END`);
  const FEAT = [['AI 匹配', '镜头 · 动画 · 音效 · 素材 · 一键自动匹配', 58.3], ['模板库', '预设 / 素材模板 / Lottie 动效 / 定制动画', 61.3]];
  const fts = FEAT.map((f, i) => { const e = mk(sc.el, `<div class="glassD" style="width:540px;padding:18px 26px;border-radius:18px"><div style="font:600 32px -apple-system,'PingFang SC';color:#fff">${f[0]}</div><div class="mono" style="font-size:19px;color:#8C8C8C;margin-top:4px">${f[1]}</div></div>`, 1262, 300 + i * 118); return e; });
  const ffb = mk(sc.el, `<div class="chip" style="background:rgba(36,98,234,.18);color:var(--accent);border:1.5px solid rgba(109,155,255,.4);font:600 22px ui-monospace,monospace">AQINFIELDu5p12END</div>`, 1262, 566);
  const tl = mk(sc.el, `<div class="mono" style="font-size:22px;color:#777">// 今年年初 · 一直在死磕</div>`, 146, 140);
  const ttl = mk(sc.el, `<div style="font:600 64px -apple-system,'PingFang SC';color:#fff">AI 自动剪辑工具</div>`, 146, 175);
  const why = mk(sc.el, `<div class="chip" style="background:#1d1d1d;color:#ddd;border:1.5px solid #333;font-size:28px">AQINFIELDu5p15END<span style="color:#E5484D">太费时间</span></div>`, 1262, 640);
  // takeover
  const opus = vtile(sc.el, 1180, 664, 16, 'box-shadow:0 0 0 3px #2462EA,0 40px 120px rgba(36,98,234,.45)');
  const upd = mk(sc.el, `<div class="chip" style="background:var(--blue);color:#fff;font-size:30px;padding:12px 28px">对比组 A · 这波版本更新</div>`, 960, 150, { ax: .5, ay: .5 });
  const lanes = mk(sc.el, `<div style="position:relative;width:1628px;height:300px">${[aText("u5p18"), aText("u5p19"), '传统剪辑'].map((n, i) => `<div class="ln" style="position:absolute;left:0;top:${i * 100}px;width:100%;height:80px;border-radius:14px;background:#141414;border:1.5px solid #262626">
      <div class="lf" style="position:absolute;left:0;top:0;bottom:0;border-radius:14px;background:${i === 0 ? 'var(--blue)' : i === 1 ? '#3a3a3a' : '#262626'};width:0"></div>
      <div style="position:absolute;left:24px;top:0;line-height:80px;font:600 32px -apple-system,'PingFang SC';color:#fff">${n}</div><div class="mono lp" style="position:absolute;right:24px;top:0;line-height:80px;font-size:26px;color:#fff">P${i + 1}</div></div>`).join('')}</div>`, 146, 500);
  const lf = [...lanes.querySelectorAll('.lf')];
  const gj = words(sc.el, [{ h: '赛道格局，', t: 67.5 }, { h: '改写。', t: 68.3, k: 'slam', st: 'color:var(--accent)' }], 146, 290, 'h1', { style: 'color:#fff;font-size:120px' });
  const R = race(sc.el);
  sc.update = t => {
    T(t);
    // intro: cam big centre-right, words left
    const toSmall = EZ.inout(pr(t, 57.4, 58.1));
    const hand = pr(t, 57.85, 58.1);
    cam._sm = toSmall; camAt(cam, t, { x: lerp(1520, 1745, toSmall), y: lerp(505, 880, toSmall), o: 1 - hand, s: lerp(.9, .3, toSmall) });
    cam.firstChild.style.borderRadius = lerp(28, 120, toSmall) + 'px';
    camAt(camR, t, { x: 1745, y: 880, o: hand, s: .75 });
    wordsAt(s1, t, { out: 55.3 });
    show(s2, t, 54.87, { k: 'slam', out: 55.3 });
    ckP.forEach((p, i) => p.setAttribute('stroke-dashoffset', ((i ? 100 : 300) * (1 - EZ.out(pr(t, 54.95 + i * .1, 55.2 + i * .1)))).toFixed(1)));
    show(id, t, 55.4, { k: 'left', out: 57.45 });
    show(tl, t, 57.63, { k: 'left', out: 66.2 }); show(ttl, t, 57.9, { k: 'up', out: 66.2 });
    // window
    const wIn = EZ.spring(pr(t, 57.9, 58.8)), wOut = EZ.inout(pr(t, 66.3, 67.0));
    // recording 14–17s (AI 匹配) at 1×, then 34–46s (模板库) sped up to fit 61.3 → 66.3 (12s in 5s ≈ 2.4×)
    if (t < 61.3) setFrame(win._img, seqAt('soft_match', 90, 30 * (3 / 3.4), t, 57.9, false));
    else setFrame(win._img, seqAt('soft_tpl', 360, 30 * 12 / 5, t, 61.3, false));
    place(win, { x: 640 + (1 - wIn) * -80, y: 600 + (1 - wIn) * 120, o: clamp(wIn * 3) * (1 - wOut), s: (.80 + .06 * wIn) * (1 - .12 * wOut), blur: wOut * 10 });
    fts.forEach((e, i) => { show(e, t, FEAT[i][2], { k: 'right', dist: 90, out: 66.2 }); if (t >= (FEAT[i + 1] || [0, 0, 999])[2]) e.style.opacity = (+e.style.opacity * .45).toFixed(3); });
    show(ffb, t, 61.45, { k: 'pop', out: 66.2 });
    show(why, t, 61.27, { k: 'up', out: 66.2 });
    // takeover by 对比组 A update
    const oIn = EZ.inout(pr(t, 66.37, 67.0));
    setFrame(opus._img, seqAt('opus_hero', 960, 60, t, 66.37 - 4));
    place(opus, { x: 960, y: 560, o: clamp(oIn * 2) * (1 - pr(t, 67.3, 67.6)), s: lerp(1.25, .9, oIn) - .1 * pr(t, 67.3, 67.6), blur: (1 - oIn) * 12 });
    show(upd, t, 66.55, { k: 'pop', out: 67.35 });
    show(lanes, t, 67.4, { k: 'up' });
    const L = [EZ.out(pr(t, 67.6, 68.6)) * 1, .56 + 0 * t, .3];
    lf.forEach((e, i) => { const p = i === 0 ? L[0] : i === 1 ? .56 * clamp((t - 67.45) * 4) : .3 * clamp((t - 67.5) * 4); e.style.width = (p * 100) + '%'; });
    wordsAt(gj, t);
    raceAt(R, t, 1 - pr(t, 57.8, 58.2) + pr(t, 66.3, 66.8));
  };
  sc.cam = t => { const [sx, sy] = shake(t, 54.87, .4, 16); return { x: 960, y: 540, sx, sy, z: 1 + .02 * EZ.out(pr(t, 58, 66)) }; };
  S(52.7, 'whoosh', .5); S(54.1, 'tick', .4); S(54.87, 'crack', 1); S(54.87, 'hit', .8); S(55.4, 'swipe', .5);
  S(57.9, 'card', .6); FEAT.forEach((f, i) => S(f[2], 'click', .6, .5)); FEAT.forEach((f, i) => S(f[2] + .05, 'card', .4, .6)); S(61.27, 'pop', .4); S(61.45, 'ff', .35, 0, { d: 1.2 });
  S(66.37, 'whoosh', .9); S(66.4, 'shine', .6); S(67.4, 'slide', .4, 0, { d: .6 }); S(67.6, 'fill_up', .5, 0, { d: 1.0 }); S(68.3, 'hit', .9);
})();
