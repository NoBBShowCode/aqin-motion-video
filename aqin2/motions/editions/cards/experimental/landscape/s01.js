(() => {
  const sc = new Scene(0, 3.3, 'var(--paper)', { grid: 'grid' });
  const T = tags(sc, aText("u1p1"));
  const cam = camCard(sc.el, 540, 960);
  const k = mk(sc.el, `<div class="tag" style="font-size:26px">// AQINFIELDu1p2END</div>`, 146, 300);
  const l1 = words(sc.el, [{ h: aText("u1p3"), t: .6 }, { h: aText("u1p4"), t: .95 }], 146, 350, 'h1');
  const l2 = words(sc.el, [{ h: 'AQINFIELDu1p5END&nbsp;', t: 1.95 }, { h: '<span class="acc" style="font-size:190px;font-weight:700;letter-spacing:-6px">AQINFIELDu1p6END</span>', t: 2.35, k: 'slam', d: .5 }], 146, 480, 'h1', { style: 'display:flex;align-items:baseline' });
  // Keep the giant answer clear of the on-air card (left edge 1220px).
  // Longer replacement copy must choose a different layout rather than shrink
  // the authored 190px impact word into a generic caption.
  const answerWidth = l2.firstElementChild.scrollWidth;
  const answerScale = Math.min(1, 1040 / Math.max(1, answerWidth));
  if (answerScale < .9) throw Error('s01 answer exceeds the headline layout; shorten its text slots');
  l2.firstElementChild.style.transformOrigin = 'left bottom';
  l2.firstElementChild.style.transform = `scale(${answerScale})`;
  const mac = img(sc.el, 'x_macbook.png', 1100, 930, 250);
  sc.update = t => {
    T(t);
    // cam slides in from right with spring, sits right
    const c = EZ.spring(pr(t, 0, .8));
    camAt(cam, t, { x: 1490 + (1 - c) * 160, y: 540, r: (1 - c) * 6, o: 1 });
    show(k, t, -.45); wordsAt(l1, t); wordsAt(l2, t);
    const m = pr(t, 2.35, 2.9); place(mac, { o: clamp(m * 3), s: .6 + .4 * EZ.spring(m), y: 1000 + bob(t, 0, 5), x: 900, r: -6 + 6 * EZ.spring(m) });
  };
  sc.cam = t => ({ x: 960, y: 540, z: 1.02 - .02 * EZ.out(pr(t, 0, 3.3)) });
  S(0, 'swoosh', .6, .6); S(.45, 'tick', .35); S(.6, 'tick', .35); S(.95, 'tick', .35); S(1.95, 'tick', .35); S(2.35, 'hit', 1); S(2.4, 'shine', .5); S(2.75, 'pop', .6);
})();
