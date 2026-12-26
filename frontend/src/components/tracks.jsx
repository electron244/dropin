/** Track rows, playlist cards, and the actions they share. */
import { motion } from 'framer-motion';
import { AudioLines, Ellipsis, Heart, ListEnd, ListPlus, ListStart, Lock, Pause, Play, Share2, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { api } from '../api/client';
import { useApi, useSubmit } from '../hooks/useApi';
import { usePlayer } from '../store/player';
import { confirm, notify, useUI } from '../store/ui';
import { clock, count, length } from '../utils/format';
import { Cover, PlaylistCover } from './Cover';
import { Button, Dialog, Empty, IconButton, Input, Loaded, Menu, Notice, Switch } from './ui';

export function FavoriteButton({ track, onChange, size }) {
  const [on, setOn] = useState(track.is_favorite);
  const [seen, setSeen] = useState(track.is_favorite);
  if (seen !== track.is_favorite) { setSeen(track.is_favorite); setOn(track.is_favorite); }
  const { busy, submit } = useSubmit();
  const flip = () => submit(async () => {
    try {
      await (on ? api.del : api.put)(`/tracks/${track.id}/favorite`);
      setOn(!on);
      usePlayer.getState().patchTrack(track.id, { is_favorite: !on });
      onChange?.(track, !on);
    } catch (e) { notify(e.message, 'error'); }
  });
  return <IconButton icon={Heart} size={size} className="fav" on={on} disabled={busy} label={on ? `Remove ${track.title} from favorites` : `Add ${track.title} to favorites`} onClick={flip} />;
}

/** `tracks` is the list this row belongs to: playing one row queues the whole list. */
export function TrackRow({ track, tracks, i, label, note, onFavorite, onRemove, onDeleted, extra }) {
  const nav = useNavigate();
  const { current, status, source, playTracks, toggle, addToQueue } = usePlayer();
  const mine = source?.kind === 'queue' && current?.id === track.id;
  const playing = mine && (status === 'playing' || status === 'loading');
  const remove = () => confirm({
    title: `Delete ${track.title}?`, message: 'The file is removed, and the track leaves every playlist it is in. This cannot be undone.', action: 'Delete track', keep: 'Keep it',
    run: async () => { await api.del(`/tracks/${track.id}`); usePlayer.getState().dropTrack(track.id); notify('Track deleted'); onDeleted?.(track); },
  });
  return (
    <div className={`track ${mine ? 'is-current' : ''} ${track.available ? '' : 'is-off'}`}>
      <button type="button" className="track-play" disabled={!track.available} aria-label={playing ? `Pause ${track.title}` : `Play ${track.title}`} onClick={() => (mine ? toggle() : playTracks(tracks, i, label))}>
        <Cover track={track} size={46} /><span className="track-glyph">{playing ? <Pause size={20} fill="currentColor" /> : <Play size={20} fill="currentColor" />}</span>
      </button>
      <div className="track-name"><b><span>{track.title}</span>{playing && status === 'playing' ? <AudioLines size={16} className="live" aria-label="Playing" /> : null}</b>
        <span className="soft small">{track.available ? <>{track.artist}{track.is_public ? null : <Lock size={12} aria-label="Private" />}</> : 'Unavailable: the audio file is missing'}</span></div>
      <span className="track-note soft small">{note ?? track.genre}</span>
      <span className="track-time soft small">{clock(track.duration_ms)}</span>
      <div className="track-actions">
        {extra}
        <FavoriteButton track={track} onChange={onFavorite} />
        <Menu icon={Ellipsis} label={`More for ${track.title}`} items={[
          track.available && { label: 'Play next', icon: ListStart, run: () => addToQueue(track, true) },
          track.available && { label: 'Add to queue', icon: ListEnd, run: () => addToQueue(track) },
          { label: 'Add to playlist', icon: ListPlus, run: () => useUI.setState({ addingTrack: track }) },
          track.is_public && { label: 'Share on VibeBoard', icon: Share2, run: () => nav('/vibeboard', { state: { track } }) },
          onRemove && { label: 'Remove from playlist', icon: Trash2, run: () => onRemove(track) },
          track.is_mine && !onRemove && { label: 'Delete track', icon: Trash2, danger: true, run: remove },
        ]} />
      </div>
    </div>
  );
}
export function TrackList({ tracks, label, ...rest }) {
  return <div className="tracks">{tracks.map((t, i) => <TrackRow key={t.id} track={t} tracks={tracks} i={i} label={label} {...rest} />)}</div>;
}

/** A track attached to a post or a message. */
export function TrackChip({ track }) {
  const { current, status, source, playTracks, toggle } = usePlayer();
  const mine = source?.kind === 'queue' && current?.id === track.id;
  const playing = mine && (status === 'playing' || status === 'loading');
  return (
    <button type="button" className="chip-track" disabled={!track.available} aria-label={playing ? `Pause ${track.title}` : `Play ${track.title}`} onClick={() => (mine ? toggle() : playTracks([track]))}>
      <Cover track={track} size={44} /><span><b>{track.title}</b><span className="small">{track.available ? track.artist : 'Unavailable'}</span></span>{playing ? <Pause size={18} fill="currentColor" /> : <Play size={18} fill="currentColor" />}
    </button>
  );
}

export function PlaylistCard({ p }) {
  return (
    <motion.div whileHover={{ y: -4 }} transition={{ type: 'spring', stiffness: 400, damping: 26 }}>
      <Link className="playlist-card" to={`/playlists/${p.id}`}>
        <PlaylistCover covers={p.covers} /><b>{p.name}{p.is_public ? null : <Lock size={14} aria-label="Private" />}</b>
        <span className="soft small">{p.is_mine ? '' : `${p.owner.display_name}, `}{count(p.track_count, 'track')}{p.track_count ? `, ${length(p.duration_ms)}` : ''}</span>
      </Link>
    </motion.div>
  );
}

export function PlaylistForm({ playlist, onClose, onSaved }) {
  const [f, setF] = useState({ name: playlist?.name ?? '', description: playlist?.description ?? '', is_public: playlist?.is_public ?? true });
  const { busy, error, submit } = useSubmit();
  const save = (e) => { e.preventDefault(); void submit(async () => { onSaved(playlist ? await api.put(`/playlists/${playlist.id}`, f) : await api.post('/playlists', f)); }); };
  return (
    <Dialog title={playlist ? 'Edit playlist' : 'New playlist'} onClose={onClose} footer={<Button kind="sound" type="submit" form="playlist-form" busy={busy}>{playlist ? 'Save changes' : 'Create playlist'}</Button>}>
      <form id="playlist-form" onSubmit={save} className="stack">
        {error ? <Notice>{error.message}</Notice> : null}
        <Input label="Name" value={f.name} maxLength={80} required autoFocus onChange={(e) => setF({ ...f, name: e.target.value })} />
        <Input label="Description (optional)" area value={f.description} maxLength={300} onChange={(e) => setF({ ...f, description: e.target.value })} />
        <Switch label="Public" hint="Others can find and play it. Turn off to keep it to yourself." checked={f.is_public} onChange={(v) => setF({ ...f, is_public: v })} />
      </form>
    </Dialog>
  );
}

export function AddToPlaylist() {
  const { addingTrack: track, set } = useUI();
  return track ? <AddDialog key={track.id} track={track} close={() => set({ addingTrack: null })} /> : null;
}
function AddDialog({ track, close }) {
  const q = useApi('/playlists');
  const [creating, setCreating] = useState(false);
  const { busy, error, submit } = useSubmit();
  const add = (p) => submit(async () => { await api.post(`/playlists/${p.id}/tracks`, { track_id: track.id }); notify(`Added to ${p.name}`); close(); });
  if (creating) return <PlaylistForm onClose={() => setCreating(false)} onSaved={async (p) => { setCreating(false); await add(p); }} />;
  return (
    <Dialog title={`Add ${track.title} to a playlist`} onClose={close} footer={<Button icon={ListPlus} onClick={() => setCreating(true)}>New playlist</Button>}>
      {error ? <Notice>{error.message}</Notice> : null}
      <Loaded q={q} empty={<Empty title="You have no playlists yet">Create one and this track goes straight in.</Empty>}>
        {(list) => <div className="pick-list">{list.map((p) => <button key={p.id} type="button" disabled={busy} onClick={() => add(p)}><PlaylistCover covers={p.covers} size={44} /><span><b>{p.name}</b><span className="soft small">{count(p.track_count, 'track')}</span></span></button>)}</div>}
      </Loaded>
    </Dialog>
  );
}
