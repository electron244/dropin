import { useRef } from 'react';

import { clock } from '../utils/format';

/** The seek bar: the track's real loudness, filled up to where it is playing. */
export function Waveform({ peaks, position, duration, onSeek, label = 'Seek' }) {
  const box = useRef(null);
  const bars = peaks?.length ? peaks : Array(96).fill(8);
  const done = duration ? Math.min(1, position / duration) : 0;
  const to = (e) => {
    const r = box.current.getBoundingClientRect();
    onSeek(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * duration);
  };
  const keys = { ArrowRight: 5000, ArrowUp: 5000, ArrowLeft: -5000, ArrowDown: -5000, PageUp: 20000, PageDown: -20000 };
  const live = !onSeek;
  return (
    <div ref={box} className={`wave ${live ? 'wave-live' : ''}`} role={live ? 'img' : 'slider'} tabIndex={live ? undefined : 0} aria-label={live ? 'Live progress' : label}
      {...(!live && { 'aria-valuemin': 0, 'aria-valuemax': Math.round(duration / 1000), 'aria-valuenow': Math.round(position / 1000), 'aria-valuetext': `${clock(position)} of ${clock(duration)}` })}
      onPointerDown={live ? undefined : (e) => { e.currentTarget.setPointerCapture(e.pointerId); to(e); }}
      onPointerMove={live ? undefined : (e) => { if (e.buttons) to(e); }}
      onKeyDown={live ? undefined : (e) => {
        if (e.key in keys) { e.preventDefault(); onSeek(position + keys[e.key]); }
        if (e.key === 'Home') { e.preventDefault(); onSeek(0); }
        if (e.key === 'End') { e.preventDefault(); onSeek(duration); }
      }}>
      <svg viewBox={`0 0 ${bars.length * 3} 100`} preserveAspectRatio="none" aria-hidden="true">
        {bars.map((p, i) => { const h = Math.max(6, p * 0.94); return <rect key={i} x={i * 3} y={50 - h / 2} width="2" height={h} rx="1" className={(i + 0.5) / bars.length <= done ? 'on' : ''} />; })}
      </svg>
    </div>
  );
}
