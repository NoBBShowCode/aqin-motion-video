(() => {
  const sc = new Scene(44.53, 55.67, 'var(--paper)', { grid: 'grid', trans: 'wipe', td: .45, tc: '#F7F7F5' });
  const T = tags(sc, aText("u7p1"));
  const t1 = words(sc.el, [{ h: aText("u7p2"), t: 44.6 }], 146, 150, 'h2');
  const t2 = words(sc.el, [{ h: aText("u7p3"), t: 45.4 }, { h: '<span class="acc">AQINFIELDu7p4END</span>', t: 45.75, k: 'pop' }], 146, 260, 'h1');
  // release timeline
  const tl = mk(sc.el, `<div style="position:relative;width:1628px;height:300px">
     <div style="position:absolute;left:0;right:0;top:150px;height:4px;background:var(--line)"></div>
     ${[aText("u7p5"), aText("u7p6"), aText("u7p7"), aText("u7p8"), aText("u7p9"), aText("u7p10")].map((m, i) => `<div style="position:absolute;left:${i * 325.6}px;top:142px;width:2px;height:20px;background:#ccc"></div><div class="mono" style="position:absolute;left:${i * 325.6 - 40}px;top:176px;width:80px;text-align:center;font-size:20px;color:var(--g1)">${m}</div>`).join('')}
     <div class="gap" style="position:absolute;left:0;top:140px;height:24px;width:0;border-radius:12px;background:repeating-linear-gradient(45deg,#E5484D 0 12px,#ff8a8f 12px 24px)"></div>
     <div class="m1" style="position:absolute;left:-10px;top:40px"><div class="pill" style="background:#0A0A0A;color:#fff">AQINFIELDu7p11END</div></div>
     <div class="m2" style="position:absolute;right:-10px;top:40px"><div class="pill" style="background:#fff;border:1.5px solid var(--line)">AQINFIELDu7p12END</div></div>
     <div class="lt" style="position:absolute;left:640px;top:220px;font-size:64px;font-weight:600;color:#E5484D;letter-spacing:-1px">AQINFIELDu7p13END</div></div>`, 146, 420);
  const gap = tl.querySelector('.gap'), m1 = tl.querySelector('.m1'), m2 = tl.querySelector('.m2'), lt = tl.querySelector('.lt');
  // twist: Microsoft
  const tw = mk(sc.el, `<div class="card" style="width:1628px;height:330px;background:#0A0A0A;border:none;color:#fff"><div class="lb" style="color:#777">// AQINFIELDu7p14END</div>
     <div style="position:absolute;left:40px;top:80px;font-size:44px;color:#999">AQINFIELDu7p15END</div>
     <div style="position:absolute;left:40px;top:150px;font-size:120px;font-weight:600;letter-spacing:-3px">AQINFIELDu7p16END<span style="color:#6d9bff">AQINFIELDu7p17END</span><span style="font-size:44px;color:#777;letter-spacing:0">&nbsp;&nbsp;AQINFIELDu7p18END</span></div></div>`, 146, 380);
  const qm = mk(sc.el, `<div style="font-size:200px;font-weight:700;color:#E5484D">?!</div>`, 1640, 560, { ax: .5, ay: .5 });
  // opportunity race: two lanes
  const r0 = words(sc.el, [{ h: aText("u7p19"), t: 52.03 }], 146, 150, 'h2');
  const r1 = words(sc.el, [{ h: aText("u7p20"), t: 53.3 }, { h: '<span style="color:#E5484D">AQINFIELDu7p21END</span>', t: 53.6 }], 146, 260, 'h1');
  const lane = (who, col) => `<div class="card" style="width:1628px;height:150px"><div class="lb">// ${who}</div><div style="position:absolute;left:180px;right:60px;top:74px;height:4px;background:var(--line)"></div><div class="dot" style="position:absolute;left:170px;top:58px;width:36px;height:36px;border-radius:50%;background:${col}"></div><div class="tx" style="position:absolute;right:30px;top:20px;font-size:26px;font-weight:600;color:${col}"></div></div>`;
  const la = mk(sc.el, lane(aText("u7p22"), accent), 146, 470), lb = mk(sc.el, lane(aText("u7p23"), '#E5484D'), 146, 650);
  const r3 = words(sc.el, [{ h: aText("u7p26"), t: 54.27 }, { h: '<span class="hl">AQINFIELDu7p27END</span>', t: 54.6, k: 'pop' }], 146, 860, 'h2');
  const cam = camCard(sc.el, 330, 587);
  sc.update = t => {
    T(t);
    wordsAt(t1, t, { out: 48.5 }); wordsAt(t2, t, { out: 48.5 });
    show(tl, t, 45.3, { k: 'up', out: 48.5 });
    m1.style.transform = `scale(${.4 + .6 * EZ.spring(pr(t, 45.8, 46.4))})`; m1.style.opacity = pr(t, 45.8, 45.9);
    gap.style.width = (EZ.inout(pr(t, 46.9, 48.3)) * 1628) + 'px';
    m2.style.transform = `scale(${.4 + .6 * EZ.spring(pr(t, 48.1, 48.6))})`; m2.style.opacity = pr(t, 48.1, 48.2);
    lt.style.opacity = pr(t, 47.3, 47.5); lt.style.transform = `translateY(${(1 - EZ.expo(pr(t, 47.3, 47.8))) * 30}px)`;
    show(tw, t, 48.6, { k: 'up', out: 51.9 }); show(qm, t, 50.35, { k: 'pop', r: 10, out: 51.9 });
    wordsAt(r0, t); wordsAt(r1, t); wordsAt(r3, t);
    show(la, t, 52.1, { k: 'left' }); show(lb, t, 52.3, { k: 'left' });
    const ra = EZ.inout(pr(t, 52.4, 53.4)); la.querySelector('.dot').style.left = (170 + ra * 1380) + 'px'; la.querySelector('.tx').textContent = ra >= 1 ? aText("u7p24") : '';
    lb.querySelector('.tx').textContent = t > 52.8 ? aText("u7p25") + '.'.repeat(1 + Math.floor(t * 3) % 3) : '';
    lb.querySelector('.dot').style.left = (170 + 8 * Math.sin(t * 8) * (t > 52.8 ? 1 : 0)) + 'px';
    camAt(cam, t, { x: 1640, y: 460, o: pr(t, 44.6, 44.9) * (1 - pr(t, 45.2, 45.4)) });
  };
  sc.cam = t => { const s = shake(t, 50.35, .35, 8); return { x: 960, y: 540, z: 1, sx: s[0], sy: s[1] }; };
  S(44.55, 'swoosh', .6); S(44.6, 'tick', .4); S(45.75, 'pop', .8); S(45.8, 'pop', .6, -.7); S(46.9, 'slide', .6, 0, { d: 1.4 }); S(47.3, 'thud', .7); S(48.1, 'pop', .6, .7);
  S(48.6, 'card', .6); S(50.35, 'record_scratch', .9); S(52.0, 'whoosh', .5); S(52.1, 'swipe', .4, -.5); S(52.3, 'swipe', .4, -.5); S(52.4, 'slide', .5, 0, { d: 1 }); S(53.45, 'ding', .7, .6); S(54.6, 'hit', .9);
})();
