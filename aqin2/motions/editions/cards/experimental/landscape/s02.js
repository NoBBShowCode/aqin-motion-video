(() => {
  const sc = new Scene(3.3, 11.9, '#0A0A0A', { grid: 'gridD', trans: 'wipe', td: .45, tc: '#0A0A0A' });
  const T = tags(sc, aText("u2p1"), '', true);
  const cam = camCard(sc.el, 360, 640);
  const y1 = mk(sc.el, `<div style="color:#fff"><div class="mono" style="font-size:26px;color:#777">// AQINFIELDu2p2END</div><div class="yy" style="font-size:250px;font-weight:600;letter-spacing:-10px;line-height:1"></div></div>`, 146, 230);
  const yy = y1.querySelector('.yy');
  // CRT with Win95 desktop, pop-ups swarm
  const crt = img(sc.el, 'x_crt.png', 1180, 1000, 640, { ic: 'chD' });
  const pops = [[aText("u2p8"), aText("u2p9")], [aText("u2p10"), aText("u2p11")], [aText("u2p12"), aText("u2p13")], [aText("u2p14"), aText("u2p15")], [aText("u2p16"), aText("u2p17")], [aText("u2p18"), aText("u2p19")], [aText("u2p20"), aText("u2p21")]];
  const pe = pops.map((p, i) => mk(sc.el, `<div class="win95" style="width:330px"><div class="tb"><span>${p[0]}</span><span class="bt"><span>_</span><span>□</span><span>×</span></span></div><div style="padding:12px 14px;font-size:22px">⚠ ${p[1]}<div style="text-align:center;margin-top:8px"><span class="b95">AQINFIELDu2p22END</span></div></div></div>`, 0, 0, { ax: .5, ay: .5 }));
  const PP = [[980, 330], [1400, 290], [1040, 520], [1500, 520], [1200, 420], [960, 700], [1450, 740]];
  const lb = mk(sc.el, `<div class="pill" style="background:#E5484D;color:#fff;font-size:30px">AQINFIELDu2p3END</div>`, 146, 560);
  const skills = mk(sc.el, `<div style="color:#fff"><div class="mono" style="font-size:26px;color:#777">// AQINFIELDu2p4END</div>
     <div style="display:flex;gap:18px;margin-top:16px"><div class="dcard" style="width:300px;height:170px"><div class="lb">// skill 01</div><div style="position:absolute;left:24px;bottom:22px;font-size:52px;font-weight:600">AQINFIELDu2p5END</div></div>
     <div class="dcard" style="width:300px;height:170px"><div class="lb">// skill 02</div><div style="position:absolute;left:24px;bottom:22px;font-size:52px;font-weight:600">AQINFIELDu2p6END</div></div></div>
     <div style="margin-top:22px;width:618px;height:14px;border-radius:7px;background:#222;overflow:hidden"><div class="rb" style="height:100%;width:0;background:repeating-linear-gradient(90deg,#1084d0 0 18px,#000080 18px 22px)"></div></div>
     <div class="mono rt" style="font-size:22px;color:#777;margin-top:8px"></div></div>`, 146, 600);
  const rb = skills.querySelector('.rb'), rt = skills.querySelector('.rt');
  const stress = img(sc.el, 'p_crt_stress.png', 1520, 1110, 700, { ic: 'chD' });
  sc.update = t => {
    T(t);
    camAt(cam, t, { x: 1690, y: 400, o: 1 - pr(t, 10.0, 10.3), s: .9 + .1 * EZ.spring(pr(t, 3.3, 3.9)) });
    show(y1, t, 3.45, { k: 'up', out: 6.2 });
    yy.textContent = String(Math.round(counter(t, 3.6, 4.7, packNumber('s02.year_from', 2026), packNumber('s02.year_to', 1995)))).padStart(4, '0');
    show(crt, t, 5.9, { k: 'pop', y: 1000, out: 10.0 });
    show(lb, t, 6.4, { k: 'left', out: 9.8 });
    pe.forEach((e, i) => { const t0 = 7.1 + i * .17; show(e, t, t0, { k: 'pop', d: .3, x: PP[i][0] + shake(t, t0, .25, 8)[0], y: PP[i][1], out: 9.8, od: .25 }); });
    show(skills, t, 10.05, { k: 'up' });
    const p = pr(t, 10.5, 11.8), progressFinal = packNumber('s02.progress_final', 87);
    rb.style.width = (p * progressFinal) + '%'; rt.textContent = aText("u2p7") + Math.floor(p * progressFinal) + '%';
    const st = hopIn(t, 10.1); place(stress, { o: st.o, s: st.s, x: 1500, y: 1110 + st.y });
  };
  sc.cam = t => { const s = shake(t, 7.1, 1.3, 7); return { x: 960, y: 540, z: 1 + .03 * pr(t, 3.3, 11.9), sx: s[0], sy: s[1] }; };
  S(3.25, 'swoosh', .7); S(3.6, 'counter', .5, -.4, { d: 1.1 }); S(4.7, 'thud', .6); S(5.9, 'crt', .9, .3); S(6.4, 'swoosh', .5, -.5);
  pops.forEach((p, i) => S(7.1 + i * .17, 'err', .8, (i % 3 - 1) * .5)); S(9.8, 'whoosh', .5); S(10.05, 'card', .6); S(10.1, 'pop', .6, .5); S(10.5, 'hdd', .6, 0, { d: 1.3 });
})();
