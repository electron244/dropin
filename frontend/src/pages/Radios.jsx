import { Pause, Play, Radio } from 'lucide-react';
import { useEffect, useState } from 'react';

import { Cover } from '../components/Cover';
import { Button, Empty, Loaded, Page, Reveal, Skeleton } from '../components/ui';
import { Waveform } from '../components/Waveform';
import { useApi, useTitle } from '../hooks/useApi';
import { usePlayer } from '../store/player';

/** One station, moving in real time from the server's schedule. */
export function Station({ s, reload, i = 0 }) {
  const { source, status, tune, toggle } = usePlayer();
  const mine = source?.station?.id === s.id;
  const playing = mine && (status === 'playing' || status === 'loading');
  const [base] = useState(() => Date.now());
  const [offset, setOffset] = useState(s.now?.offset_ms ?? 0);
  const length = s.now?.track.duration_ms ?? 0;
  useEffect(() => {
    if (!s.now) return undefined;
    const t = setInterval(() => {
      const at = s.now.offset_ms + Date.now() - base;
      setOffset(Math.min(at, length));
      if (at > length + 800) { clearInterval(t); reload(); }
    }, 1000);
    return () => clearInterval(t);
  }, [s, base, length, reload]);
  return (
    <Reveal as="article" i={i} className={`station ${mine ? 'is-current' : ''}`}>
      <div className="station-art">{s.now ? <Cover track={s.now.track} /> : <span className="cover cover-radio"><Radio size={40} /></span>}</div>
      <div className="station-body">
        <h3>{s.name}</h3><p className="soft">{s.description}</p>
        {s.now ? <><p className="station-now"><b>{s.now.track.title}</b> <span className="soft">by {s.now.track.artist}</span></p><Waveform peaks={s.now.track.peaks} position={offset} duration={length} /><p className="soft small">Next: {s.now.next.title}</p></>
          : <p className="soft small">{s.available ? 'External stream' : 'Off air: this station has no playable tracks.'}</p>}
      </div>
      <Button kind={playing ? 'plain' : 'sound'} icon={playing ? Pause : Play} disabled={!s.available} aria-label={`${playing ? 'Stop' : 'Tune in to'} ${s.name}`} onClick={() => (playing ? toggle() : tune(s))}>{playing ? 'Stop' : 'Tune in'}</Button>
    </Reveal>
  );
}

export default function Radios() {
  useTitle('Radios');
  const q = useApi('/radios');
  return (
    <Page title="Radios" intro="Each station keeps going whether or not you are here. Tune in and you hear the same moment as everyone else.">
      <Loaded q={q} skeleton={<Skeleton rows={3} kind="card" />} empty={<Empty title="No stations are set up" />}>{(list) => <div className="stations">{list.map((s, i) => <Station key={s.id + (s.now?.track.id ?? '')} s={s} i={i} reload={q.reload} />)}</div>}</Loaded>
    </Page>
  );
}
