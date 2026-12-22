(() => {
  const sc = new Scene(40.40, 52.70, 'var(--paper)', { grid: 'grid', trans: 'circle', tc: '#F7F7F5', td: .55, cx: 1600, cy: 820 });
  const T = tags(sc, '// 04 — 全品类');
  const cam = camCard(sc.el, 260, 260, '', true);
  const h = words(sc.el, [{ h: '不止', t: 40.5 }, { h: '口播。', t: 40.9 }, { h: '全品类', t: 41.55, st: 'color:var(--blue)' }, { h: '测了个遍。', t: 42.3 }], 146, 250, 'h2');
  const CAT = [['知识讲解', 'cat_explain', 43.17, '// explainer'], ['趣味解说', 'cat_fun', 43.75, '// commentary'], ['剧情短片', 'cat_story', 44.33, '// short film'], ['音乐 MV', 'cat_mv', 45.1, '// music video']];
  const CWD = 395, CHT = 222;
  const cats = CAT.map((c, i) => {
    const e = mk(sc.el, `<div style="width:${CWD}px"><div class="vt" style="width:${CWD}px;height:${CHT}px;border-radius:16px;box-shadow:0 22px 50px rgba(0,0,0,.18)"><img></div>
       <div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:14px"><div style="font:600 38px -apple-system,'PingFang SC'">${c[0]}</div><div class="mono" style="font-size:18px;color:#8C8C8C">${c[3]}</div></div></div>`, 146 + CWD / 2 + i * (CWD + 16), 610, { ax: .5, ay: .5 });
    e._img = e.querySelector('img'); return e;
  });
  // ---- the wall: all 方案 A videos from github (389) ----
  const N = WALL.length, COLS = 27, TW = 128, TH = 72, GP = 6;
  const ROWS = Math.ceil(N / COLS);
  const wallW = COLS * (TW + GP) - GP, wallH = ROWS * (TH + GP) - GP;
  const wall = mk(sc.el, `<div style="position:relative;width:${wallW}px;height:${wallH}px"></div>`, 960, 540, { ax: .5, ay: .5 });
  const cells = [];
  for (let i = 0; i < N; i++) {
    const d = document.createElement('div');
    d.style.cssText = `position:absolute;left:${(i % COLS) * (TW + GP)}px;top:${Math.floor(i / COLS) * (TH + GP)}px;width:${TW}px;height:${TH}px;border-radius:5px;background-image:url(data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxOTIwIiBoZWlnaHQ9IjEwODAiPjxyZWN0IHdpZHRoPSIxOTIwIiBoZWlnaHQ9IjEwODAiIGZpbGw9IiMxNjIxMzQiLz48cmVjdCB4PSI2MCIgeT0iNjAiIHdpZHRoPSIxODAwIiBoZWlnaHQ9Ijc1IiByeD0iMTIiIGZpbGw9IiMyNTM3NTEiLz48Y2lyY2xlIGN4PSIxMDAiIGN5PSI5OCIgcj0iMTIiIGZpbGw9IiM2ZDliZmYiLz48dGV4dCB4PSIxNDUiIHk9IjExMiIgZm9udC1mYW1pbHk9InNhbnMtc2VyaWYiIGZpbGw9IiNkZWU3ZjQiIGZvbnQtc2l6ZT0iMzgiPkxBWU9VVCBERU1PIC8gUExBQ0VIT0xERVIgTUVESUE8L3RleHQ+PHJlY3QgeD0iNjAiIHk9IjE4MCIgd2lkdGg9IjM0MCIgaGVpZ2h0PSI4MzAiIHJ4PSIxOCIgZmlsbD0iIzIxMzA0OSIvPjxyZWN0IHg9IjQ1NSIgeT0iMTgwIiB3aWR0aD0iMTQwNSIgaGVpZ2h0PSI1NTAiIHJ4PSIyMCIgZmlsbD0iIzM0NDk2MyIvPjxyZWN0IHg9IjQ5NSIgeT0iMjMwIiB3aWR0aD0iODQ1IiBoZWlnaHQ9IjUyIiByeD0iMTIiIGZpbGw9IiM4N2FlY2YiLz48cmVjdCB4PSI0OTUiIHk9IjMzMCIgd2lkdGg9IjEwMDAiIGhlaWdodD0iMjgiIHJ4PSI4IiBmaWxsPSIjNTU3Njk5Ii8+PHJlY3QgeD0iNDk1IiB5PSIzOTUiIHdpZHRoPSI3NjAiIGhlaWdodD0iMjgiIHJ4PSI4IiBmaWxsPSIjNTU3Njk5Ii8+PHJlY3QgeD0iNDk1IiB5PSI1NzAiIHdpZHRoPSIyODAiIGhlaWdodD0iNjUiIHJ4PSIxMiIgZmlsbD0iIzU0NzViMCIvPjxyZWN0IHg9IjQ1NSIgeT0iNzg1IiB3aWR0aD0iNjY1IiBoZWlnaHQ9IjIyNSIgcng9IjE2IiBmaWxsPSIjMjEzMDQ5Ii8+PHJlY3QgeD0iMTE3MCIgeT0iNzg1IiB3aWR0aD0iNjkwIiBoZWlnaHQ9IjIyNSIgcng9IjE2IiBmaWxsPSIjMjEzMDQ5Ii8+PC9zdmc+);background-size:${TW * 4}px ${TH * 4}px;background-color:#111`;
    wall.firstChild.appendChild(d); cells.push(d);
  }
  const gh = mk(sc.el, `<div style="display:flex;align-items:center;gap:16px;background:#0A0A0A;color:#fff;border-radius:18px;padding:16px 28px;box-shadow:0 20px 60px rgba(0,0,0,.35)">
     <img src="assets/wall-badge.png" style="width:38px;height:38px;object-fit:contain">
     <div><div class="mono" style="font-size:20px;color:#aaa">AQINFIELDu4p14END</div>
     <div style="font:600 34px -apple-system,'PingFang SC';margin-top:2px"><span class="wn" style="color:var(--accent)">0</span> AQINFIELDu4p15END</div></div></div>`, 960, 150, { ax: .5, ay: .5 });
  const wn = gh.querySelector('.wn');
  const qa = words(sc.el, [{ h: '全能靠 AI', t: 45.9 }, { h: '共创出', t: 46.6 }, { h: '高质量成片。', t: 47.3, st: 'color:var(--accent)' }], 960, 470, 'h1', { ax: .5, style: 'color:#fff;text-align:center;font-size:100px;text-shadow:0 10px 60px rgba(0,0,0,.9)' });
  // template conveyor (not this)
  const conv = mk(sc.el, `<div style="position:relative;width:1628px;height:190px;overflow:hidden">
     <div class="cv" style="position:absolute;left:0;top:20px;display:flex;gap:18px">${Array.from({ length: 18 }, () => `<div style="width:200px;height:120px;border-radius:12px;background:#E7E7E4;border:1.5px solid #d5d5d0;display:flex;align-items:center;justify-content:center;font:500 22px ui-monospace,monospace;color:#9a9a9a">AQINFIELDu4p19END</div>`).join('')}</div>
     <div style="position:absolute;left:0;right:0;top:152px;height:10px;border-radius:5px;background:repeating-linear-gradient(90deg,#c9c9c4 0 26px,#dededa 26px 52px)"></div></div>`, 146, 470);
  const cvI = conv.querySelector('.cv');
  const cvX = mk(sc.el, `<div style="width:1660px;height:10px;background:#E5484D;border-radius:5px;transform-origin:0 50%"></div>`, 130, 560);
  const notT = mk(sc.el, `<div style="font:600 76px -apple-system,'PingFang SC';color:#8C8C8C">不是套模板的<span style="color:#0A0A0A">流水线</span></div>`, 146, 300);
  // lens language + narrative rhythm
  const lens = mk(sc.el, `<div style="position:relative;width:760px;height:428px;border-radius:18px;overflow:hidden;box-shadow:0 30px 70px rgba(0,0,0,.2)"><img style="width:100%;height:100%;object-fit:cover;display:block">
     <div class="g3" style="position:absolute;inset:0;background:linear-gradient(90deg,transparent calc(33.33% - 1px),rgba(255,255,255,.7) calc(33.33% - 1px),rgba(255,255,255,.7) 33.33%,transparent 33.33%,transparent calc(66.66% - 1px),rgba(255,255,255,.7) calc(66.66% - 1px),rgba(255,255,255,.7) 66.66%,transparent 66.66%),linear-gradient(0deg,transparent calc(33.33% - 1px),rgba(255,255,255,.7) calc(33.33% - 1px),rgba(255,255,255,.7) 33.33%,transparent 33.33%,transparent calc(66.66% - 1px),rgba(255,255,255,.7) calc(66.66% - 1px),rgba(255,255,255,.7) 66.66%,transparent 66.66%)"></div>
     <div class="sh mono" style="position:absolute;left:18px;top:16px;background:var(--blue);color:#fff;font-size:22px;padding:4px 14px;border-radius:8px">远景 · WS</div></div>`, 146 + 380, 610, { ax: .5, ay: .5 });
  const lensImg = lens.querySelector('img'), lensSh = lens.querySelector('.sh');
  const lensT = mk(sc.el, `<div style="font:600 62px -apple-system,'PingFang SC'">有<span style="color:var(--blue)">镜头语言</span></div>`, 146, 290);
  const arc = mk(sc.el, `<div style="position:relative;width:700px;height:428px">
     <div style="font:600 62px -apple-system,'PingFang SC';position:absolute;left:0;top:-120px">有<span style="color:var(--blue)">叙事节奏</span></div>
     <svg width="700" height="360" viewBox="0 0 700 360" style="position:absolute;left:0;top:40px"><path d="M10 320 C 140 300, 180 220, 260 200 S 420 40, 520 30 S 640 220, 690 250" fill="none" stroke="#E7E7E4" stroke-width="8" stroke-linecap="round"/>
     <path class="ap" d="M10 320 C 140 300, 180 220, 260 200 S 420 40, 520 30 S 640 220, 690 250" fill="none" stroke="#2462EA" stroke-width="8" stroke-linecap="round" stroke-dasharray="1000" stroke-dashoffset="1000"/></svg>
     ${[['起', 10, 330], ['承', 250, 210], ['转', 510, 40], ['合', 680, 260]].map(([n, x, y], i) => `<div class="an" style="position:absolute;left:${x}px;top:${y + 40}px;transform:translate(-50%,-50%);width:66px;height:66px;border-radius:50%;background:#0A0A0A;color:#fff;display:flex;align-items:center;justify-content:center;font:600 30px 'PingFang SC';opacity:0">${n}</div>`).join('')}</div>`, 1030, 402);
  const ap = arc.querySelector('.ap'), ans = [...arc.querySelectorAll('.an')];
  const R = race(sc.el, false);
  sc.update = t => {
    T(t);
    camAt(cam, t, { x: 1745, y: 180, o: EZ.out(pr(t, 40.5, 41)) * (1 - pr(t, 45.5, 45.8)) + pr(t, 48.3, 48.6) * (1 - pr(t, 52.4, 52.7)), s: .75 });
    wordsAt(h, t, { out: 45.4 });
    cats.forEach((e, i) => {
      show(e, t, CAT[i][2], { k: 'up', dist: 70, out: 45.55 + i * .03 });
      setFrame(e._img, seqAt(CAT[i][1], 360, 30, t, CAT[i][2]));
    });
    // wall: fly-in and zoom-out reveal, then dim for the headline
    const W0 = 45.55, W1 = 48.3;
    const w = pr(t, W0, W1);
    const z = lerp(2.6, .98, EZ.out5(pr(t, W0, W0 + 1.5)));
    place(wall, { o: clamp((t - W0) * 5) * (1 - pr(t, W1 - .2, W1)), s: z, r: lerp(-4, 0, EZ.out(pr(t, W0, W0 + 1.5))) });
    const fi = Math.floor(t * 8);
    cells.forEach((c, i) => {
      const k = (fi + i * 5) % 16;
      c.style.backgroundPosition = `${-(k % 4) * TW}px ${-Math.floor(k / 4) * TH}px`;
      const d = Math.hypot((i % COLS) - COLS / 2, Math.floor(i / COLS) - ROWS / 2) / 16;
      c.style.opacity = clamp((t - W0 - d * .5) * 5) * (1 - .55 * pr(t, 45.85, 46.3));
    });
    sc.el.style.background = t >= W0 && t < W1 ? '#0A0A0A' : 'var(--paper)';
    if (sc.gridEl) sc.gridEl.style.opacity = t >= W0 && t < W1 ? 0 : .6;
    show(gh, t, W0 + .45, { k: 'down', out: W1 - .3 });
    wn.textContent = fmt(counter(t, W0 + .5, W0 + 1.8, 0, window.PACK_WALL_UNIQUE_COUNT || N));
    wordsAt(qa, t, { out: W1 - .35 });
    // not a conveyor
    show(notT, t, 48.25, { k: 'up', out: 49.6 });
    show(conv, t, 48.3, { k: 'up', out: 49.62 }); cvI.style.transform = `translateX(${-((t - 48.3) * 260) % 218}px)`;
    const sx = EZ.expo(pr(t, 49.0, 49.25)); cvX.style.transform = `scaleX(${sx})`; place(cvX, { o: sx > 0 ? 1 - pr(t, 49.55, 49.7) : 0 });
    // lens language
    show(lensT, t, 49.73, { k: 'up', out: 52.4 });
    show(lens, t, 49.75, { k: 'up', dist: 60, out: 52.45 });
    const shot = t < 50.35 ? 0 : t < 50.95 ? 1 : 2;
    setFrame(lensImg, seqAt('mv_lens', 345, 30, t, 49.75 - [0.8, 3.6, 8.4][shot], false));
    lensImg.style.transform = 'none';
    lensSh.textContent = ['推镜 · Dolly', '跟拍 · Tracking', '特写 · CU'][shot];
    show(arc, t, 50.93, { k: 'up', out: 52.45 });
    ap.setAttribute('stroke-dashoffset', (1000 * (1 - EZ.inout(pr(t, 51.0, 52.3)))).toFixed(1));
    ans.forEach((a, i) => { const x = pr(t, 51.05 + i * .36, 51.3 + i * .36); a.style.opacity = x; a.style.transform = `translate(-50%,-50%) scale(${.5 + .5 * EZ.spring(x)})`; });
    raceAt(R, t, t >= W0 && t < W1 ? 0 : 1);
  };
  sc.cam = t => ({ x: 960, y: 540, z: 1 + .02 * EZ.out(pr(t, 45.55, 48.3)) });
  S(40.4, 'whoosh', .6); S(41.55, 'tick', .4); CAT.forEach((c, i) => S(c[2], 'card', .55, -.6 + i * .4));
  S(45.55, 'whoosh', .9); S(45.6, 'sparkle', .6); S(45.85, 'counter', .45, 0, { d: 1.3 }); S(47.3, 'hit', .8);
  S(48.3, 'slide', .4, 0, { d: .7 }); S(49.0, 'slash', .8); S(49.75, 'card', .5); S(50.35, 'click', .6); S(50.95, 'click', .6);
  [0, 1, 2, 3].forEach(i => S(51.05 + i * .36, 'pop', .5, -.4 + i * .25));
})();
