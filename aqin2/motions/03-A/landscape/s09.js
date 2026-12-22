(() => {
  const sc = new Scene(102.92, 108.40, '#0A0A0A', { grid: 'gridD', trans: 'flash', td: .3, fa: .4 });
  const T = tags(sc, '// 09 — 制作说明', '', true);
  const head = words(sc.el, [{ h: '制作工具：&nbsp;', t: 103.15 }, { h: aText("u9p3"), t: 103.45, st: 'color:var(--accent)' }, { h: '&nbsp;制作', t: 103.85 }], 146, 170, 'h2', { style: 'color:#fff' });
  const chips = mk(sc.el, `<div style="display:flex;gap:14px">
     <div class="chip" style="background:var(--blue);color:#fff;font-size:28px">adu-motion-video</div>
     <div class="chip" style="background:#1d1d1d;color:#ddd;border:1.5px solid #333;font-size:28px">动画 · 配乐 · 音效 全部由代码生成</div></div>`, 150, 300);
  const PROMPT = aText("u9p11");
  const term = mk(sc.el, `<div class="glassD" style="width:1628px;padding:30px 40px 36px">
     <div style="display:flex;align-items:center;gap:9px;margin-bottom:22px"><i style="width:13px;height:13px;border-radius:50%;background:#ff5f57;display:block"></i><i style="width:13px;height:13px;border-radius:50%;background:#febc2e;display:block"></i><i style="width:13px;height:13px;border-radius:50%;background:#28c840;display:block"></i>
       <span class="mono" style="margin-left:16px;font-size:20px;color:#777">// 核心提示词 · prompt</span></div>
     <div style="display:flex;gap:18px;align-items:flex-start"><span class="mono" style="font-size:40px;color:var(--accent);line-height:1.55">›</span>
       <div class="pt" style="font:500 40px -apple-system,'PingFang SC';color:#fff;line-height:1.55;white-space:normal;letter-spacing:.5px;min-height:186px"></div></div></div>`, 146, 400);
  const pt = term.querySelector('.pt');
  const sig = mk(sc.el, `<div style="display:flex;align-items:center;gap:16px">
     <img src="assets/presenter.png" style="width:64px;height:64px;border-radius:50%;object-fit:cover;box-shadow:0 0 0 3px #2462EA">
     <div style="font:600 32px -apple-system,'PingFang SC';color:#fff">AQINFIELDu9p8END<span style="color:var(--accent)">AQINFIELDu9p9END</span><span class="mono" style="font-size:20px;color:#777;margin-left:18px">// 提示词可以直接复制去试</span></div></div>`, 146, 850);
  const T0 = 104.35, T1 = 106.75;
  sc.update = t => {
    T(t); place(sc._tags[1], { o: pr(t, 102.95, 103.2) });
    wordsAt(head, t); show(chips, t, 103.95, { k: 'up' });
    show(term, t, 104.1, { k: 'up', dist: 60 });
    const n = Math.floor(clamp((t - T0) / (T1 - T0)) * PROMPT.length);
    const cur = (t < T1 + .2 || Math.floor(t * 2.4) % 2) ? '<span style="display:inline-block;width:3px;height:40px;background:var(--accent);vertical-align:-6px;margin-left:4px"></span>' : '';
    pt.innerHTML = PROMPT.slice(0, n).replace(/(对比组 A|16:9)/g, '<span style="color:var(--accent)">$1</span>') + (t >= T0 - .2 ? cur : '');
    show(sig, t, 107.0, { k: 'up' });
  };
  sc.cam = t => ({ x: 960, y: 540, z: 1 + .015 * EZ.out(pr(t, 102.92, 108.4)) });
  S(102.92, 'whoosh', .6); S(103.15, 'tick', .4); S(103.45, 'pop', .5); S(103.95, 'card', .5); S(104.1, 'card', .5);
  S(T0, 'typing', .45, 0, { d: T1 - T0 }); S(T1 + .05, 'enter', .6); S(107.0, 'ding', .5);
})();
