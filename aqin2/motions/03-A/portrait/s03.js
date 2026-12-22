(() => {
  const sc = new Scene(25.90, 40.40, '#0A0A0A', { grid: 'gridD' });
  const T = tags(sc, aText("u3p1"), '', true);
  const hero = vtile(sc.el, 1440, 810, 20, 'box-shadow:0 0 0 2px rgba(109,155,255,.55),0 40px 120px rgba(36,98,234,.35)');
  hero.firstChild.insertAdjacentHTML('beforeend', `<div class="scan" style="position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--accent);box-shadow:0 0 30px 6px rgba(109,155,255,.8);opacity:0"></div>
     <div class="tg mono" style="position:absolute;left:22px;top:18px;background:rgba(10,10,10,.7);color:#fff;font-size:20px;padding:6px 14px;border-radius:8px">AQINFIELDu3p2END</div>`);
  const scan = hero.querySelector('.scan');
  const end = words(sc.el, [{ h: aText("u3p3"), t: 29.0, k: 'slam', d: .45 }, { h: aText("u3p4"), t: 30.3, k: 'slam', d: .45, st: 'color:var(--accent)' }], 960, 230, 'h1', { ax: .5, style: 'color:#fff;font-size:170px;text-align:center' });
  const board = mk(sc.el, `<div style="background:#0A0A0A;border:2px solid #333;border-radius:20px;padding:26px 40px;display:flex;align-items:center;gap:36px;box-shadow:0 30px 90px rgba(0,0,0,.6)">
     <div><div class="mono" style="font-size:20px;color:#777;letter-spacing:3px">AQINFIELDu3p22END</div><div style="font:700 70px -apple-system,'PingFang SC';color:#fff;margin-top:6px">对比组 A <span style="color:var(--accent)">方案 A</span></div></div>
     <div style="width:2px;height:110px;background:#333"></div>
     <div class="mono" style="font-size:96px;font-weight:700;color:var(--accent)">AQINFIELDu3p23END</div></div>`, 960, 660, { ax: .5, ay: .5 });
  const vs = mk(sc.el, `<div style="display:flex;align-items:center;gap:26px">
     <div class="dcard" style="width:400px;height:140px"><div class="lb">// 多年专业剪辑师</div><div style="position:absolute;left:28px;top:64px;font:600 44px -apple-system,'PingFang SC';color:#fff">人类 · 专业</div></div>
     <div style="font:600 34px -apple-system,'PingFang SC';color:var(--accent)">完全不输</div>
     <div class="dcard" style="width:400px;height:140px;border-color:#2462EA"><div class="lb" style="color:var(--accent)">// AI</div><div style="position:absolute;left:28px;top:64px;font:600 44px -apple-system,'PingFang SC';color:#fff">方案 A</div></div></div>`, 650, 810, { ax: .5, ay: .5 });
  const ring = mk(sc.el, `<div style="position:relative;width:250px;height:250px">
     <svg width="250" height="250" viewBox="0 0 250 250" style="position:absolute;inset:0;transform:rotate(-90deg)"><circle cx="125" cy="125" r="108" fill="none" stroke="#2a2a2a" stroke-width="12"/><circle class="rc" cx="125" cy="125" r="108" fill="none" stroke="#2462EA" stroke-width="12" stroke-linecap="round" stroke-dasharray="678.6" stroke-dashoffset="678.6"/></svg>
     <div class="mono rt" style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:56px;font-weight:600;color:#fff">00:00</div>
     <div class="mono" style="position:absolute;left:0;right:0;top:164px;text-align:center;font-size:17px;color:#888">分钟 · 出片</div></div>`, 1450, 300, { ax: .5, ay: .5 });
  const rc = ring.querySelector('.rc'), rt = ring.querySelector('.rt');
  const rpt = mk(sc.el, `<div class="mono" style="font-size:22px;color:#777">// 审片报告</div>`, 1320, 470);
  const NOTE = [['转场细节', 33.9], ['画面流畅度', 34.6], ['文案 · 情绪逻辑', 35.7]];
  const notes = NOTE.map((n, i) => mk(sc.el, `<div style="display:flex;align-items:center;gap:16px;width:540px;padding:14px 20px;border-radius:16px;background:#141414;border:1.5px solid #262626">
     <div class="check" style="width:42px;height:42px;font-size:22px">✓</div><div style="font:600 34px -apple-system,'PingFang SC';color:#fff">${n[0]}</div><div class="mono" style="margin-left:auto;font-size:20px;color:var(--accent)">AQINFIELDu3p24END</div></div>`, 1320, 515 + i * 88));
  const acc = words(sc.el, [{ h: '精准得', t: 37.1 }, { h: '离谱。', t: 37.7, k: 'slam', st: 'color:var(--accent)' }], 1320, 780, 'h1', { style: 'color:#fff;font-size:88px' });
  const prev = mk(sc.el, `<div style="position:relative;width:600px"><div class="mono" style="font-size:20px;color:var(--accent);margin-bottom:12px">// 上一条作品 · 感兴趣可以翻</div>
     <div class="vt" style="width:600px;height:338px;border-radius:18px;box-shadow:0 30px 80px rgba(0,0,0,.6),0 0 0 2px #2a2a2a"><img></div></div>`, 1880, 880, { ax: 1, ay: 1 });
  const prevImg = prev.querySelector('img');
  const cam = camCard(sc.el, 300, 300, '', true);
  const R = race(sc.el);
  sc.update = t => {
    T(t); place(sc._tags[1], { o: 0 });
    setFrame(hero._img, seqAt('opus_hero', 960, 60, t, 25.9, false));
    const g = EZ.inout(pr(t, 25.9, 26.9));                       // grow from grid centre tile
    const L = EZ.inout(pr(t, 31.0, 31.7));                       // to left layout
    const dim = EZ.inout(pr(t, 28.75, 29.1)) * (1 - L);
    const x = lerp(lerp(718, 960, g), 650, L), y = lerp(lerp(514, 480, g), 430, L);
    const s = lerp(lerp(372 / 1440, 1, g), 1000 / 1440, L);
    place(hero, { x, y, s, o: 1 - .75 * pr(t, 39.4, 40.1) });
    hero.style.filter = `brightness(${(1 - .78 * dim).toFixed(3)})${dim > .01 ? ` blur(${(4 * dim).toFixed(1)}px)` : ''}`;
    // scan sweeps per review note
    let sp = -1; NOTE.forEach(n => { const q = pr(t, n[1] - .15, n[1] + .55); if (q > 0 && q < 1) sp = q; });
    scan.style.opacity = sp >= 0 ? Math.sin(sp * Math.PI) : 0; scan.style.left = (Math.max(0, sp) * 100) + '%';
    wordsAt(end, t, { out: 30.95 });
    show(board, t, 29.3, { k: 'pop', out: 30.95 });
    show(vs, t, 31.4, { k: 'up', out: 33.0 });
    show(ring, t, 33.1, { k: 'pop', out: 38.35 });
    const rp = EZ.inout(pr(t, 33.15, 34.3)); rc.setAttribute('stroke-dashoffset', (678.6 * (1 - rp)).toFixed(1)); rt.textContent = String(Math.round(rp * 5)).padStart(2, '0') + ':00';
    show(rpt, t, 33.8, { k: 'left', out: 38.35 });
    notes.forEach((n, i) => show(n, t, NOTE[i][1], { k: 'right', dist: 80, out: 38.35 }));
    wordsAt(acc, t, { out: 38.35 });
    show(prev, t, 38.5, { k: 'right', dist: 300, out: 40.15 }); setFrame(prevImg, seqAt('prev', 210, 30, t, 38.5, false));
    camAt(cam, t, { x: 1790, y: 190, o: EZ.out(pr(t, 26.0, 26.5)) * (1 - pr(t, 40.1, 40.4)), s: .72 });
    raceAt(R, t, .7);
  };
  sc.cam = t => { const [sx, sy] = shake(t, 29.0, .35, 12), [sx2, sy2] = shake(t, 30.3, .35, 12); return { x: 960, y: 540, sx: sx + sx2, sy: sy + sy2, z: 1 + .02 * EZ.out(pr(t, 31.6, 38.5)) }; };
  S(25.9, 'whoosh', .8); S(26.9, 'shine', .5); S(28.8, 'powerdown', .35); S(29.0, 'hit', 1); S(29.3, 'stamp', .6); S(30.3, 'hit', .9);
  S(31.0, 'whoosh', .5); S(31.4, 'card', .5); S(33.1, 'pop', .5); S(33.15, 'fill', .4, 0, { d: 1.1 }); S(34.3, 'ding', .5);
  NOTE.forEach((n, i) => { S(n[1] - .15, 'swipe', .35); S(n[1], 'check', .5, .5, { n: i }); }); S(37.7, 'hit', .8); S(38.5, 'swipe', .6, .6);
})();
