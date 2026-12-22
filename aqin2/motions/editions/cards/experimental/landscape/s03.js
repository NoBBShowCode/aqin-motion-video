(() => {
  const sc = new Scene(11.9, 20.67, 'var(--paper)', { grid: 'grid', trans: 'wipe', td: .45, tc: '#F7F7F5' });
  const T = tags(sc, aText("u3p1"));
  const cam = camCard(sc.el, 420, 746);
  const g = words(sc.el, [{ h: aText("u3p2"), t: 12.05 }, { h: aText("u3p3"), t: 12.45 }, { h: aText("u3p4"), t: 12.85 }], 146, 170, 'h1');
  const g2 = words(sc.el, [{ h: '<span style="color:var(--g1)">AQINFIELDu3p5END</span>', t: 14.27 }], 146, 300, 'h2');
  // three pain cards as big UI
  const disk = mk(sc.el, `<div class="card" style="width:560px;height:250px"><div class="lb">// AQINFIELDu3p6END</div><div class="ix">01</div>
     <div style="position:absolute;left:26px;right:26px;top:80px;height:34px;border-radius:17px;background:#EEE;overflow:hidden"><div class="f" style="height:100%;width:0;background:#E5484D"></div></div>
     <div class="n" style="position:absolute;left:26px;bottom:28px;font-size:60px;font-weight:600;letter-spacing:-2px">0%</div><div style="position:absolute;right:26px;bottom:38px;font-size:30px;font-weight:600;color:#E5484D">AQINFIELDu3p7END</div></div>`, 146, 430);
  const df = disk.querySelector('.f'), dn = disk.querySelector('.n');
  const crash = mk(sc.el, `<div class="card" style="width:560px;height:250px"><div class="lb">// AQINFIELDu3p8END</div><div class="ix">02</div>
     <div style="position:absolute;left:26px;top:80px;font-size:56px;font-weight:600">AQINFIELDu3p9END</div><div class="mono" style="position:absolute;left:26px;bottom:30px;font-size:24px;color:#E5484D">AQINFIELDu3p10END</div></div>`, 740, 430);
  const re = mk(sc.el, `<div class="card" style="width:560px;height:250px;background:#0A0A0A;border:none;color:#fff"><div class="lb" style="color:#777">// AQINFIELDu3p11END</div><div class="ix">03</div>
     <div style="position:absolute;left:26px;bottom:26px;font-size:130px;font-weight:600;letter-spacing:-4px;line-height:1"><span class="n">1</span><span style="font-size:40px;color:#777">&nbsp;AQINFIELDu3p14END</span></div></div>`, 1334, 430);
  const rn = re.querySelector('.n');
  const waste = mk(sc.el, `<div style="display:flex;align-items:baseline;gap:22px"><div class="mono" style="font-size:26px;color:var(--g1)">// AQINFIELDu3p12END</div><div class="n" style="font-size:170px;font-weight:600;letter-spacing:-6px;color:#E5484D">0</div><div style="font-size:60px;font-weight:600">AQINFIELDu3p13END</div></div>`, 146, 740);
  const wn = waste.querySelector('.n');
  sc.update = t => {
    T(t);
    camAt(cam, t, { x: 1600, y: 540, o: 1 - pr(t, 15.6, 15.9), s: 1 - .1 * EZ.in(pr(t, 15.6, 15.9)) });
    wordsAt(g, t, { out: 15.6 }); wordsAt(g2, t, { out: 15.6 });
    show(disk, t, 15.9, { k: 'up', y: 430 - 130 * EZ.inout(pr(t, 15.9, 16.3)) });
    const d = EZ.out(pr(t, 16.0, 16.8)); df.style.width = (d * packNumber('s03.disk_percent', 99.6)) + '%'; dn.textContent = (d * packNumber('s03.disk_percent', 99.6)).toFixed(1) + '%';
    const sh = shake(t, 16.97, .5, 16); show(crash, t, 16.97, { k: 'up', x: 740 + sh[0], y: 300 });
    show(re, t, 17.87, { k: 'up', y: 300 });
    rn.textContent = Math.round(counter(t, 18.0, 19.375, 1, packNumber('s03.restart_total', 12), x => x));
    show(waste, t, 18.77, { k: 'up' });
    wn.textContent = fmt(counter(t, 18.9, 20.3, 0, packNumber('s03.wasted_hours', 1000)));
  };
  sc.cam = t => { const s = shake(t, 16.97, .4, 8); return { x: 960, y: 540, z: 1, sx: s[0], sy: s[1] }; };
  [12.05, 12.45, 12.85].forEach((tt, i) => S(tt, 'tick', .45, -.3 + i * .3)); S(14.27, 'swipe', .4); S(15.9, 'card', .6, -.6); S(16.0, 'fill_up', .5, -.6, { d: .8 });
  S(16.97, 'crash', 1); S(17.87, 'card', .6, .6); S(18.0, 'counter', .5, .6, { d: 1.4 }); S(18.77, 'thud', .7); S(18.9, 'counter', .45, -.4, { d: 1.4 });
})();
