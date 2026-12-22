(() => {
  const sc = new Scene(28.37, 36.8, 'var(--paper)', { grid: 'grid', trans: 'wipe', td: .45, tc: accent });
  const T = tags(sc, aText("u5p1"));
  const cam = camCard(sc.el, 440, 782);
  const nts = [['🔔', '#FF9F0A', aText("u5p2")], ['🔄', '#0A84FF', aText("u5p3")], ['🧹', '#30D158', aText("u5p4")], ['📢', '#FF375F', aText("u5p5")], ['⚙️', '#8E8E93', aText("u5p6")], ['🛡️', '#5E5CE6', aText("u5p7")]];
  const ne = nts.map(n => mk(sc.el, `<div class="notif glass"><div class="ic" style="background:${n[1]}">${n[0]}</div>${n[2]}</div>`, 0, 0, { ax: .5, ay: .5 }));
  const f1 = words(sc.el, [{ h: aText("u5p8"), t: 28.45 }], 146, 200, 'h2', { style: 'color:var(--g1)' });
  const f2 = words(sc.el, [{ h: aText("u5p9"), t: 29.5 }, { h: '<span class="acc">AQINFIELDu5p10END</span>', t: 29.8, k: 'pop' }, { h: aText("u5p11"), t: 30.2 }], 146, 310, 'h1');
  const focus = mk(sc.el, `<div class="pill" style="background:#0A0A0A;color:#fff;font-size:28px">🌙 AQINFIELDu5p12END</div>`, 150, 500);
  // big shots
  const who = [aText("u5p16"), aText("u5p17"), aText("u5p18"), aText("u5p19"), aText("u5p20"), aText("u5p21")];
  const we = who.map((w, i) => mk(sc.el, `<div class="card" style="width:250px;height:140px"><div class="lb">// ${String(i + 1).padStart(2, '0')}</div><div style="position:absolute;left:22px;bottom:18px;font-size:38px;font-weight:600">${w}</div><div style="position:absolute;right:20px;bottom:22px;width:56px;height:36px;border-radius:6px 6px 2px 2px;background:#d8dade;border:3px solid #c7c9ce"></div></div>`, 146 + (i % 3) * 270, 470 + Math.floor(i / 3) * 160));
  const bs = words(sc.el, [{ h: aText("u5p13"), t: 31.27 }], 146, 200, 'h2');
  const bs2 = words(sc.el, [{ h: 'AQINFIELDu5p14END&nbsp;', t: 34.2 * 0 + 32.55 }, { h: '<span class="acc">AQINFIELDu5p15END</span>', t: 32.9, k: 'pop' }], 146, 310, 'h1');
  // pro apps dock
  const apps = [[aText("u5p22"), '#1c1c1e,#3a3a3c', '🎬'], [aText("u5p23"), '#2b2b2b,#4a4a4a', '🎹'], [aText("u5p24"), '#0a84ff,#5ac8fa', '🛠️'], [aText("u5p25"), '#6e3cff,#b388ff', '✨'], [aText("u5p26"), '#0a6cff,#2ac3ff', '📊']];
  const dock = mk(sc.el, `<div class="glass" style="display:flex;gap:22px;padding:22px 26px;border-radius:44px">${apps.map(a => `<div class="ap" style="text-align:center;width:150px"><div class="appic" style="margin:0 auto;background:linear-gradient(135deg,${a[1]})"><span style="font-size:70px">${a[2]}</span></div><div style="font-size:20px;font-weight:600;margin-top:10px">${a[0]}</div></div>`).join('')}</div>`, 146, 850, { ay: .5 });
  const apE = [...dock.querySelectorAll('.ap')];
  const dockT = mk(sc.el, `<div class="mono" style="font-size:24px;color:var(--g1)">// AQINFIELDu5p27END</div>`, 150, 720);
  const blue = mk(sc.el, `<div style="width:1920px;height:1080px;background:var(--blue)"></div>`, 0, 0);
  // attention
  const at1 = words(sc.el, [{ h: aText("u5p28"), t: 34.97 }], 960, 330, 'h2', { ax: .5, style: 'color:#fff' });
  const at2 = words(sc.el, [{ h: aText("u5p29"), t: 35.95 }], 960, 450, 'h2', { ax: .5, style: 'color:rgba(255,255,255,.7)' });
  const at3 = mk(sc.el, `<div style="font-size:300px;font-weight:700;letter-spacing:-12px;color:#fff;line-height:1">AQINFIELDu5p30END</div>`, 960, 700, { ax: .5, ay: .5 });
  sc.update = t => {
    T(t);
    // cam at right; notifications orbit it then dissolve when 专注 pops
    const cx = 1500, cy = 540;
    camAt(cam, t, { x: cx, y: cy, o: 1 - pr(t, 34.7, 34.95), s: 1 });
    ne.forEach((n, i) => {
      const a0 = pr(t, 28.5 + i * .12, 28.9 + i * .12), gone = pr(t, 29.8 + i * .05, 30.25 + i * .05);
      const ang = -Math.PI / 2 + i * Math.PI / 3 + t * .25;
      const R = 430 * (1 + .6 * EZ.in(gone));
      place(n, { x: cx + Math.cos(ang) * R * .95, y: cy + Math.sin(ang) * R * .8, o: EZ.out(a0) * (1 - gone), s: (.8 + .2 * EZ.spring(a0)) * (1 - .2 * gone), blur: gone * 14 });
    });
    wordsAt(f1, t, { out: 31.1 }); wordsAt(f2, t, { out: 31.1 }); show(focus, t, 30.3, { k: 'pop', out: 31.1 });
    wordsAt(bs, t, { out: 34.7 }); wordsAt(bs2, t, { out: 34.7 });
    we.forEach((w, i) => show(w, t, 31.4 + i * .1, { k: 'up', out: 32.25 + 0 * i, od: .25 }));
    show(dock, t, 32.3, { k: 'up', out: 34.7 }); show(dockT, t, 32.4, { k: 'up', out: 34.7 });
    apE.forEach((e, i) => { const hv = Math.max(0, 1 - Math.abs(t - (32.9 + i * .3)) * 3.2); e.style.transform = `translateY(${-30 * hv}px) scale(${1 + .3 * hv})`; });
    // blue circle expands from cam position
    const b = EZ.inout(pr(t, 34.6, 35.2)); place(blue, { o: b > 0 ? 1 : 0, x: 0, y: 0 }); blue.firstChild.style.clipPath = `circle(${(b * 2000).toFixed(0)}px at ${cx}px ${cy}px)`;
    wordsAt(at1, t); wordsAt(at2, t); show(at3, t, 36.1, { k: 'slam', d: .4 });
  };
  sc.cam = t => ({ x: 960, y: 540, z: t > 35.9 ? 1 + .04 * EZ.out(pr(t, 36.1, 36.8)) : 1 });
  S(28.4, 'swoosh', .6); nts.forEach((n, i) => S(28.5 + i * .12, 'notif', .5, .5)); S(29.8, 'pop', .8); S(29.85, 'dissolve', .6, .5, { d: .5 }); S(30.3, 'pop', .5, -.5);
  S(31.27, 'swipe', .4); who.forEach((w, i) => S(31.4 + i * .1, 'tick', .35, -.5 + i * .2)); S(32.9, 'hit', .7); S(32.3, 'card', .5);
  apps.forEach((a, i) => S(32.9 + i * .3, 'dock', .5, -.6 + i * .3)); S(34.6, 'whoosh', .8, .5); S(34.97, 'tick', .4); S(35.95, 'tick', .4); S(36.1, 'hit', 1.1); S(36.15, 'shine', .5);
})();
