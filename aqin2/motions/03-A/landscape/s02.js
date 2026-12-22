(() => {
  const sc = new Scene(8.80, 25.90, '#0A0A0A', { grid: 'gridD', trans: 'flash', td: .3, fa: .3 });
  const T = tags(sc, aText("u2p1"), '', true);
  const G = [['opus55p', aText("u2p2"), '详细提示词', 'c'], ['gpt6pro', aText("u2p4"), '', 'g'], ['gpt6astra', aText("u2p5"), '', 'g'],
             ['grok47', aText("u2p6"), '', 'x'], ['opus55', aText("u2p39"), '一句话提示词', 'c', 1], ['gpt6sol', aText("u2p8"), '', 'g'],
             ['gpt56sol', aText("u2p9"), '', 'g'], ['gpt56', aText("u2p10"), '', 'g'], ['claude50', aText("u2p11"), '', 'c']];
  const CW = 356, CH = 200, GAP = 14, LBL = 38;
  const X0 = 150, Y0 = 110;
  const pos = i => [X0 + (i % 3) * (CW + GAP) + CW / 2, Y0 + Math.floor(i / 3) * (CH + LBL + GAP) + CH / 2];
  const tiles = G.map((g, i) => {
    const e = mk(sc.el, `<div style="width:${CW}px;position:relative">
      <div class="fr" style="position:relative;width:${CW}px;height:${CH}px;border-radius:12px;overflow:hidden;background:#111;box-shadow:0 0 0 1.5px #262626"><img style="width:100%;height:100%;object-fit:cover;display:block">
        <div class="ok" style="position:absolute;right:10px;top:10px;width:38px;height:38px;border-radius:50%;background:#28c840;color:#fff;display:flex;align-items:center;justify-content:center;font:700 22px -apple-system;opacity:0">✓</div></div>
      <div style="display:flex;justify-content:space-between;align-items:baseline;height:${LBL}px;padding-top:8px"><div class="nm" style="font-size:23px;font-weight:600;color:#bbb">${g[1]}</div><div class="mono" style="font-size:16px;color:#666">${g[2]}</div></div>
      <div class="ring" style="position:absolute;left:-7px;top:-7px;width:${CW + 14}px;height:${CH + 14}px;border-radius:17px;border:4px solid #fff;opacity:0"></div></div>`, pos(i)[0], pos(i)[1] + LBL / 2, { ax: .5, ay: .5 });
    e._img = e.querySelector('img'); e._ring = e.querySelector('.ring'); e._ok = e.querySelector('.ok'); e._fr = e.querySelector('.fr'); e._nm = e.querySelector('.nm'); return e;
  });
  // right panel
  const PX = 1500;
  const cam = camCard(sc.el, 250, 250, '', true);
  const hdr = mk(sc.el, `<div class="mono" style="font-size:22px;color:#777">// 同一段口播 · 9 个模型</div>`, PX - 130, 176);
  const vend = mk(sc.el, `<div style="display:flex;gap:12px"><div class="chip vg" style="background:#1d1d1d;color:#bbb;border:1.5px solid #333">对比组 B</div><div class="chip vc" style="background:#1d1d1d;color:#bbb;border:1.5px solid #333">对比组 A</div></div>`, PX - 130, 218);
  const VG = vend.querySelector('.vg'), VC = vend.querySelector('.vc');
  const MOD = [[aText("u2p15"), 15.2], [aText("u2p16"), 16.6], [aText("u2p17"), 17.75], [aText("u2p18"), 18.62]];
  const mods = MOD.map((m, i) => mk(sc.el, `<div class="chip" style="background:var(--blue);color:#fff;font-size:30px;padding:10px 26px">${m[0]}</div>`, PX - 130 + [0, 104, 176, 290][i], 296));
  const all = mk(sc.el, `<div style="display:flex;align-items:center;gap:14px"><div class="check">✓</div><div style="font:600 40px -apple-system,'PingFang SC';color:#fff">所有的，全部试了</div></div>`, PX - 130, 386);
  const ok = mk(sc.el, `<div style="font:500 30px -apple-system,'PingFang SC';color:#8C8C8C">总的来说 · <span style="color:#fff">还可以</span></div>`, PX - 130, 456);
  // reasoning slider
  const rs = mk(sc.el, `<div class="dcard" style="width:440px;height:150px"><div class="lb">// 推理程度</div>
     <div style="position:absolute;left:28px;right:28px;top:78px;height:10px;border-radius:5px;background:#2a2a2a"><div class="rf" style="height:100%;width:30%;border-radius:5px;background:linear-gradient(90deg,#2462EA,#E5484D)"></div>
       <div class="rk" style="position:absolute;top:-11px;left:30%;width:32px;height:32px;margin-left:-16px;border-radius:50%;background:#fff;box-shadow:0 4px 12px rgba(0,0,0,.5)"></div></div>
     <div class="mono rv" style="position:absolute;right:28px;top:104px;font-size:22px;color:#fff">medium</div>
     <div class="mono" style="position:absolute;left:28px;top:104px;font-size:18px;color:#555">low</div></div>`, PX - 130, 524);
  const rf = rs.querySelector('.rf'), rk = rs.querySelector('.rk'), rv = rs.querySelector('.rv');
  const tok = mk(sc.el, `<div class="dcard" style="width:440px;height:170px"><div class="lb">// token 消耗</div>
     <div class="mono tv" style="position:absolute;left:28px;top:62px;font-size:64px;font-weight:600;color:#fff">0</div>
     <div class="mono" style="position:absolute;left:28px;top:138px;font-size:18px;color:#777">成本 <span class="cv" style="color:#fff">$0.00</span></div></div>`, PX - 130, 698);
  const tv = tok.querySelector('.tv'), cv = tok.querySelector('.cv');
  const R = race(sc.el);
  sc.update = t => {
    T(t); place(sc._tags[1], { o: 0 });
    const src = t - 8.8;
    tiles.forEach((e, i) => {
      const t0 = 8.9 + [4, 1, 3, 5, 7, 0, 2, 6, 8].indexOf(i) * .06;
      const a = EZ.spring(pr(t, t0, t0 + .7));
      setFrame(e._img, seqAt('g_' + G[i][0], 780, 30, t, 8.8));
      const g = G[i][3];
      const litG = g === 'g' && t >= 12.13 && t < 13.37, litC = g === 'c' && t >= 13.37 && t < 15.0;
      const modLit = (G[i][0] === 'gpt56' || G[i][0] === 'gpt56sol') && t >= 15.2 && t < 16.6 || (G[i][0] === 'gpt6sol') && t >= 16.6 && t < 17.75 || (G[i][0] === 'gpt6pro') && t >= 17.75 && t < 18.62 || (G[i][0] === 'gpt6astra') && t >= 18.62 && t < 19.3;
      const lit = litG || litC || modLit;
      e._ring.style.opacity = lit ? 1 : 0; e._ring.style.borderColor = g === 'c' ? accent : '#fff';
      e._nm.style.color = lit ? '#fff' : '#bbb';
      const dim = (t >= 12.13 && t < 19.3 && !lit) ? .45 : 1;
      e._fr.style.opacity = dim * (1 - .25 * pr(t, 22.0, 22.6));
      const ck = pr(t, 19.35 + i * .07, 19.6 + i * .07); e._ok.style.opacity = ck; e._ok.style.transform = `scale(${.4 + .6 * EZ.spring(ck)})`;
      const exit = EZ.inout(pr(t, 25.35, 25.9));
      place(e, { o: clamp(a * 3) * (1 - exit * (i === 4 ? 0 : 1)), s: (.75 + .25 * a) * (i === 4 ? 1 + exit * .3 : 1 - .1 * exit), blur: i === 4 ? 0 : exit * 10 });
    });
    setFrame(cam._img, talkSrc(t)); place(cam, { x: 1760, y: 130, o: EZ.out(pr(t, 8.9, 9.4)) * (1 - pr(t, 25.4, 25.8)), s: .62 });
    show(hdr, t, 9.2, { k: 'left', out: 25.3 }); show(vend, t, 9.4, { k: 'left', out: 25.3 });
    const gL = t >= 12.13, cL = t >= 13.37;
    // Assign all three properties every frame. Appending cssText leaked both
    // highlight states across repeated or out-of-order renderAt() calls.
    VG.style.background = gL ? '#fff' : '#1d1d1d';
    VG.style.color = gL ? '#0A0A0A' : '#bbb';
    VG.style.borderColor = gL ? '#fff' : '#333';
    VC.style.background = cL ? 'var(--blue)' : '#1d1d1d';
    VC.style.color = cL ? '#fff' : '#bbb';
    VC.style.borderColor = cL ? 'var(--blue)' : '#333';
    mods.forEach((m, i) => show(m, t, MOD[i][1], { k: 'pop', out: 25.3 }));
    show(all, t, 19.3, { k: 'up', out: 25.3 }); show(ok, t, 20.25, { k: 'up', out: 25.3 });
    show(rs, t, 22.0, { k: 'up', out: 25.3 });
    const rp = EZ.inout(pr(t, 22.7, 23.6)); rf.style.width = (30 + 70 * rp) + '%'; rk.style.left = (30 + 70 * rp) + '%';
    rv.textContent = rp < .5 ? 'medium' : rp < .98 ? 'high' : 'Ultra'; rv.style.color = rp >= .98 ? '#E5484D' : '#fff';
    show(tok, t, 23.75, { k: 'up', out: 25.3 });
    const tk = Math.pow(pr(t, 23.8, 25.5), 1.6) * 1200; tv.textContent = fmt(tk); tv.style.color = tk > 950 ? '#E5484D' : '#fff'; cv.textContent = '$' + (tk * 0.01).toFixed(2);
    raceAt(R, t, pr(t, 8.9, 9.3));
  };
  sc.cam = t => ({ x: 960, y: 540, z: 1 + .02 * EZ.out(pr(t, 8.8, 25)) });
  S(8.8, 'whoosh', .7); for (let i = 0; i < 9; i++) S(8.9 + i * .06, 'tick', .3, -.6 + (i % 3) * .4);
  S(12.13, 'pop', .6); S(13.37, 'pop', .6, .2); MOD.forEach(m => S(m[1], 'pop', .7, .5));
  for (let i = 0; i < 9; i++) S(19.35 + i * .07, 'check', .35, 0, { n: i });
  S(20.25, 'tick', .4); S(22.0, 'card', .5); S(22.7, 'rise_s', .8); S(23.6, 'alert', .6); S(23.8, 'counter', .5, 0, { d: 1.7 });
})();
