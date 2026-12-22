(() => {
  const sc = new Scene(55.67, 59.9, '#0A0A0A', { grid: 'gridD', trans: 'wipe', td: .45, tc: '#0A0A0A' });
  const T = tags(sc, aText("u8p1"), '', true);
  const g = mk(sc.el, `<div class="dcard" style="width:500px;height:260px"><div class="lb">// AQINFIELDu8p2END</div><div style="position:absolute;left:26px;bottom:26px"><div style="font-size:56px;font-weight:600">AQINFIELDu8p3END</div><div style="font-size:30px;color:#777">AQINFIELDu8p4END</div></div></div>`, 146, 240);
  const gp = img(sc.el, 'p_gamepad.png', 820, 740, 480, { ic: 'chD' });
  const ai = words(sc.el, [{ h: aText("u8p5"), t: 57.37 }, { h: '<span style="color:#6d9bff">AQINFIELDu8p6END</span>', t: 57.7 }], 146, 150, 'h1', { style: 'color:#fff' });
  const mem = mk(sc.el, `<div class="dcard" style="width:1628px;height:400px"><div class="lb">// AQINFIELDu8p7END</div>
     <div style="position:absolute;left:30px;top:70px;font-size:28px;color:#999">AQINFIELDu8p8END</div>
     <div style="position:absolute;left:30px;top:150px;right:30px">
       <div style="display:flex;align-items:center;gap:20px"><div style="width:320px;font-size:28px">AQINFIELDu8p9END</div><div style="flex:1;height:44px;border-radius:10px;background:#1f1f1f;overflow:hidden"><div class="b1" style="height:100%;width:0;background:#666;border-radius:10px"></div></div><div class="v1" style="width:140px;font-size:40px;font-weight:600"></div></div>
       <div style="display:flex;align-items:center;gap:20px;margin-top:22px"><div style="width:320px;font-size:28px">AQINFIELDu8p10END</div><div style="flex:1;height:44px;border-radius:10px;background:#1f1f1f;overflow:hidden"><div class="b2" style="height:100%;width:0;background:linear-gradient(90deg,var(--accent),#6d9bff);border-radius:10px"></div></div><div class="v2" style="width:140px;font-size:40px;font-weight:600;color:#6d9bff"></div></div>
       <div class="mono nn" style="margin-top:26px;font-size:22px;color:#777">AQINFIELDu8p12END</div></div></div>`, 146, 400);
  const b1 = mem.querySelector('.b1'), b2 = mem.querySelector('.b2'),
        v1 = mem.querySelector('.v1'), v2 = mem.querySelector('.v2'), nn = mem.querySelector('.nn');
  const aValue = packNumber('s08.bar_a_value', 32), bValue = packNumber('s08.bar_b_value', 512), barUnit = aText("u8p11");
  const valueMax = Math.max(aValue, bValue, 1);
  sc.update = t => {
    T(t);
    show(g, t, 55.8, { k: 'up', out: 57.2 });
    const gh = hopIn(t, 56.0); place(gp, { o: gh.o * (1 - pr(t, 57.1, 57.3)), s: gh.s, x: 820, y: 740 + gh.y });
    wordsAt(ai, t);
    show(mem, t, 57.9, { k: 'up' });
    v1.textContent = String(aValue) + barUnit; v2.textContent = String(bValue) + barUnit;
    b1.style.width = (EZ.out(pr(t, 58.2, 58.6)) * aValue / valueMax * 100) + '%';
    b2.style.width = (EZ.expo(pr(t, 58.5, 59.5)) * bValue / valueMax * 100) + '%';
    nn.style.opacity = pr(t, 59.2, 59.5);
  };
  sc.cam = t => ({ x: 960, y: 540, z: 1 });
  S(55.7, 'swoosh', .6); S(55.8, 'card', .5); S(56.0, 'bleeps', .4, .3, { d: 1 }); S(57.37, 'tick', .4); S(57.7, 'hit', .8); S(57.9, 'card', .5); S(58.5, 'rise', .5, 0, { d: 1 }); S(59.5, 'ding', .7);
})();
