(() => {
  const sc = new Scene(78.10, 89.70, 'var(--paper)', { grid: 'grid', trans: 'circle', tc: '#F7F7F5', td: .5, cx: 1745, cy: 180 });   // expands out of the small cam
  const T = tags(sc, '// 07 — 一小时');
  const cam = camCard(sc.el, 250, 250, '', true);
  const h = words(sc.el, [{ h: '放在以前，', t: 78.2 }, { h: aText("u7p3"), t: 79.1 }], 146, 150, 'h2');
  const STEPS = [['写稿', 80.3], ['拍摄', 80.75], ['剪辑', 81.15]];
  const bar = mk(sc.el, `<div style="position:relative;width:1628px;height:130px">
     <div class="bb" style="position:absolute;left:0;top:0;height:130px;border-radius:22px;background:#0A0A0A;display:flex;overflow:hidden;width:0">
       <div class="one" style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font:700 44px -apple-system,'PingFang SC';color:#fff;opacity:0">AQINFIELDu7p4END</div>
       ${STEPS.map((s, i) => `<div class="st" style="flex:${[1, 1.2, 2.3][i]};display:flex;align-items:center;justify-content:center;font:600 42px -apple-system,'PingFang SC';color:#fff;border-right:${i < 2 ? '2px solid #333' : '0'};opacity:0">${s[0]}</div>`).join('')}</div>
     <div class="bl mono" style="position:absolute;right:0;top:150px;font-size:36px;font-weight:600;color:#0A0A0A">AQINFIELDu7p8END</div></div>`, 146, 330);
  const one = bar.querySelector('.one'), bb = bar.querySelector('.bb'), sts = [...bar.querySelectorAll('.st')], bl = bar.querySelector('.bl');
  const now = mk(sc.el, `<div style="display:flex;align-items:baseline;gap:26px"><div class="mono" style="font-size:26px;color:#8C8C8C">现在 →</div><div style="font:700 150px -apple-system,'PingFang SC';letter-spacing:-4px;color:var(--blue)">AQINFIELDu7p10END</div></div>`, 146, 560);
  // 24h ring
  const ring = mk(sc.el, `<div style="position:relative;width:520px;height:520px">
     <svg width="520" height="520" viewBox="0 0 520 520" style="position:absolute;inset:0;transform:rotate(-90deg)">
       <circle cx="260" cy="260" r="210" fill="none" stroke="#E7E7E4" stroke-width="54"/>
       <circle class="rw" cx="260" cy="260" r="210" fill="none" stroke="#0A0A0A" stroke-width="54" stroke-dasharray="1319.5" stroke-dashoffset="1319.5"/>
       <circle class="ra" cx="260" cy="260" r="210" fill="none" stroke="#2462EA" stroke-width="64" stroke-dasharray="0 1319.5"/></svg>
     <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center"><div class="mono" style="font-size:22px;color:#8C8C8C">// 每天 24h</div><div style="font:600 50px -apple-system,'PingFang SC'">AI 开发工作</div><div style="font:600 40px -apple-system,'PingFang SC';color:var(--blue)">AQINFIELDu7p13END</div></div></div>`, 1470, 560, { ax: .5, ay: .5 });
  const rw = ring.querySelector('.rw'), ra = ring.querySelector('.ra');
  const work = mk(sc.el, `<div style="position:relative;width:420px;height:747px;border-radius:26px;overflow:hidden;box-shadow:0 30px 80px rgba(0,0,0,.25)"><img style="width:100%;height:100%;object-fit:cover;display:block">
     <div class="mono" style="position:absolute;left:18px;top:16px;background:rgba(10,10,10,.6);color:#fff;font-size:19px;padding:6px 14px;border-radius:30px">// 日常 · AI 开发工作</div></div>`, 640, 520, { ax: .5, ay: .5 });
  const workImg = work.querySelector('img');
  // 6. coding.mov (1.97s) on "工作的日常" 87.47–89.4 — slides in over the right side
  const cod = mk(sc.el, `<div style="position:relative;width:880px;height:495px;border-radius:24px;overflow:hidden;box-shadow:0 40px 100px rgba(0,0,0,.3)"><img style="width:100%;height:100%;object-fit:cover;display:block">
     <div class="mono" style="position:absolute;left:18px;top:16px;background:rgba(10,10,10,.6);color:#fff;font-size:19px;padding:6px 14px;border-radius:30px">// 工作的日常</div></div>`, 1400, 540, { ax: .5, ay: .5 });
  const codImg = cod.querySelector('img');
  const out1 = mk(sc.el, `<div style="font:600 64px -apple-system,'PingFang SC'">每天一小时，输出：</div>`, 146, 330);
  const tg = [['前沿 AI 技术分享', 86.27], ['工作的日常', 87.47]].map((x, i) => mk(sc.el, `<div class="card" style="width:720px;height:150px"><div class="lb">// ${String(i + 1).padStart(2, '0')}</div><div style="position:absolute;left:28px;top:62px;font:600 52px -apple-system,'PingFang SC'">${x[0]}</div></div>`, 146, 470 + i * 176));
  const R = race(sc.el, false);
  sc.update = t => {
    T(t);
    camAt(cam, t, { x: 1745, y: 180, o: EZ.out(pr(t, 78.2, 78.7)), s: .75 });
    wordsAt(h, t, { out: 83.2 });
    show(bar, t, 80.25, { k: 'up', out: 83.2 });
    const g = EZ.out(pr(t, 80.3, 81.8)), cmp = EZ.inout(pr(t, 82.15, 82.9));
    bb.style.width = (1628 * g * (1 - .88 * cmp)) + 'px';
    sts.forEach((e, i) => e.style.opacity = pr(t, STEPS[i][1], STEPS[i][1] + .25) * (1 - cmp));
    bb.style.background = cmp > .5 ? 'var(--blue)' : '#0A0A0A'; one.style.opacity = pr(cmp, .7, 1);
    bl.style.opacity = pr(t, 81.43, 81.7) * (1 - cmp); bl.style.textDecoration = t > 82.0 ? 'line-through' : 'none';
    show(now, t, 82.4, { k: 'slam', out: 83.25 });
    show(ring, t, 83.37, { k: 'pop', out: 87.3 });
    show(work, t, 83.3, { k: 'up', dist: 90, out: 85.05, oy: 60, s: .9 }); setFrame(workImg, seqAt('work', 122, 122 / 2.0, t, 83.3, false));
    show(cod, t, 87.4, { k: 'right', dist: 200, out: 89.45 }); setFrame(codImg, seqAt('coding', 59, 30 * 59 / 30 / 2.0, t, 87.4, false));
    rw.setAttribute('stroke-dashoffset', (1319.5 * (1 - EZ.inout(pr(t, 83.45, 84.6)))).toFixed(1));
    const a = EZ.spring(pr(t, 85.1, 85.7)); ra.setAttribute('stroke-dasharray', `${(1319.5 / 24 * a).toFixed(1)} 1319.5`);
    show(out1, t, 85.2, { k: 'up', out: 89.4 });
    tg.forEach((e, i) => show(e, t, [86.27, 87.47][i], { k: 'left', out: 89.4 }));
    raceAt(R, t);
  };
  sc.cam = t => ({ x: 960, y: 540, z: 1 + .02 * EZ.out(pr(t, 78, 89)) });
  S(78.1, 'whoosh', .6); STEPS.forEach(s => S(s[1], 'pop', .5)); S(81.43, 'tick', .5); S(82.0, 'slash', .5); S(82.15, 'suck', .6, 0, { d: .8 }); S(82.4, 'hit', .9);
  S(83.37, 'pop', .6); S(83.37, 'card', .5, -.2); S(83.45, 'fill', .35, 0, { d: 1.1 }); S(87.4, 'swipe', .6, .5); S(85.1, 'ding', .7); S(86.27, 'card', .5, -.4); S(87.47, 'card', .5, -.4);
})();
