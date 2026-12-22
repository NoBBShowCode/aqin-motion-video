(() => {
  const sc = new Scene(69.40, 78.10, 'var(--blue)', { grid: 'gridB', trans: 'wipe', tc: '#2462EA' });
  const T = tags(sc, '// 06 — 快车道');
  const cam = camCard(sc.el, 250, 250, '', true);
  const h = words(sc.el, [{ h: aText("u6p2"), t: 69.45 }, { h: '迭代速度', t: 70.2 }], 146, 140, 'h2', { style: 'color:#fff' });
  // release timeline, ticks getting denser
  const TICKS = [0, .22, .38, .5, .6, .68, .75, .8, .85, .89, .92, .95, .97, .99];
  const tlx = mk(sc.el, `<div style="position:relative;width:1628px;height:120px"><div style="position:absolute;left:0;right:0;top:58px;height:3px;background:rgba(255,255,255,.35)"></div>
     ${TICKS.map((p, i) => `<div class="tk" style="position:absolute;left:${p * 100}%;top:40px;width:4px;height:40px;background:#fff;border-radius:2px;opacity:0"></div>`).join('')}
     <div class="mono" style="position:absolute;left:0;top:92px;font-size:18px;color:rgba(255,255,255,.7)">AQINFIELDu6p4END</div><div class="mono" style="position:absolute;right:0;top:92px;font-size:18px;color:#fff">NOW</div></div>`, 146, 270);
  const tks = [...tlx.querySelectorAll('.tk')];
  // highway lanes
  const LN = [[aText("u6p6"), '#fff', '#2462EA', .82], ['对比组 B', 'rgba(255,255,255,.2)', '#fff', .64], ['对比组 C', 'rgba(255,255,255,.2)', '#fff', .55]];
  const hw = mk(sc.el, `<div style="position:relative;width:1628px;height:330px;overflow:hidden;border-radius:22px;background:rgba(10,10,10,.22)">
     <div class="sl" style="position:absolute;inset:0"></div>
     ${LN.map((l, i) => `<div style="position:absolute;left:0;right:0;top:${20 + i * 104}px;height:84px;border-bottom:2px dashed rgba(255,255,255,.18)"></div>
       <div class="car" style="position:absolute;left:0;top:${30 + i * 104}px;height:64px;border-radius:32px;padding:0 28px;display:flex;align-items:center;gap:12px;background:${l[1]};color:${l[2]};font:600 30px -apple-system,'PingFang SC';white-space:nowrap">${i === 0 ? '<span class="mono" style="font-size:22px">▶▶</span>' : '<span class="mono" style="font-size:22px">▶</span>'}${l[0]}</div>`).join('')}</div>`, 146, 420);
  const cars = [...hw.querySelectorAll('.car')], slEl = hw.querySelector('.sl');
  for (let i = 0; i < 26; i++) { const d = document.createElement('div'); d.style.cssText = `position:absolute;top:${(i * 53) % 330}px;height:2px;width:${120 + (i * 71) % 260}px;background:rgba(255,255,255,.5);border-radius:1px`; d._k = i; slEl.appendChild(d); }
  const sls = [...slEl.children];
  const fast = words(sc.el, [{ h: 'AI + 内容创作，', t: 73.43 }, { h: '驶入快车道。', t: 74.87, k: 'slam' }], 146, 790, 'h2', { style: 'color:#fff' });
  // account switch
  const acct = mk(sc.el, `<div style="width:1180px;background:#fff;border-radius:34px;padding:40px 46px 36px;box-shadow:0 40px 100px rgba(0,0,0,.35)">
     <div style="display:flex;align-items:center;gap:34px">
       <img src="assets/presenter.png" style="width:170px;height:170px;border-radius:50%;object-fit:cover;box-shadow:0 0 0 6px #fff,0 0 0 9px #2462EA">
       <div style="flex:1"><div class="mono" style="font-size:20px;color:#8C8C8C">// 第一时间 · 启动</div>
         <div style="font:700 76px -apple-system,'PingFang SC';letter-spacing:-1.5px;line-height:1.1">AQINFIELDu6p12END<span style="color:var(--blue)">AQINFIELDu6p13END</span></div>
         <div style="font:500 27px -apple-system,'PingFang SC';color:#3a3a3a;margin-top:6px">AQINFIELDu6p14END</div></div>
       <div class="sw" style="width:130px;height:74px;border-radius:37px;background:#E7E7E4;position:relative;flex:none"><div class="kn" style="position:absolute;top:7px;left:7px;width:60px;height:60px;border-radius:50%;background:#fff;box-shadow:0 4px 12px rgba(0,0,0,.25)"></div></div></div>
     <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-top:34px">
       ${[['开始时间', '第 <b class="sv0">0</b> 天'], ['消耗时间', '<b class="sv1">0</b> 小时'], ['粉丝数', '<b class="sv2">0</b>'], ['收入', '¥ <b class="sv3">0</b>']].map(([k, v], i) => `<div class="stc" style="background:#F4F4F2;border-radius:20px;padding:18px 22px;opacity:0"><div class="mono" style="font-size:19px;color:#8C8C8C">// ${k}</div><div style="font:600 46px -apple-system,'PingFang SC';margin-top:4px;color:${i === 2 ? 'var(--blue)' : '#0A0A0A'}">${v}</div></div>`).join('')}</div></div>`, 960, 560, { ax: .5, ay: .5 });
  const stc = [...acct.querySelectorAll('.stc')], sv = [0, 1, 2, 3].map(i => acct.querySelector('.sv' + i));
  const sw = acct.querySelector('.sw'), kn = acct.querySelector('.kn');
  const R = race(sc.el);
  sc.update = t => {
    T(t);
    camAt(cam, t, { x: 1745, y: 180, o: window.MACRO_IS_OPENING_SCENE ? 1 : EZ.out(pr(t, 69.5, 70)), s: .75 });
    wordsAt(h, t, { out: 75.75 });
    show(tlx, t, 69.6, { k: 'up', out: 75.75 });
    tks.forEach((e, i) => { const x = pr(t, 70.2 + i * .06 * (1 - i / 20), 70.35 + i * .06 * (1 - i / 20)); e.style.opacity = x; e.style.transform = `scaleY(${.3 + .7 * EZ.spring(x)})`; });
    show(hw, t, 70.95, { k: 'up', dist: 60, out: 75.75 });
    const sp = 1 + 5 * EZ.in(pr(t, 73.4, 74.9));
    cars.forEach((c, i) => {
      const p = i === 0 ? EZ.out(pr(t, 71.0, 72.2)) * LN[0][3] : EZ.out(pr(t, 71.0 + i * .5, 72.3 + i * .5)) * LN[i][3] + (i ? pr(t, 72.3, 73.4) * .08 : 0);
      c.style.transform = `translateX(${(p * 1628 - (i === 0 ? 400 : 260)) + Math.sin(t * 9 + i) * 2}px)`;
    });
    sls.forEach(d => { const L = 1628 + 400; const x = L - (((t - 70) * 380 * sp + d._k * 181) % L); d.style.transform = `translateX(${x - 300}px)`; d.style.opacity = .15 + .6 * pr(t, 73.4, 74.9); });
    wordsAt(fast, t, { out: 75.75 });
    show(acct, t, 75.85, { k: 'pop' });
    stc.forEach((e, i) => { const x = pr(t, 76.4 + i * .18, 76.75 + i * .18); e.style.opacity = x; e.style.transform = `translateY(${(1 - EZ.expo(x)) * 24}px)`; });
    sv[0].textContent = Math.round(counter(t, 76.4, 77.0, 0, 14)); sv[1].textContent = Math.round(counter(t, 76.6, 77.2, 0, 8)); sv[2].textContent = Math.round(counter(t, 76.8, 77.7, 0, 30)); sv[3].textContent = String(0);
    const on = EZ.spring(pr(t, 77.0, 77.45)); kn.style.left = (7 + 56 * on) + 'px'; sw.style.background = on > .5 ? '#28c840' : '#E7E7E4';
    raceAt(R, t);
  };
  sc.cam = t => { const [sx, sy] = shake(t, 74.87, .35, 10); return { x: 960, y: 540, sx, sy, z: 1 + .02 * EZ.in(pr(t, 73.4, 75.7)) }; };
  S(69.4, 'whoosh', .7); for (let i = 0; i < 14; i++) S(70.2 + i * .06 * (1 - i / 20), 'tick', .25, -.8 + i * .12);
  S(70.95, 'slide', .5, 0, { d: .9 }); S(71.0, 'whoosh', .5, .5); S(71.5, 'whoosh', .4, -.3); S(73.4, 'rise_s', .8); S(73.5, 'ff', .5, 0, { d: 1.4 });
  S(74.87, 'hit', .9); S(75.85, 'pop', .7); [0, 1, 2, 3].forEach(i => S(76.4 + i * .18, 'tick', .4, -.5 + i * .33)); S(76.8, 'counter', .35, 0, { d: .9 }); S(77.0, 'click', 1); S(77.05, 'ding', .7);
})();
