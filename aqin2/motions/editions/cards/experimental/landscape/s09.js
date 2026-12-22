(() => {
  const sc = new Scene(59.9, 63.0, 'var(--paper)', { grid: 'grid', trans: 'flash', td: .3, fa: .6 });
  const T = tags(sc, aText("u9p1"));
  const t1 = words(sc.el, [{ h: 'AQINFIELDu9p2END&nbsp;', t: 59.95 }, { h: '<span class="acc">AQINFIELDu9p3END</span>', t: 60.2 }, { h: '&nbsp;AQINFIELDu9p4END&nbsp;', t: 60.6 }, { h: '<span class="acc">AQINFIELDu9p5END</span>', t: 61.0 }], 146, 150, 'h1');
  const win = mk(sc.el, `<div class="card" style="width:1100px;height:520px;background:#0E0E0E;border:none;overflow:hidden">
     <div style="height:54px;background:#1c1c1c;display:flex;align-items:center;gap:10px;padding:0 20px"><i style="width:14px;height:14px;border-radius:50%;background:#ff5f57;display:block"></i><i style="width:14px;height:14px;border-radius:50%;background:#febc2e;display:block"></i><i style="width:14px;height:14px;border-radius:50%;background:#28c840;display:block"></i><span class="mono tab" style="margin-left:20px;font-size:18px;color:#999"></span></div>
     <div class="tx term" style="background:transparent;font-size:28px;padding:30px 34px"></div></div>`, 146, 330);
  const tx = win.querySelector('.tx'), tab = win.querySelector('.tab');
  const L = [[60.3, aText("u9p8"), '#fff'], [60.8, '  AQINFIELDu9p9END', '#6d9bff'], [61.2, aText("u9p10"), '#fff'], [61.9, '  AQINFIELDu9p11END', '#6d9bff'], [62.3, '  AQINFIELDu9p12END', '#6d9bff']];
  const kid = img(sc.el, 'p_typing_excited.png', 1560, 1000, 560);
  sc.update = t => {
    T(t);
    wordsAt(t1, t); show(win, t, 60.0, { k: 'up' });
    tab.textContent = t > 61.0 ? aText("u9p7") : aText("u9p6");
    tx.innerHTML = L.filter(l => t >= l[0]).map(l => `<div style="color:${l[2]}">${l[2] === '#fff' ? l[1].slice(0, Math.floor(pr(t, l[0], l[0] + .5) * l[1].length)) : l[1]}</div>`).join('') + (Math.floor(t * 2.5) % 2 ? '<span style="color:#fff">▍</span>' : '');
    const k = hopIn(t, 60.4); place(kid, { o: k.o, s: k.s * breathe(t), x: 1560, y: 1000 + k.y });
  };
  sc.cam = t => ({ x: 960, y: 540, z: 1 + .02 * pr(t, 59.9, 63) });
  S(59.95, 'tick', .4); S(60.2, 'pop', .6); S(61.0, 'pop', .6); S(60.3, 'type', .6, -.3, { d: .5 }); S(60.8, 'ding', .5); S(61.2, 'type', .6, -.3, { d: .6 }); S(61.9, 'ding', .5); S(62.3, 'ding', .6); S(60.4, 'pop', .5, .6);
})();
