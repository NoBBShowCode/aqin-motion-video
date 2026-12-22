function integer(value, label) {
  if (!Number.isInteger(value)) throw Error(`${label} must be an integer`);
  return value;
}

export function collectAuditFrames(plan) {
  const fps = integer(plan.fps, 'plan.fps');
  const end = integer(plan.end_frame ?? plan.durationFrames, 'plan.end_frame');
  if (fps < 1 || end < 1 || !Array.isArray(plan.scenes) || !plan.scenes.length)
    throw Error('Invalid macro plan: fps, end frame and scenes are required');
  const frames = new Map();
  const add = (frame, reason) => {
    if (!Number.isInteger(frame) || frame < 0 || frame >= end) return;
    if (!frames.has(frame)) frames.set(frame, new Set());
    frames.get(frame).add(reason);
  };
  for (const [i, scene] of plan.scenes.entries()) {
    const start = integer(scene.output_start_frame ?? scene.startFrame, `scene ${i} start`);
    const stop = integer(scene.output_end_frame ?? scene.endFrame, `scene ${i} end`);
    if (!(0 <= start && start < stop && stop <= end)) throw Error(`Invalid scene ${i} frame range`);
    for (const f of [start, start + 1, stop - 2, stop - 1, Math.floor((start + stop - 1) / 2)])
      add(f, `scene:${i}`);
    const map = scene.time_map || (scene.knots || []).map(k => ({ output_frame: k.outputFrame }));
    if (!Array.isArray(map) || map.length < 2) throw Error(`Scene ${i} has no source/output time map`);
    const knots = map.map((point, j) => integer(point.output_frame, `scene ${i} knot ${j}`));
    if (knots[0] !== start || knots.at(-1) !== stop) throw Error(`Scene ${i} time map misses its boundaries`);
    for (let j = 0; j < knots.length; j++) {
      if (j && knots[j] <= knots[j - 1]) throw Error(`Scene ${i} has non-increasing time map`);
      for (const offset of [-1, 0, 1]) {
        const f = knots[j] + offset;
        if (f >= start && f < stop) add(f, `knot:${i}:${j}:${offset}`);
      }
      if (j) add(Math.floor((knots[j - 1] + knots[j]) / 2), `interval:${i}:${j - 1}`);
    }
  }
  return [...frames].sort((a, b) => a[0] - b[0]).map(([frame, reasons]) => ({ frame, reasons: [...reasons] }));
}

export function representativeFrames(plan) {
  const samples = new Set([0, integer(plan.end_frame ?? plan.durationFrames, 'end') - 1]);
  for (const scene of plan.scenes) {
    const start = scene.output_start_frame ?? scene.startFrame;
    const end = scene.output_end_frame ?? scene.endFrame;
    samples.add(Math.floor((start + end - 1) / 2));
  }
  return [...samples].sort((a, b) => a - b);
}
