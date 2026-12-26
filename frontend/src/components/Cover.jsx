/** Cover art drawn from the track's own waveform. Same track, same picture, no image rights needed. */
import { memo } from 'react';

const inks = [
  ['#e4572e', '#ffd8a8', '#2b1a3d'], ['#2f4bd6', '#f2b441', '#f3efe8'], ['#0f8b8d', '#f7e7c1', '#13303a'], ['#b5338a', '#ffcf56', '#2a0f33'],
  ['#f2b441', '#b3261e', '#2b1d00'], ['#5b3fc4', '#9ff0d0', '#f3efe8'], ['#23805a', '#f6c6d8', '#0d2b20'], ['#d9d2c3', '#d1495b', '#24304a'],
];
function hash(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  h ^= h >>> 13;
  return Math.imul(h, 1274126177) >>> 0;
}
const at = (peaks, i, n) => (peaks?.length ? peaks[Math.floor((i / n) * peaks.length)] / 100 : 0.4 + 0.3 * Math.sin(i * 1.7));

function shape(kind, peaks, [, b, c], turn) {
  if (kind === 0) { // the waveform wrapped into a sun
    const n = 48;
    return <>
      <circle cx="50" cy="50" r="17" fill={b} />
      {Array.from({ length: n }, (_, i) => {
        const a = (i / n) * Math.PI * 2 + turn;
        const r = 23 + at(peaks, i, n) * 24;
        return <line key={i} x1={50 + Math.cos(a) * 21} y1={50 + Math.sin(a) * 21} x2={50 + Math.cos(a) * r} y2={50 + Math.sin(a) * r} stroke={c} strokeWidth="2" strokeLinecap="round" />;
      })}
    </>;
  }
  if (kind === 1) { // bars across a low disc
    const n = 13;
    return <>
      <circle cx={30 + (turn % 1) * 40} cy="64" r="29" fill={b} />
      {Array.from({ length: n }, (_, i) => { const h = 8 + at(peaks, i, n) * 68; return <rect key={i} x={6 + i * 6.9} y={50 - h / 2} width="4" height={h} rx="2" fill={c} />; })}
    </>;
  }
  if (kind === 2) { // stacked ridgelines
    const rows = 7, n = 20;
    return Array.from({ length: rows }, (_, r) => {
      const y = 28 + r * 10;
      const pts = Array.from({ length: n + 1 }, (_, i) => `${(i / n) * 100},${y - at(peaks, (i + r * 9) % 60, 60) * 20 * Math.sin((i / n) * Math.PI)}`).join(' ');
      return <polygon key={r} points={`0,${y + 14} ${pts} 100,${y + 14}`} fill={r % 2 ? b : c} opacity={0.55 + r * 0.06} />;
    });
  }
  const n = 6; // nested arches
  return Array.from({ length: n }, (_, i) => {
    const r = 47 - i * 7.4;
    return <path key={i} d={`M${50 - r} 100 V${62 - at(peaks, i, n) * 14} a${r} ${r} 0 0 1 ${r * 2} 0 V100 Z`} fill={i % 2 ? c : b} />;
  });
}

export const Cover = memo(function Cover({ track, size, className = '' }) {
  const h = hash(`${track.title}/${track.artist}/159`);
  const ink = inks[h % inks.length];
  return (
    <svg className={`cover ${className}`} viewBox="0 0 100 100" width={size} height={size} aria-hidden="true">
      <rect width="100" height="100" fill={ink[0]} />
      {shape((h >>> 8) % 4, track.peaks, ink, ((h >>> 12) % 100) / 16)}
    </svg>
  );
});

export function PlaylistCover({ covers, size }) {
  if (!covers?.length) return <div className="cover cover-empty" style={{ width: size, height: size }} aria-hidden="true" />;
  if (covers.length < 4) return <Cover track={covers[0]} size={size} />;
  return <div className="cover cover-grid" style={{ width: size, height: size }} aria-hidden="true">{covers.slice(0, 4).map((t) => <Cover key={t.id} track={t} />)}</div>;
}
