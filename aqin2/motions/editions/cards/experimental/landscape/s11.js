(() => {
  const sc = new Scene(69.6, 73.25, 'var(--paper)', { grid: 'grid', trans: 'wipe', td: .45, tc: '#F7F7F5' });
  const T = tags(sc, aText("u11p1"));
  const rc = [[aText("u11p2"), aText("u11p3")], [aText("u11p4"), aText("u11p5")], [aText("u11p6"), aText("u11p7")], [aText("u11p8"), aText("u11p9")]];
  const re = rc.map((r, i) => mk(sc.el, `<div class="card" style="width:390px;height:210px"><div class="lb">// ${String(i + 1).padStart(2, '0')}</div><div class="ck" style="position:absolute;right:22px;top:18px;width:36px;height:36px;border-radius:50%;border:2px solid var(--line);display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:22px"></div><div style="position:absolute;left:24px;top:70px;font-size:56px;font-weight:600">${r[0]}</div><div style="position:absolute;left:24px;bottom:22px;font-size:22px;color:var(--g1)">${r[1]}</div></div>`, 146 + i * 412, 250));
  const TT = [69.9, 70.3, 70.7, 71.1];
  const k = mk(sc.el, `<div class="tag" style="font-size:26px">// AQINFIELDu11p10END</div>`, 146, 600);
  const big = words(sc.el, [{ h: 'AQINFIELDu11p11END&nbsp;', t: 72.0 }, { h: '<span class="acc" style="font-size:220px;font-weight:700;letter-spacing:-8px">AQINFIELDu11p12END</span>', t: 72.3, k: 'slam', d: .45 }], 146, 650, 'h1', { style: 'display:flex;align-items:baseline;font-size:120px' });
  sc.update = t => {
    T(t);
    re.forEach((e, i) => { show(e, t, TT[i], { k: 'up' }); const c = pr(t, TT[i] + .25, TT[i] + .4), ck = e.querySelector('.ck'); ck.style.background = c > 0 ? 'var(--blue)' : ''; ck.style.borderColor = c > 0 ? 'var(--blue)' : 'var(--line)'; ck.textContent = c > 0 ? '✓' : ''; ck.style.transform = `scale(${c > 0 ? EZ.spring(c) : 1})`; });
    show(k, t, 69.7, { k: 'up' }); wordsAt(big, t);
  };
  sc.cam = t => { const s = shake(t, 72.3, .3, 10); return { x: 960, y: 540, z: 1 + .03 * EZ.out(pr(t, 72.3, 73.25)), sx: s[0], sy: s[1] }; };
  S(69.6, 'swoosh', .6); TT.forEach((tt, i) => { S(tt, 'card', .45, -.6 + i * .4); S(tt + .25, 'check', .7, -.6 + i * .4, { n: i }); }); S(72.0, 'tick', .4); S(72.3, 'hit', 1.1); S(72.35, 'shine', .6);
})();
