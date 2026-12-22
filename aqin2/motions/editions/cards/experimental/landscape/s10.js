(() => {
  const sc = new Scene(63.0, 69.6, 'var(--blue)', { grid: 'gridB', trans: 'circle', td: .5, tc: accent, cx: 1560, cy: 700 });
  const T = tags(sc, aText("u10p1"));
  const t1 = words(sc.el, [{ h: aText("u10p2"), t: 63.0 }, { h: aText("u10p3"), t: 64.1 }], 146, 150, 'h2', { style: 'color:#fff' });
  const made = [aText("u10p4"), aText("u10p5"), aText("u10p6"), aText("u10p7"), aText("u10p8"), aText("u10p9")];
  const me = made.map((m, i) => mk(sc.el, `<div class="card" style="width:250px;height:130px;border:none"><div class="lb">// made ${String(i + 1).padStart(2, '0')}</div><div style="position:absolute;left:22px;bottom:18px;font-size:36px;font-weight:600">${m}</div></div>`, 146 + (i % 3) * 270, 330 + Math.floor(i / 3) * 150));
  // balance: create vs game
  const t2 = words(sc.el, [{ h: aText("u10p10"), t: 65.5 }, { h: aText("u10p11"), t: 66.3 }], 146, 150, 'h2', { style: 'color:#fff' });
  const bal = mk(sc.el, `<div style="position:relative;width:900px;height:420px">
     <div style="position:absolute;left:446px;top:90px;width:8px;height:320px;background:rgba(255,255,255,.6);border-radius:4px"></div>
     <div class="beam" style="position:absolute;left:50px;top:84px;width:800px;height:10px;border-radius:5px;background:#fff;transform-origin:50% 50%"></div>
     <div class="pl" style="position:absolute"><div class="card" style="width:260px;height:120px;border:none"><div class="lb">AQINFIELDu10p12END</div><div style="position:absolute;left:22px;bottom:16px;font-size:44px;font-weight:600;color:var(--blue)">AQINFIELDu10p14END</div></div></div>
     <div class="pr" style="position:absolute"><div class="card" style="width:260px;height:120px;border:none;opacity:.8"><div class="lb">AQINFIELDu10p13END</div><div style="position:absolute;left:22px;bottom:16px;font-size:44px;font-weight:600">AQINFIELDu10p15END</div></div></div></div>`, 146, 380);
  const beam = bal.querySelector('.beam'), pl = bal.querySelector('.pl'), prr = bal.querySelector('.pr');
  // feedback metrics
  const t3 = words(sc.el, [{ h: aText("u10p16"), t: 67.37 }, { h: '<span style="background:#fff;color:var(--blue);border-radius:18px;padding:0 16px">AQINFIELDu10p17END</span>', t: 68.4, k: 'pop' }], 146, 150, 'h2', { style: 'color:#fff' });
  const st = [[aText("u10p18"), packNumber('s10.metric_1_value', 12480)], [aText("u10p19"), packNumber('s10.metric_2_value', 864)], [aText("u10p20"), packNumber('s10.metric_3_value', 2315)]];
  const se = st.map((s, i) => mk(sc.el, `<div class="card" style="width:500px;height:200px;border:none"><div class="lb">// ${s[0]}</div><div class="v" style="position:absolute;left:24px;bottom:22px;font-size:90px;font-weight:600;letter-spacing:-3px;color:var(--blue)">+0</div></div>`, 146 + i * 530, 420));
  const bird = img(sc.el, 'b_squawk.png', 1650, 980, 300);
  const bub = mk(sc.el, `<div class="bubble" style="border:none">AQINFIELDu10p21END</div>`, 1560, 640, { ax: .5, ay: .5 });
  sc.update = t => {
    T(t);
    wordsAt(t1, t, { out: 65.3 });
    me.forEach((m, i) => show(m, t, 63.2 + i * .2, { k: 'pop', out: 65.3 }));
    wordsAt(t2, t, { out: 67.2 }); show(bal, t, 65.5, { k: 'up', out: 67.2 });
    const tl = -12 * EZ.spring(pr(t, 66.3, 67.1)), r = tl * Math.PI / 180;
    beam.style.transform = `rotate(${tl}deg)`;
    pl.style.transform = `translate(${450 - 340 * Math.cos(r) - 130}px,${89 - 340 * Math.sin(r) + 16}px)`;
    prr.style.transform = `translate(${450 + 340 * Math.cos(r) - 130}px,${89 + 340 * Math.sin(r) + 16}px)`;
    wordsAt(t3, t);
    se.forEach((e, i) => { show(e, t, 67.5 + i * .2, { k: 'up' }); e.querySelector('.v').textContent = '+' + fmt(counter(t, 67.7 + i * .2, 69.2, 0, st[i][1])); });
    const bh = hopIn(t, 66.35); place(bird, { o: bh.o, s: bh.s, x: 1650 + 6 * Math.sin(t * 5), y: 980 + bh.y, sx: -1 });
    show(bub, t, 66.45, { k: 'pop', out: 67.5 });
  };
  sc.cam = t => ({ x: 960, y: 540, z: 1 });
  S(62.95, 'whoosh', .7); made.forEach((m, i) => S(63.2 + i * .2, 'pop', .45, -.6 + (i % 3) * .5)); S(65.5, 'card', .5); S(66.3, 'creak', .6, 0, { d: .7 }); S(66.35, 'squawk', .8, .6); S(67.1, 'thud', .7);
  S(67.5, 'card', .5); S(67.7, 'counter', .45, 0, { d: 1.5 }); S(68.4, 'pop', .8); S(69.2, 'coin', .7, .4);
})();
