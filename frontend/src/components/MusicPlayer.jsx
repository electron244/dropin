import { AnimatePresence, Reorder, motion } from 'framer-motion';
import { ChevronDown, ChevronUp, GripVertical, ListMusic, LoaderCircle, Pause, Play, Radio, Repeat, Repeat1, Shuffle, SkipBack, SkipForward, Volume2, VolumeX, X } from 'lucide-react';
import { useEffect, useState } from 'react';

import { usePlayer } from '../store/player';
import { useUI } from '../store/ui';
import { clock, count } from '../utils/format';
import { Cover } from './Cover';
import { FavoriteButton } from './tracks';
import { IconButton } from './ui';
import { Waveform } from './Waveform';

function PlayButton({ big }) {
  const { status, toggle } = usePlayer();
  const on = status === 'playing' || status === 'loading';
  const Icon = status === 'loading' ? LoaderCircle : on ? Pause : Play;
  return <button type="button" className={`play ${big ? 'play-big' : ''} ${status === 'loading' ? 'spin' : ''}`} aria-label={on ? 'Pause' : 'Play'} onClick={toggle}><Icon size={big ? 30 : 22} fill={status === 'loading' ? 'none' : 'currentColor'} /></button>;
}
function Transport() {
  const { source, shuffle, repeat, toggleShuffle, cycleRepeat, next, previous } = usePlayer();
  const queue = source?.kind === 'queue';
  return (
    <div className="transport">
      {queue ? <IconButton icon={Shuffle} size={18} on={shuffle} label="Shuffle" onClick={toggleShuffle} /> : null}
      {queue ? <IconButton icon={SkipBack} label="Previous track" onClick={previous} /> : null}
      <PlayButton />
      {queue ? <IconButton icon={SkipForward} label="Next track" onClick={() => next()} /> : null}
      {queue ? <IconButton icon={repeat === 'one' ? Repeat1 : Repeat} size={18} on={repeat !== 'off'} label={{ off: 'Repeat is off', all: 'Repeating the queue', one: 'Repeating this track' }[repeat]} onClick={cycleRepeat} /> : null}
    </div>
  );
}
function Progress() {
  const { source, current, position, duration, seek } = usePlayer();
  if (source?.kind === 'stream') return <p className="soft small">Live stream</p>;
  return <div className="progress"><span className="small">{clock(position)}</span><Waveform peaks={current?.peaks} position={position} duration={duration} onSeek={source?.kind === 'queue' ? seek : undefined} /><span className="small">{clock(duration)}</span></div>;
}
function Name() {
  const { current, source, error } = usePlayer();
  const station = source?.kind !== 'queue' ? source?.station : null;
  return (
    <div className="now-name">
      <b>{current?.title ?? station?.name}</b>
      {error ? <span className="small field-error" role="alert">{error}</span> : <span className="small soft">{station && current ? `${station.name}: ${current.artist}` : current?.artist ?? station?.description}</span>}
    </div>
  );
}
const Art = ({ size }) => { const c = usePlayer((s) => s.current); return c ? <Cover track={c} size={size} /> : <span className="cover cover-radio" style={{ width: size, height: size }}><Radio /></span>; };

function Volume() {
  const { volume, muted, setVolume, toggleMute } = usePlayer();
  const v = muted ? 0 : volume;
  return <div className="volume"><IconButton icon={v ? Volume2 : VolumeX} label={muted ? 'Unmute' : 'Mute'} onClick={toggleMute} /><input type="range" min="0" max="1" step="0.02" value={v} aria-label="Volume" style={{ '--v': `${v * 100}%` }} onChange={(e) => setVolume(Number(e.target.value))} /></div>;
}

function Queue() {
  const { queue, index, source, jump, removeFromQueue, reorderQueue, moveInQueue } = usePlayer();
  if (source?.kind !== 'queue') return <p className="soft">Radio plays its own schedule, so there is no queue. Choose a track to start one.</p>;
  const upcoming = queue.slice(index + 1);
  return (
    <div className="queue">
      <h3>Next up{upcoming.length ? <span className="soft small">{count(upcoming.length, 'track')}</span> : null}</h3>
      {!upcoming.length ? <p className="soft">Nothing after this. Use “Add to queue” on any track.</p> : null}
      <Reorder.Group axis="y" values={upcoming} onReorder={reorderQueue} as="ol">
        {upcoming.map((t, n) => {
          const at = index + 1 + n;
          return (
            <Reorder.Item key={t.id} value={t} className="queue-item">
              <GripVertical size={16} className="grip" aria-hidden="true" />
              <button type="button" className="queue-pick" onClick={() => jump(at)} aria-label={`Play ${t.title}`}><Cover track={t} size={38} /><span><b>{t.title}</b><span className="soft small">{t.artist}</span></span></button>
              <IconButton icon={ChevronUp} size={16} label={`Move ${t.title} up`} disabled={n === 0} onClick={() => moveInQueue(at, at - 1)} />
              <IconButton icon={ChevronDown} size={16} label={`Move ${t.title} down`} disabled={at === queue.length - 1} onClick={() => moveInQueue(at, at + 1)} />
              <IconButton icon={X} size={16} label={`Remove ${t.title} from the queue`} onClick={() => removeFromQueue(at)} />
            </Reorder.Item>
          );
        })}
      </Reorder.Group>
    </div>
  );
}

export function MusicPlayer() {
  const { source, current, position, duration } = usePlayer();
  const { queueOpen, set } = useUI();
  const [full, setFull] = useState(false);
  useEffect(() => {
    const keys = (e) => {
      const el = e.target;
      // A game marks itself with data-own-keys while it needs the space bar.
      if (e.code !== 'Space' || el.closest?.('input, textarea, select, button, a, [role=slider], [role=tab]') || document.querySelector('dialog[open], [data-own-keys]')) return;
      e.preventDefault();
      usePlayer.getState().toggle();
    };
    window.addEventListener('keydown', keys);
    return () => window.removeEventListener('keydown', keys);
  }, []);
  useEffect(() => {
    if (!full) return undefined;
    const esc = (e) => { if (e.key === 'Escape') setFull(false); };
    window.addEventListener('keydown', esc);
    return () => window.removeEventListener('keydown', esc);
  }, [full]);
  if (!source) return null;
  return (
    <>
      <motion.section className="player" aria-label="Music player" initial={{ y: 90 }} animate={{ y: 0 }} transition={{ type: 'spring', stiffness: 320, damping: 34 }}>
        <span className="player-line" style={{ transform: `scaleX(${duration ? position / duration : 0})` }} />
        <div className="player-now"><Art size={52} /><Name />{current ? <FavoriteButton track={current} /> : null}</div>
        <button type="button" className="player-open" aria-label="Open the full player" onClick={() => setFull(true)} />
        <div className="player-mid"><Transport /><Progress /></div>
        <div className="player-side"><Volume /><IconButton icon={ListMusic} on={queueOpen} label="Queue" onClick={() => set({ queueOpen: !queueOpen })} /></div>
        <div className="player-mini"><PlayButton /></div>
      </motion.section>
      <AnimatePresence>
        {queueOpen ? <motion.aside key="queue" className="queue-panel" aria-label="Queue" initial={{ x: 340 }} animate={{ x: 0 }} exit={{ x: 340 }} transition={{ type: 'spring', stiffness: 380, damping: 40 }}><header><h2>Queue</h2><IconButton icon={X} label="Close queue" onClick={() => set({ queueOpen: false })} /></header><Queue /></motion.aside> : null}
        {full ? (
          <motion.div key="full" className="player-full" role="dialog" aria-modal="true" aria-label="Now playing" initial={{ y: '100%' }} animate={{ y: 0 }} exit={{ y: '100%' }} transition={{ type: 'spring', stiffness: 340, damping: 38 }}>
            <IconButton icon={ChevronDown} size={26} label="Close the full player" onClick={() => setFull(false)} />
            <Art size="100%" />
            <div className="player-now"><Name />{current ? <FavoriteButton track={current} size={24} /> : null}</div>
            <Progress /><Transport /><Queue />
          </motion.div>
        ) : null}
      </AnimatePresence>
    </>
  );
}
