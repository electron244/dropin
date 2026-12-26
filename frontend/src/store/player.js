/** Playback. One <audio> element drives everything; what the interface shows is what that element reports. */
import { create } from 'zustand';

import { api } from '../api/client';
import { move, nextIndex, removeAt, shuffleAfter } from '../utils/queue';
import { notify } from './ui';

const audio = new Audio();
audio.preload = 'auto';

const PREFS = 'musicly.player';
const saved = (() => { try { return JSON.parse(localStorage.getItem(PREFS)) ?? {}; } catch { return {}; } })();

/** Time really heard of the current track. Seeking does not add to it. */
const heard = { ms: 0, at: null, sent: false };
let userId = null;
let failures = 0;
let keepPlaying = true;

export const usePlayer = create((set, get) => ({
  source: null, // null | {kind: 'queue', label} | {kind: 'radio', station} | {kind: 'stream', station}
  queue: [],
  index: -1,
  current: null,
  status: 'idle', // idle | loading | playing | paused | error
  error: '',
  position: 0,
  duration: 0,
  volume: saved.volume ?? 0.8,
  muted: false,
  repeat: saved.repeat ?? 'off',
  shuffle: saved.shuffle ?? false,

  playTracks(tracks, start = 0, label = '') {
    const playable = tracks.filter((t) => t.available);
    const first = tracks[start];
    if (first && !first.available) { notify(`${first.title} has no playable audio.`, 'error'); return; }
    if (!playable.length) { notify('Nothing here can be played yet.', 'error'); return; }
    const index = Math.max(0, first ? playable.findIndex((t) => t.id === first.id) : 0);
    // With shuffle on, the chosen track goes first and the rest are mixed.
    const queue = get().shuffle ? shuffleAfter([playable[index], ...playable.filter((_, i) => i !== index)], 0) : playable;
    set({ source: { kind: 'queue', label }, queue, index: get().shuffle ? 0 : index });
    start_(true);
  },
  toggle() {
    const s = get();
    if (!s.current && s.source?.kind !== 'stream') return;
    if (s.status === 'playing' || s.status === 'loading') { audio.pause(); set({ status: 'paused' }); return; }
    if (s.source?.kind === 'radio') { void get().tune(s.source.station); return; } // radio rejoins the live point
    if (s.status === 'error' || !audio.src) { start_(true, s.position); return; }
    play_();
  },
  next(ended = false) {
    const s = get();
    if (s.source?.kind !== 'queue') return;
    const i = nextIndex(s, ended);
    if (i >= 0) { set({ index: i }); start_(true); return; }
    if (ended && keepPlaying && s.current?.mood) void continueWith(s.current);
    else { audio.pause(); set({ status: 'paused', position: ended ? 0 : s.position }); if (ended) audio.currentTime = 0; }
  },
  previous() {
    const s = get();
    if (s.source?.kind !== 'queue') return;
    if (audio.currentTime > 3 || s.index <= 0) { get().seek(0); return; }
    set({ index: s.index - 1 });
    start_(true);
  },
  seek(ms) {
    const s = get();
    if (s.source?.kind !== 'queue' || !s.duration) return;
    const to = Math.max(0, Math.min(ms, s.duration - 250));
    audio.currentTime = to / 1000;
    heard.at = null;
    set({ position: to });
  },
  setVolume(volume) { set({ volume, muted: false }); },
  toggleMute() { set((s) => ({ muted: !s.muted })); },
  cycleRepeat() { set((s) => ({ repeat: { off: 'all', all: 'one', one: 'off' }[s.repeat] })); },
  toggleShuffle() { set((s) => ({ shuffle: !s.shuffle, queue: s.shuffle ? s.queue : shuffleAfter(s.queue, s.index) })); },

  jump(index) { set({ index }); start_(true); },
  addToQueue(track, next = false) {
    if (!track.available) { notify(`${track.title} has no playable audio.`, 'error'); return; }
    const s = get();
    if (s.source?.kind !== 'queue' || !s.queue.length) { get().playTracks([track]); return; }
    if (s.queue.some((t) => t.id === track.id)) { notify(`${track.title} is already in the queue.`); return; }
    const queue = [...s.queue];
    queue.splice(next ? s.index + 1 : queue.length, 0, track);
    set({ queue });
    notify(next ? `${track.title} plays next` : `${track.title} added to the queue`);
  },
  removeFromQueue(at) {
    const s = get();
    if (at === s.index) return;
    set(removeAt(s.queue, s.index, at));
  },
  reorderQueue(upcoming) { set((s) => ({ queue: [...s.queue.slice(0, s.index + 1), ...upcoming] })); },
  moveInQueue(from, to) { if (to > get().index) set((s) => ({ queue: move(s.queue, from, to) })); },

  /** Joins a station where it is now, so everyone listening hears the same moment. */
  async tune(station) {
    set({ source: { kind: station.kind === 'stream' ? 'stream' : 'radio', station }, queue: [], index: -1, status: 'loading', error: '' });
    if (station.kind === 'stream') {
      set({ current: null, position: 0, duration: 0 });
      load_(station.stream_url);
      play_();
      return;
    }
    try {
      const fresh = (await api.get('/radios')).find((r) => r.id === station.id);
      if (!stillOn(station)) return;
      if (!fresh?.now) throw new Error('off air');
      set({ source: { kind: 'radio', station: fresh }, current: fresh.now.track, duration: fresh.now.track.duration_ms, position: fresh.now.offset_ms });
      load_(fresh.now.track.audio_url, fresh.now.offset_ms);
      play_();
    } catch {
      if (stillOn(station)) set({ status: 'error', error: 'This station cannot be reached right now.' });
    }
  },
  stop() {
    audio.pause();
    audio.removeAttribute('src');
    set({ source: null, queue: [], index: -1, current: null, status: 'idle', error: '', position: 0, duration: 0 });
  },
  /** Reflects favourite changes made anywhere in the app. */
  patchTrack(id, patch) {
    const fix = (t) => (t?.id === id ? { ...t, ...patch } : t);
    set((s) => ({ queue: s.queue.map(fix), current: fix(s.current) }));
  },
  dropTrack(id) {
    const s = get();
    if (s.current?.id === id) { get().stop(); return; }
    const at = s.queue.findIndex((t) => t.id === id);
    if (at >= 0) set(removeAt(s.queue, s.index, at));
  },
}));

const { getState, setState, subscribe } = usePlayer;
const stillOn = (station) => ['radio', 'stream'].includes(getState().source?.kind) && getState().source.station.id === station.id;

function load_(url, offset = 0) {
  Object.assign(heard, { ms: 0, at: null, sent: false });
  audio.src = url;
  if (offset > 0) audio.addEventListener('loadedmetadata', () => { audio.currentTime = offset / 1000; }, { once: true });
}

function start_(autoplay, offset = 0) {
  const s = getState();
  const t = s.queue[s.index];
  if (!t) return;
  setState({ current: t, position: offset, duration: t.duration_ms, status: autoplay ? 'loading' : 'paused', error: '' });
  load_(t.audio_url, offset);
  if (autoplay) play_();
}

function play_() {
  setState((s) => ({ status: s.status === 'playing' ? s.status : 'loading', error: '' }));
  audio.play().catch((e) => {
    if (e.name === 'AbortError') return; // replaced by a newer track
    if (e.name === 'NotAllowedError') setState({ status: 'paused', error: 'Your browser is waiting for you. Press play to start.' });
    // Loading problems are reported by the 'error' event.
  });
}

async function continueWith(last) {
  try {
    const { tracks } = await api.get('/companion', { mood: last.mood });
    const s = getState();
    if (s.current?.id !== last.id) return;
    const more = tracks.filter((t) => t.id !== last.id);
    if (!more.length) throw new Error('nothing similar');
    setState({ queue: [...s.queue, ...more], index: s.queue.length, source: { kind: 'queue', label: `More ${last.mood} tracks` } });
    start_(true);
  } catch {
    audio.currentTime = 0;
    setState({ status: 'paused', position: 0 });
  }
}

function countListen() {
  const s = getState();
  if (heard.sent || !s.current || heard.ms < Math.min(30000, s.current.duration_ms / 2)) return;
  heard.sent = true;
  // A failed count is not worth interrupting music for.
  api.post(`/tracks/${s.current.id}/plays`, { listened_ms: Math.round(heard.ms) }).catch(() => {});
}

audio.addEventListener('timeupdate', () => {
  const at = audio.currentTime * 1000;
  if (heard.at !== null && at > heard.at && at - heard.at < 2000) heard.ms += at - heard.at;
  heard.at = at;
  setState({ position: at });
  countListen();
});
audio.addEventListener('durationchange', () => { if (Number.isFinite(audio.duration)) setState({ duration: audio.duration * 1000 }); });
audio.addEventListener('playing', () => { failures = 0; setState({ status: 'playing', error: '' }); });
audio.addEventListener('waiting', () => { if (!audio.paused) setState({ status: 'loading' }); });
audio.addEventListener('pause', () => { if (!audio.ended && getState().status === 'playing') setState({ status: 'paused' }); });
audio.addEventListener('ended', () => {
  const s = getState();
  if (s.source?.kind === 'radio') { void s.tune(s.source.station); return; }
  s.next(true);
});
audio.addEventListener('error', () => {
  if (!audio.getAttribute('src')) return;
  const s = getState();
  const name = s.source?.kind === 'stream' ? s.source.station.name : s.current?.title;
  setState({ status: 'error', error: `${name} could not be played.` });
  failures += 1;
  if (s.source?.kind === 'queue' && failures < 3 && s.index + 1 < s.queue.length) {
    notify(`${name} could not be played. Moving on.`, 'error');
    s.next();
  }
});

let last = {};
subscribe((s) => {
  audio.volume = s.volume;
  audio.muted = s.muted;
  if (s.volume !== last.volume || s.repeat !== last.repeat || s.shuffle !== last.shuffle) {
    try { localStorage.setItem(PREFS, JSON.stringify({ volume: s.volume, repeat: s.repeat, shuffle: s.shuffle })); } catch { /* storage may be blocked */ }
  }
  if ('mediaSession' in navigator && (s.current !== last.current || s.status !== last.status)) {
    navigator.mediaSession.metadata = s.current ? new MediaMetadata({ title: s.current.title, artist: s.current.artist, album: s.current.album }) : null;
    navigator.mediaSession.playbackState = s.status === 'playing' ? 'playing' : s.current ? 'paused' : 'none';
  }
  last = s;
});
audio.volume = getState().volume;

if ('mediaSession' in navigator) {
  const on = (name, fn) => { try { navigator.mediaSession.setActionHandler(name, fn); } catch { /* not supported here */ } };
  on('play', () => { if (getState().status !== 'playing') getState().toggle(); });
  on('pause', () => { if (getState().status === 'playing') getState().toggle(); });
  on('nexttrack', () => getState().next());
  on('previoustrack', () => getState().previous());
}

// The queue survives a refresh. It comes back paused, because browsers block sound until you press something.
const key = () => `musicly.queue.${userId}`;
function remember() {
  const s = getState();
  if (!userId) return;
  try {
    if (s.source?.kind === 'queue' && s.current) localStorage.setItem(key(), JSON.stringify({ ids: s.queue.map((t) => t.id), index: s.index, position: Math.round(s.position), label: s.source.label }));
    else localStorage.removeItem(key());
  } catch { /* storage may be blocked */ }
}
window.addEventListener('pagehide', remember);
setInterval(remember, 5000);

export const setKeepPlaying = (on) => { keepPlaying = on; };
export async function startSession(id) {
  if (userId === id) return;
  userId = id;
  let old;
  try { old = JSON.parse(localStorage.getItem(key())); } catch { return; }
  if (!old?.ids?.length) return;
  const found = await Promise.all(old.ids.slice(0, 60).map((tid) => api.get(`/tracks/${tid}`).catch(() => null)));
  if (getState().source || userId !== id) return;
  const wanted = old.ids[old.index];
  const queue = found.filter((t) => t?.available);
  const index = queue.findIndex((t) => t.id === wanted);
  if (index < 0) return;
  setState({ source: { kind: 'queue', label: old.label }, queue, index });
  start_(false, old.position);
}
export function endSession() {
  getState().stop();
  userId = null;
}
/** Lets a game borrow the speakers. */
export const pauseForGame = () => { if (['playing', 'loading'].includes(getState().status)) getState().toggle(); };
