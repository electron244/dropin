import { Play, RotateCcw } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import { api } from '../api/client';
import { Button, Notice, Page } from '../components/ui';
import { useSubmit, useTitle } from '../hooks/useApi';
import { pauseForGame, usePlayer } from '../store/player';

export default function NameThatTrack() {
  useTitle('Name That Track');
  const [round, setRound] = useState(null);
  const [shown, setShown] = useState(null); // the answer just given, on screen before the next question
  const [sound, setSound] = useState('idle');
  const audio = useRef(null);
  const { busy, error, submit } = useSubmit();
  const volume = usePlayer((s) => (s.muted ? 0 : s.volume));
  useEffect(() => { const a = new Audio(); audio.current = a; return () => { a.pause(); a.removeAttribute('src'); }; }, []);
  useEffect(() => { if (audio.current) audio.current.volume = volume; }, [volume]);

  const hear = (r) => {
    const a = audio.current;
    setSound('loading');
    a.src = r.clip_url;
    a.onloadedmetadata = () => { a.currentTime = r.start_ms / 1000; };
    a.onplaying = () => setSound('playing');
    a.onerror = () => setSound('error');
    a.play().catch((e) => { if (e.name === 'NotAllowedError') setSound('blocked'); });
  };
  const start = () => submit(async () => { pauseForGame(); setShown(null); const r = await api.post('/games/quiz'); setRound(r); hear(r); });
  const pick = (choice) => submit(async () => {
    const r = await api.post(`/games/quiz/${round.id}/answer`, { choice });
    audio.current.pause();
    setShown({ ...r.history.at(-1), n: r.history.length });
    setRound(r);
  });
  const next = () => { setShown(null); hear(round); };
  const pickRef = useRef(pick);
  useEffect(() => { pickRef.current = pick; });
  const answering = round && !round.finished && !shown;
  useEffect(() => {
    if (!answering) return undefined;
    const keys = (e) => { const i = '1234'.indexOf(e.key); if (i >= 0 && e.key && !e.target.closest('input')) pickRef.current(i); };
    window.addEventListener('keydown', keys);
    return () => window.removeEventListener('keydown', keys);
  }, [answering]);

  const options = shown?.options ?? round?.options;
  return (
    <Page title="Name That Track" tone="narrow">
      {error ? <Notice>{error.message}</Notice> : null}
      {!round ? <div className="stage"><p>Five clips from the library. Your player pauses while you play.</p><Button kind="sound" icon={Play} busy={busy} onClick={start}>Start</Button></div> : null}
      {round && (answering || shown) ? (
        <div className="stage">
          <div className="stage-top"><span>Question {shown ? shown.n : round.question + 1} of {round.total}</span><b>{round.score} points</b></div>
          <div className={`listening ${sound === 'playing' && !shown ? 'on' : ''}`} aria-hidden="true">{Array.from({ length: 24 }, (_, i) => <i key={i} style={{ animationDelay: `${(i * 137) % 700}ms` }} />)}</div>
          {sound === 'blocked' || sound === 'error' ? <Notice>{sound === 'error' ? 'This clip did not load.' : 'Your browser is waiting for you.'} <button type="button" className="link" onClick={() => hear(round)}>Play the clip</button></Notice> : null}
          <div className="answers">{options.map((o, i) => <button key={o} type="button" disabled={busy || !!shown} className={shown ? (i === shown.right ? 'right' : i === shown.choice ? 'wrong' : '') : ''} onClick={() => pick(i)}><kbd>{i + 1}</kbd>{o}</button>)}</div>
          <div aria-live="polite">{shown ? <div className="row"><b>{shown.points ? `Right, ${shown.points} points` : `It was ${shown.options[shown.right]}`}</b><Button kind="sound" autoFocus onClick={round.finished ? () => setShown(null) : next}>{round.finished ? 'See your score' : 'Next clip'}</Button></div> : null}</div>
        </div>
      ) : null}
      {round?.finished && !shown ? (
        <div className="stage"><h2 className="score">{round.score}<span> of 500</span></h2><ul className="results">{round.history.map((h, i) => <li key={i}><span>{h.options[h.right]}</span><b>{h.points ? `${h.points} points` : 'Missed'}</b></li>)}</ul><div className="row"><Button kind="sound" icon={RotateCcw} busy={busy} onClick={start}>Play again</Button><Button to="/games">See the table</Button></div></div>
      ) : null}
    </Page>
  );
}
