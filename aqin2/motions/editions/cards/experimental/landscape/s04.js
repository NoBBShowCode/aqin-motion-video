(() => {
  const sc = new Scene(20.67, 28.37, 'var(--paper)', { grid: 'grid', trans: 'flash', td: .35, fa: 1 });
  const T = tags(sc, aText("u4p1"));
  const hello = mk(sc.el, `<div style="font-family:-apple-system,'PingFang SC',sans-serif;font-weight:300;font-style:italic;font-size:280px;color:var(--ink);line-height:1">AQINFIELDu4p2END</div>`, 960, 460, { ax: .5, ay: .5 });
  const ten = mk(sc.el, `<div style="text-align:center"><div class="mono" style="font-size:26px;color:var(--g1)">// AQINFIELDu4p3END</div></div>`, 960, 700, { ax: .5, ay: .5 });
  const cam = camCard(sc.el, 400, 711);
  // migration timeline: 4 devices, one account card travels through
  const yrs = [[aText("u4p4"), aText("u4p8")], [aText("u4p5"), aText("u4p9")], [aText("u4p6"), aText("u4p10")], [aText("u4p7"), aText("u4p11")]];
  const ms = yrs.map((y, i) => mk(sc.el, `<div style="text-align:center;width:280px"><img src="assets/x_macbook.png" style="width:240px;filter:drop-shadow(0 16px 20px rgba(0,0,0,.14))"><div style="font-size:44px;font-weight:600;letter-spacing:-1px;margin-top:6px">${y[0]}</div><div class="mono" style="font-size:20px;color:var(--g1)">${y[1]}</div></div>`, 190 + i * 310, 610, { ax: .5, ay: .5 }));
  const line = mk(sc.el, `<div style="width:930px;height:4px;background:var(--line);border-radius:2px"><div class="f" style="height:100%;width:0;background:var(--blue);border-radius:2px"></div></div>`, 190, 640, { ay: .5 });
  const lf = line.querySelector('.f');
  const acct = mk(sc.el, `<div class="card" style="width:240px;padding:18px 20px;border:2px solid var(--blue);box-shadow:0 16px 36px rgba(36,98,234,.25)"><div class="mono" style="font-size:17px;color:var(--g1)">// AQINFIELDu4p12END</div><div style="font-size:30px;font-weight:600;margin-top:4px">AQINFIELDu4p13END</div><div class="mono" style="font-size:17px;color:var(--blue);margin-top:4px">AQINFIELDu4p14END</div></div>`, 0, 0, { ax: .5, ay: .5 });
  const t1 = words(sc.el, [{ h: aText("u4p15"), t: 23.8 }], 146, 150, 'h2');
  const t2 = words(sc.el, [{ h: aText("u4p16"), t: 25.5 }, { h: '<span class="acc">AQINFIELDu4p17END</span>', t: 25.8 }], 146, 260, 'h1');
  const mig = mk(sc.el, `<div class="pill" style="background:#0A0A0A;color:#fff;font-size:26px">AQINFIELDu4p18END</div>`, 146, 930);
  const bird = img(sc.el, 'b_fly.png', 0, 0, 150);
  sc.update = t => {
    T(t);
    const h = pr(t, 20.8, 22.2);
    place(hello, { o: clamp(h * 4) * (1 - pr(t, 23.4, 23.7)), s: .96 + .04 * EZ.out(h), blur: (1 - EZ.out(h)) * 12 * 0 });
    hello.firstChild.style.clipPath = `inset(0 ${(100 - h * 100).toFixed(1)}% 0 0)`;
    show(ten, t, 21.4, { k: 'up', out: 23.4 });
    wordsAt(t1, t); wordsAt(t2, t);
    const L = EZ.inout(pr(t, 24.3, 27.3)); lf.style.width = (L * 100) + '%'; place(line, { o: pr(t, 24.0, 24.3) });
    ms.forEach((m, i) => show(m, t, 24.0 + i * .18, { k: 'up' }));
    // account card hops above each device as the line reaches it
    const seg = L * 3, i0 = Math.min(2, Math.floor(seg)), f = seg - i0;
    const ax = 190 + (i0 + EZ.inout(clamp(f))) * 310, ay = 540 - Math.sin(clamp(f) * Math.PI) * 60;
    place(acct, { o: pr(t, 24.3, 24.6), x: t < 24.3 ? 190 : ax, y: t < 24.3 ? 540 : ay });
    show(mig, t, 26.6, { k: 'up' });
    camAt(cam, t, { x: 1620, y: 560, o: pr(t, 23.6, 23.9), s: .9 + .1 * EZ.spring(pr(t, 23.6, 24.2)) });
    // parrot flies across as the account migrates
    const bf = pr(t, 24.5, 27.4); place(bird, { o: bf > 0 && bf < 1 ? 1 : 0, x: 100 + bf * 1100, y: 900 - Math.sin(bf * Math.PI * 3) * 20, sx: -1 });
  };
  sc.cam = t => ({ x: 960, y: 540, z: t < 23.6 ? 1.06 - .06 * EZ.out(pr(t, 20.67, 23.6)) : 1 });
  S(20.66, 'chime', 1); S(20.8, 'write', .5, 0, { d: 1.4 }); S(21.4, 'tick', .3); S(23.6, 'swoosh', .6, .6); S(23.8, 'tick', .4); S(25.5, 'tick', .4); S(25.8, 'ding', .6);
  [24.0, 24.18, 24.36, 24.54].forEach((tt, i) => S(tt, 'pop', .5, -.6 + i * .3)); S(24.3, 'slide', .5, 0, { d: 3 }); S(24.5, 'flap', .7, -.6); S(26.6, 'pop', .5);
})();
