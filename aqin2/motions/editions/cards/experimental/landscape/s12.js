(() => {
  const sc = new Scene(73.25, 82.0, '#0A0A0A', { grid: 'gridD', trans: 'circle', td: .5, tc: '#0A0A0A', cx: 960, cy: 540 });
  const T = tags(sc, aText("u12p1"), '', true);
  const t1 = words(sc.el, [{ h: aText("u12p2"), t: 73.3 }], 146, 150, 'h2', { style: 'color:#fff' });
  const t2 = words(sc.el, [{ h: aText("u12p3"), t: 74.2 }, { h: '<span style="color:#6d9bff">AQINFIELDu12p4END</span>', t: 74.9 }], 146, 260, 'h1', { style: 'color:#fff' });
  const cm = [[aText("u12p5"), packNumber('s12.like_1', 328)], [aText("u12p6"), packNumber('s12.like_2', 215)], [aText("u12p7"), packNumber('s12.like_3', 196)]];
  const ce = cm.map((c, i) => mk(sc.el, `<div class="dcard" style="width:760px;height:120px"><div style="position:absolute;left:22px;top:30px;width:60px;height:60px;border-radius:50%;background:${['#ff7eb3', '#6d9bff', '#ffb347'][i]}"></div><div style="position:absolute;left:104px;top:26px;font-size:30px">${c[0]}</div><div class="mono" style="position:absolute;left:104px;bottom:20px;font-size:19px;color:#777">♥ <span class="lk">${c[1]}</span></div></div>`, 146, 440 + i * 140));
  const myth = words(sc.el, [{ h: aText("u12p8"), t: 75.8 }, { h: aText("u12p9"), t: 77.3 }], 146, 170, 'h2', { style: 'color:#fff' });
  const m2 = mk(sc.el, `<div style="position:relative;font-size:150px;font-weight:700;letter-spacing:-5px;color:#fff">AQINFIELDu12p10END<div class="st" style="position:absolute;left:-10px;top:52%;height:14px;width:0;background:#E5484D;border-radius:7px"></div></div>`, 146, 300);
  const stl = m2.querySelector('.st');
  const stamp = mk(sc.el, `<div class="pill" style="background:#E5484D;color:#fff;font-size:44px;font-weight:700;padding:10px 34px">AQINFIELDu12p11END</div>`, 1180, 540, { ax: .5, ay: .5 });
  // outro
  const end = mk(sc.el, `<div style="width:1920px;height:1080px;background:var(--paper);position:relative;overflow:hidden"><div class="grid"></div></div>`, 0, 0);
  const ew = words(end.firstChild, [{ h: 'AQINFIELDu12p12END&nbsp;', t: 79.55 }, { h: 'AQINFIELDu12p13END&nbsp;', t: 79.8 }, { h: '<span class="acc">AQINFIELDu12p14END</span>', t: 80.1 }], 146, 380, 'h1');
  const eb = words(end.firstChild, [{ h: aText("u12p15"), t: 80.95 }], 146, 520, 'h2', { style: 'color:var(--g1)' });
  const cam = camCard(end.firstChild, 420, 746);
  const wave = img(end.firstChild, 'c_a.png', 1180, 1130, 560);
  const bird = img(end.firstChild, 'b_fly.png', 0, 0, 170);
  sc.update = t => {
    T(t);
    wordsAt(t1, t, { out: 75.6 }); wordsAt(t2, t, { out: 75.6 });
    ce.forEach((e, i) => { show(e, t, 74.0 + i * .3, { k: 'left', out: 75.6 }); e.querySelector('.lk').textContent = Math.round(Math.max(0, cm[i][1] - 40) + Math.min(40, cm[i][1]) * pr(t, 74.4, 75.5)); });
    wordsAt(myth, t, { out: 79.3 }); show(m2, t, 77.6, { k: 'up', out: 79.3 });
    stl.style.width = (EZ.expo(pr(t, 78.45, 78.75)) * 104) + '%';
    show(stamp, t, 78.55, { k: 'slam', d: .3, r: -8, out: 79.3 });
    const ep = EZ.expo(pr(t, 79.3, 79.85)); place(end, { o: pr(t, 79.3, 79.32), x: 0, y: (1 - ep) * 1080 });
    wordsAt(ew, t); wordsAt(eb, t);
    camAt(cam, t, { x: 1560, y: 520, o: pr(t, 79.5, 79.8), s: .9 + .1 * EZ.spring(pr(t, 79.5, 80.1)) });
    const w = hopIn(t, 80.9); place(wave, { o: w.o, s: w.s, x: 1180, y: 1130 + w.y });
    const bf = pr(t, 80.6, 81.9); place(bird, { o: bf > 0 && bf < 1 ? 1 : 0, x: 1900 - bf * 800, y: 260 - Math.sin(bf * Math.PI) * 80 });
  };
  sc.cam = t => { const s = shake(t, 78.55, .35, 14); return { x: 960, y: 540, z: 1, sx: s[0], sy: s[1] }; };
  S(73.25, 'whoosh', .7); S(73.3, 'tick', .4); [74.0, 74.3, 74.6].forEach((tt, i) => S(tt, 'msg', .6, -.5)); S(74.9, 'pop', .6); S(75.8, 'tick', .4); S(77.3, 'tick', .4); S(77.6, 'card', .5);
  S(78.45, 'slash', .8); S(78.55, 'stamp', 1.1); S(79.3, 'swoosh', .8); S(79.55, 'tick', .3); S(80.1, 'ding', .6); S(80.6, 'flap', .7, .5); S(80.9, 'pop', .6); S(80.95, 'chirp', .8, .3);
})();
