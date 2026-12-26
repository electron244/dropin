/** Scoring for Tap the Beat. A tap is compared with the nearest beat of the track's own tempo. */
export const beatMs = (bpm) => 60000 / bpm;
export function offBeat(ms, bpm) {
  const b = beatMs(bpm);
  const r = ((ms % b) + b) % b;
  return r > b / 2 ? r - b : r;
}
export function judge(offset) {
  const o = Math.abs(offset);
  return o <= 45 ? { label: 'On the beat', points: 1 } : o <= 95 ? { label: offset < 0 ? 'A little early' : 'A little late', points: 0.6 } : { label: offset < 0 ? 'Early' : 'Late', points: 0 };
}
/** Percentage of beats hit well. Extra taps on one beat do not add points; missed beats count against you. */
export function scoreTaps(taps, bpm, from, to) {
  const b = beatMs(bpm);
  const first = Math.ceil(from / b);
  const last = Math.floor(to / b);
  const total = last - first + 1;
  if (total <= 0) return 0;
  const best = new Map();
  for (const t of taps) {
    const n = Math.round(t / b);
    if (n >= first && n <= last) best.set(n, Math.max(best.get(n) ?? 0, judge(offBeat(t, bpm)).points));
  }
  const extra = Math.max(0, taps.length - total);
  const sum = [...best.values()].reduce((a, x) => a + x, 0) - extra * 0.5;
  return Math.max(0, Math.round((sum / total) * 100));
}
