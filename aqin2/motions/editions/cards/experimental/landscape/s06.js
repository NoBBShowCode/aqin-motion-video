(() => {
  const sc = new Scene(36.8, 44.53, '#0A0A0A', { grid: 'gridD', trans: 'circle', td: .5, tc: '#0A0A0A' });
  const T = tags(sc, aText("u6p1"), '', true);
  const cam = camCard(sc.el, 300, 300, aText("u6p2"));
  cam.querySelector('img').style.objectPosition = '50% 28%';
  const CX = 960, CY = 600;
  const ag = [[aText("u6p3"), '#5b8cff'], [aText("u6p4"), '#ff7eb3'], [aText("u6p5"), '#ffb347'], [aText("u6p6"), '#3fe0a8'], [aText("u6p7"), '#2fc4ff'], [aText("u6p8"), '#b388ff']];
  const AP = ag.map((a, i) => { const an = Math.PI + i * Math.PI / 5; return [CX + 640 * Math.cos(an), CY + 330 * Math.sin(an) * .95 + (i === 0 || i === 5 ? 0 : 0)]; });
  const svg = mk(sc.el, `<svg width="1920" height="1080">${AP.map((p, i) => `<path class="ln" d="M${CX} ${CY} Q ${(CX + p[0]) / 2} ${CY - 60} ${p[0]} ${p[1]}" stroke="${ag[i][1]}" stroke-width="3" fill="none" stroke-dasharray="8 12" stroke-linecap="round"/>`).join('')}</svg>`, 0, 0);
  const lines = [...svg.querySelectorAll('.ln')];
  const pk = ag.map((a, i) => mk(sc.el, `<div style="width:14px;height:14px;border-radius:50%;background:${a[1]};box-shadow:0 0 16px ${a[1]}"></div>`, 0, 0, { ax: .5, ay: .5 }));
  const ae = ag.map((a, i) => mk(sc.el, `<div class="dcard" style="width:250px;height:150px"><div class="lb">// agent ${String(i + 1).padStart(2, '0')}</div>
     <div style="position:absolute;left:22px;top:56px;font-size:36px;font-weight:600">${a[0]}</div>
     <div style="position:absolute;left:22px;right:22px;bottom:26px;height:6px;border-radius:3px;background:#262626"><div class="pb" style="height:100%;width:0;border-radius:3px;background:${a[1]}"></div></div>
     <div class="st mono" style="position:absolute;right:22px;top:20px;font-size:17px;color:#777"></div></div>`, AP[i][0], AP[i][1], { ax: .5, ay: .5 }));
  const t1 = words(sc.el, [{ h: aText("u6p9"), t: 36.85 }], 146, 110, 'h2', { style: 'color:#fff' });
  const t2 = words(sc.el, [{ h: aText("u6p10"), t: 37.85 }], 146, 110, 'h2', { style: 'color:#fff' });
  const t3 = words(sc.el, [{ h: aText("u6p11"), t: 40.45 }, { h: '<span style="color:#6d9bff">AQINFIELDu6p12END</span>', t: 41.1 }], 146, 110, 'h2', { style: 'color:#fff' });
  const stop = mk(sc.el, `<div style="text-align:center"><div style="font-size:150px;font-weight:700;letter-spacing:-5px;color:#fff">AQINFIELDu6p13END</div><div style="font-size:64px;font-weight:600;color:#E5484D">AQINFIELDu6p14END</div></div>`, 960, 560, { ax: .5, ay: .5 });
  const pause = mk(sc.el, `<div style="width:110px;height:110px;border-radius:50%;background:#E5484D;display:flex;align-items:center;justify-content:center;gap:14px"><div style="width:14px;height:44px;background:#fff;border-radius:3px"></div><div style="width:14px;height:44px;background:#fff;border-radius:3px"></div></div>`, CX, CY, { ax: .5, ay: .5 });
  const FZ = 42.2;
  sc.update = t => {
    T(t);
    const tf = Math.min(t, FZ), fr = pr(t, FZ, FZ + .3);
    camAt(cam, t, { x: CX, y: CY, s: (.4 + .6 * EZ.spring(pr(t, 37.9, 38.5))) * (1 + .03 * Math.sin(t * 3) * (1 - fr)), o: pr(t, 37.9, 38.1) * (1 - pr(t, 42.35, 42.5)) });
    cam.style.borderRadius = '50%'; cam.style.boxShadow = `0 0 0 6px #0A0A0A,0 0 0 9px rgba(109,155,255,${.8 * (1 - fr)}),0 0 60px rgba(109,155,255,${.5 * (1 - fr)})`;
    wordsAt(t1, t, { out: 37.7 }); wordsAt(t2, t, { out: 40.3 }); wordsAt(t3, t, { out: 42.1 });
    ae.forEach((e, i) => {
      const t0 = 38.3 + i * .16;
      show(e, t, t0, { k: 'pop', y: AP[i][1] + (fr < 1 ? 6 * Math.sin(tf * 2 + i) : 0), o: 1 - .55 * fr * (t < 42.35 ? 1 : 1) });
      e.style.filter = `grayscale(${fr})`;
      lines[i].style.opacity = pr(t, t0, t0 + .3) * (1 - .75 * fr); lines[i].setAttribute('stroke-dashoffset', (-tf * 60).toFixed(1));
      const p = clamp((tf - t0 - .3) * (.2 + .05 * i)); e.querySelector('.pb').style.width = (p * 100) + '%';
      e.querySelector('.st').textContent = fr > 0 ? aText("u6p15") + '.'.repeat(1 + Math.floor(t * 3) % 3) : p >= 1 ? aText("u6p16") : Math.floor(p * 100) + '%';
      e.querySelector('.st').style.color = fr > 0 ? '#E5484D' : '#777';
      // packets flowing along paths
      const k = ((tf * .8 + i * .17) % 1), p0 = [CX, CY], c = [(CX + AP[i][0]) / 2, CY - 60], p1 = AP[i];
      const bx = (1 - k) ** 2 * p0[0] + 2 * (1 - k) * k * c[0] + k * k * p1[0], by = (1 - k) ** 2 * p0[1] + 2 * (1 - k) * k * c[1] + k * k * p1[1];
      place(pk[i], { x: bx, y: by, o: pr(t, t0 + .3, t0 + .5) * (1 - fr) });
    });
    show(stop, t, 42.35, { k: 'slam', d: .35 });
    place(pause, { o: fr * (1 - pr(t, 42.35, 42.5)), s: .5 + .5 * EZ.spring(fr) });
  };
  sc.cam = t => { const s = shake(t, FZ, .4, 12); return { x: 960, y: 540, z: t < 38.3 ? 1.1 - .1 * EZ.out(pr(t, 36.8, 38.3)) : 1 + .04 * pr(t, FZ, 44.5), sx: s[0], sy: s[1] }; };
  S(36.85, 'tick', .4); S(37.85, 'tick', .4); S(37.9, 'pop', .7); ag.forEach((a, i) => S(38.3 + i * .16, 'agent', .6, (AP[i][0] - 960) / 800)); S(38.8, 'hum', .5, 0, { d: 3.4 }); S(40.45, 'tick', .4); S(41.1, 'ding', .6);
  S(FZ, 'powerdown', 1); S(42.35, 'hit', .9);
})();
