import { Play, RotateCcw } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';

import { api } from '../api/client';
import { Cover } from '../components/Cover';
import { Button, Loaded, Notice, Page } from '../components/ui';
import { useApi, useTitle } from '../hooks/useApi';
import { pauseForGame, usePlayer } from '../store/player';
import { judge, offBeat, scoreTaps } from '../utils/beat';

const ROUND_MS = 20000;
const SKIP = 0.28; // start where the drums are in

export default function TapTheBeat() {
  useTitle('Tap the Beat');
  const q = useApi('/games/beat');
  const [track, setTrack] = useState(null);
  return (
    <Page title="Tap the Beat" tone="narrow" intro="Press the space bar or tap the pad on every beat. Scores are measured on your device, so this one only tracks your own best.">
      {track ? <Round key={track.id} track={track} onDone={q.reload} onBack={() => setTrack(null)} /> : (
        <Loaded q={q}>{(list) => <div className="pick-list big">{list.map(({ track: t, best }) => <button key={t.id} type="button" disabled={!t.available} onClick={() => setTrack(t)}><Cover track={t} size={52} /><span><b>{t.title}</b><span className="soft small">{t.bpm} beats a minute</span></span><b>{best === null ? 'Not played' : `Best ${best}`}</b></button>)}</div>}</Loaded>
      )}
    </Page>
  );
}

function Round({ track, onDone, onBack }) {
  const audio = useRef(null);
  const taps = useRef([]);
  const from = useRef(0);
  const frame = useRef(0);
  const [phase, setPhase] = useState('ready'); // ready | loading | playing | done | error
  const [left, setLeft] = useState(ROUND_MS);
  const [hit, setHit] = useState(null);
  const [result, setResult] = useState(null);
  const { volume, muted } = usePlayer();

  const finish = useCallback(async () => {
    audio.current.pause();
    const score = scoreTaps(taps.current, track.bpm, from.current, from.current + ROUND_MS);
    setPhase('done');
    setResult({ score });
    try { setResult({ score, ...(await api.post('/games/beat', { track_id: track.id, score })) }); onDone(); } catch (e) { setResult({ score, error: e.message }); }
  }, [track, onDone]);

  useEffect(() => { const a = new Audio(); audio.current = a; return () => { cancelAnimationFrame(frame.current); a.pause(); a.removeAttribute('src'); }; }, []);
  const start = () => {
    pauseForGame();
    const a = audio.current;
    taps.current = [];
    setHit(null); setResult(null); setLeft(ROUND_MS); setPhase('loading');
    a.volume = muted ? 0 : volume;
    a.src = track.audio_url;
    a.onloadedmetadata = () => { a.currentTime = (track.duration_ms * SKIP) / 1000; };
    a.onerror = () => setPhase('error');
    a.onplaying = () => {
      if (a.currentTime < 1) return; // still seeking
      a.onplaying = null;
      from.current = a.currentTime * 1000;
      setPhase('playing');
      const tick = () => {
        const passed = a.currentTime * 1000 - from.current;
        setLeft(Math.max(0, ROUND_MS - passed));
        if (passed >= ROUND_MS || a.ended) void finish(); else frame.current = requestAnimationFrame(tick);
      };
      cancelAnimationFrame(frame.current);
      frame.current = requestAnimationFrame(tick);
    };
    a.play().catch(() => setPhase('error'));
  };
  const tap = useCallback(() => {
    const at = audio.current.currentTime * 1000;
    taps.current.push(at);
    const off = offBeat(at, track.bpm);
    setHit({ ...judge(off), off, id: taps.current.length });
  }, [track.bpm]);
  useEffect(() => {
    if (phase !== 'playing') return undefined;
    const keys = (e) => { if (e.code === 'Space' && !e.repeat) { e.preventDefault(); tap(); } };
    window.addEventListener('keydown', keys);
    return () => window.removeEventListener('keydown', keys);
  }, [phase, tap]);

  return (
    <div className="stage" data-own-keys>
      <div className="stage-top"><span>{track.title}, {track.bpm} beats a minute</span><b>{phase === 'playing' ? `${Math.ceil(left / 1000)} s` : ''}</b></div>
      {phase === 'playing' || phase === 'loading' ? (
        <>
          <button type="button" className={`pad pad-${hit ? (hit.points === 1 ? 'good' : hit.points ? 'near' : 'off') : 'idle'}`} disabled={phase === 'loading'} onPointerDown={(e) => { e.preventDefault(); tap(); }} aria-label="Tap on the beat"><span key={hit?.id} className="pad-ring" /><b>{phase === 'loading' ? 'Loading' : hit ? hit.label : 'Tap'}</b></button>
          <div className="meter" aria-hidden="true"><i />{hit ? <b style={{ left: `${50 + (hit.off / (30000 / track.bpm)) * 48}%` }} /> : null}</div>
        </>
      ) : phase === 'done' ? (
        <><h2 className="score">{result.score}<span> of 100</span></h2><p aria-live="polite">{result.error ? `Your score was not saved. ${result.error}` : result.is_best ? 'Your best on this track.' : result.best !== undefined ? `Your best is ${result.best}.` : 'Saving'}</p><div className="row"><Button kind="sound" icon={RotateCcw} onClick={start}>Play again</Button><Button onClick={onBack}>Choose another track</Button></div></>
      ) : (
        <>{phase === 'error' ? <Notice>This track could not be played.</Notice> : <p>Twenty seconds. Listen for the kick drum, or the pulse if there is none.</p>}<div className="row"><Button kind="sound" icon={Play} onClick={start}>Start</Button><Button onClick={onBack}>Choose another track</Button></div></>
      )}
    </div>
  );
}
