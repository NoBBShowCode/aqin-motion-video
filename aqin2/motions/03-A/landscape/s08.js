(() => {
  const sc = new Scene(89.70, 102.92, '#0A0A0A', { grid: 'gridD', trans: 'flash', td: .3, fa: .5 });
  const T = tags(sc, '// 08 — 行动', '', true);
  const cam = camCard(sc.el, 470, 836);
  const k0 = mk(sc.el, `<div class="mono" style="font-size:26px;color:#777">// 最后，掏句心窝子</div>`, 146, 290);
  const n1 = words(sc.el, [{ h: '内容创作的', t: 91.85 }, { h: '新时代，', t: 92.3 }], 146, 350, 'h1', { style: 'color:#fff' });
  const n2 = words(sc.el, [{ h: '真的', t: 92.85 }, { h: '来了。', t: 93.15, k: 'slam', st: 'color:var(--accent)' }], 146, 480, 'h1', { style: 'color:#fff;font-size:150px' });
  // rival x10 vs frame by frame
  const riv = mk(sc.el, `<div style="position:relative;width:1080px;height:560px">
     <div class="mono" style="position:absolute;left:0;top:0;font-size:22px;color:#777">// 产能对比</div>
     <div style="position:absolute;left:0;top:60px;width:300px;font:600 36px -apple-system,'PingFang SC';color:#fff">你的对手 <span class="mono" style="font-size:22px;color:var(--accent)">+ AI</span></div>
     <div class="rb" style="position:absolute;left:300px;top:60px;height:70px;border-radius:14px;background:var(--blue);width:0"></div>
     <div class="rx mono" style="position:absolute;left:320px;top:66px;font-size:48px;font-weight:700;color:#fff">×1</div>
     <div style="position:absolute;left:0;top:250px;width:300px;font:600 36px -apple-system,'PingFang SC';color:#fff">你</div>
     <div style="position:absolute;left:300px;top:230px;width:760px;height:110px;border-radius:12px;background:#141414;border:1.5px solid #2a2a2a;overflow:hidden">
       <div class="fs" style="position:absolute;top:14px;left:14px;display:flex;gap:8px">${Array.from({ length: 30 }, (_, i) => `<div style="width:118px;height:80px;border-radius:6px;background:#222;border:1.5px solid #333"></div>`).join('')}</div></div>
     <div class="fc mono" style="position:absolute;left:300px;top:352px;font-size:22px;color:#777">frame 0001 · AQINFIELDu8p19END</div></div>`, 146, 290);
  const rb = riv.querySelector('.rb'), rx = riv.querySelector('.rx'), fsE = riv.querySelector('.fs'), fcE = riv.querySelector('.fc');
  // action button
  const btn = mk(sc.el, `<div style="display:flex;align-items:center;gap:22px;background:var(--blue);color:#fff;border-radius:60px;padding:30px 60px;box-shadow:0 30px 90px rgba(36,98,234,.6);font:700 64px -apple-system,'PingFang SC'"><span class="mono" style="font-size:44px">▶</span>和 AI 一起，行动起来</div>`, 700, 540, { ax: .5, ay: .5 });
  // end card
  const endc = mk(sc.el, `<div style="width:1920px;height:1080px;background:var(--paper)"><div class="grid" style="position:absolute;inset:0"></div></div>`, 0, 0);
  const lg = mk(sc.el, `<div style="display:flex;align-items:center;gap:34px">
     <img src="assets/presenter.png" style="width:220px;height:220px;border-radius:50%;object-fit:cover;box-shadow:0 0 0 7px #fff,0 0 0 10px #2462EA,0 20px 60px rgba(36,98,234,.3)">
     <div><div style="font:700 110px -apple-system,'PingFang SC';letter-spacing:-3px;line-height:1">AQINFIELDu8p12END<span style="color:var(--blue)">AQINFIELDu8p13END</span></div>
     <div style="font:500 34px -apple-system,'PingFang SC';color:#6B6B6B;margin-top:14px">AQINFIELDu8p14END</div></div></div>`, 146, 330);
  const cm = mk(sc.el, `<div style="display:flex;align-items:center;gap:18px;background:#fff;border:1.5px solid #E7E7E4;border-radius:22px;padding:22px 30px;box-shadow:0 20px 50px rgba(0,0,0,.08)">
     <div style="width:56px;height:56px;border-radius:50%;background:#0A0A0A;color:#fff;display:flex;align-items:center;justify-content:center;font:600 28px -apple-system">💬</div>
     <div><div style="font:600 34px -apple-system,'PingFang SC'">有问题，评论区留言</div><div class="mono" style="font-size:20px;color:#8C8C8C">// 我会尽量解答</div></div></div>`, 146, 640);
  const bye = mk(sc.el, `<div style="font:700 72px -apple-system,'PingFang SC'">拜拜 <span style="color:var(--blue)">👋</span></div>`, 146, 800);
  const R = race(sc.el);
  sc.update = t => {
    T(t);
    const toEnd = EZ.inout(pr(t, 99.95, 100.5));
    const toSide = EZ.inout(pr(t, 93.55, 94.1)), back = EZ.inout(pr(t, 98.4, 98.9));
    camAt(cam, t, { x: lerp(lerp(1520, 1700, toSide), 1520, back) + lerp(0, 40, toEnd), y: lerp(lerp(505, 330, toSide), 505, back), o: 1, s: lerp(lerp(.9, .5, toSide), .9, back) });
    show(k0, t, 90.4, { k: 'left', out: 93.45 });
    wordsAt(n1, t, { out: 93.45 }); wordsAt(n2, t, { out: 93.47 });
    show(riv, t, 93.6, { k: 'up', out: 98.45 });
    const g = EZ.expo(pr(t, 95.4, 96.4)); rb.style.width = (40 + 720 * g) + 'px'; rx.textContent = '×' + Math.max(1, Math.round(1 + (2 - 1) * g)); rx.style.left = (320 + 720 * g) + 'px';
    const fr = Math.floor(clamp(t - 96.5, 0, 3) * 3); fsE.style.transform = `translateX(${-fr * 126}px)`; fcE.textContent = `frame ${String(1 + fr).padStart(4, '0')} · AQINFIELDu8p19END`;
    show(btn, t, 98.6, { k: 'pop', out: 99.95 });
    btn.style.transform += ` scale(${1 - .06 * Math.max(0, Math.sin(clamp((t - 99.2) / .25) * Math.PI))})`;
    place(endc, { o: toEnd });
    show(lg, t, 100.1, { k: 'up' }); show(cm, t, 100.4, { k: 'up' }); show(bye, t, 101.4, { k: 'pop' });
    cam.style.zIndex = toEnd > 0 ? '5' : '';
    raceAt(R, t, 1 - toEnd);
  };
  sc.cam = t => { const [sx, sy] = shake(t, 93.15, .35, 12); return { x: 960, y: 540, sx, sy, z: 1 + .02 * EZ.out(pr(t, 89.7, 99)) }; };
  S(89.7, 'whoosh', .5); S(90.4, 'tick', .4); S(91.85, 'tick', .4); S(93.15, 'hit', 1); S(93.6, 'card', .6);
  S(95.4, 'rise_s', .8); S(95.4, 'counter', .45, 0, { d: 1.0 }); S(96.4, 'ding', .6); for (let i = 0; i < 9; i++) S(96.5 + i / 3, 'tick', .3);
  S(98.6, 'pop', .8); S(99.2, 'enter', .9); S(99.25, 'hit', .9); S(100.1, 'swoosh', .5); S(100.4, 'msg', .6); S(101.4, 'chime', .7);
})();
