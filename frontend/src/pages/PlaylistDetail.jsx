import { Reorder } from 'framer-motion';
import { ChevronDown, ChevronUp, GripVertical, Lock, Pencil, Play, Share2, Shuffle, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';

import { api } from '../api/client';
import { PlaylistCover } from '../components/Cover';
import { PlaylistForm, TrackList, TrackRow } from '../components/tracks';
import { Button, Empty, IconButton, Loaded } from '../components/ui';
import { useApi, useTitle } from '../hooks/useApi';
import { usePlayer } from '../store/player';
import { confirm, notify } from '../store/ui';
import { count, length } from '../utils/format';
import { move } from '../utils/queue';

export default function PlaylistDetail() {
  const { id } = useParams();
  const q = useApi(`/playlists/${id}`);
  useTitle(q.data?.name ?? 'Playlist');
  return <div className="page"><Loaded q={q}>{(p) => <Detail p={p} q={q} />}</Loaded></div>;
}

function Detail({ p, q }) {
  const nav = useNavigate();
  const [editing, setEditing] = useState(false);
  const { playTracks, toggleShuffle, shuffle } = usePlayer();
  const tracks = p.tracks;
  const save = async (next) => {
    if (next.every((t, i) => t.id === p.tracks[i]?.id)) return;
    try { q.setData(await api.put(`/playlists/${p.id}/order`, { track_ids: next.map((t) => t.id) })); } catch (e) { notify(e.message, 'error'); void q.reload(); }
  };
  const reorder = (next) => q.setData({ ...p, tracks: next, saved: p.saved ?? p.tracks });
  const settle = () => { if (p.saved) { const before = p.saved; if (!tracks.every((t, i) => t.id === before[i]?.id)) void api.put(`/playlists/${p.id}/order`, { track_ids: tracks.map((t) => t.id) }).then(q.setData, (e) => { notify(e.message, 'error'); void q.reload(); }); } };
  const step = (i, by) => save(move(tracks, i, i + by));
  const drop = async (t) => { try { q.setData(await api.del(`/playlists/${p.id}/tracks/${t.id}`)); notify(`${t.title} removed`); } catch (e) { notify(e.message, 'error'); } };
  const remove = () => confirm({ title: `Delete ${p.name}?`, message: 'The playlist is gone for good. The tracks stay in Musicly.', action: 'Delete playlist', keep: 'Keep it', run: async () => { await api.del(`/playlists/${p.id}`); notify('Playlist deleted'); nav('/music?tab=playlists'); } });
  const canOrder = p.is_mine && !p.hidden_tracks;
  return (
    <>
      <header className="playlist-head">
        <PlaylistCover covers={p.covers} />
        <div>
          <h1>{p.name}</h1>
          {p.description ? <p>{p.description}</p> : null}
          <p className="soft"><Link to={`/people/${p.owner.username}`}>{p.owner.display_name}</Link>, {count(p.track_count, 'track')}{p.track_count ? `, ${length(p.duration_ms)}` : ''}{p.is_public ? '' : <> <Lock size={14} aria-hidden="true" /> only you can see this</>}</p>
          <div className="row">
            <Button kind="sound" icon={Play} disabled={!tracks.length} onClick={() => playTracks(tracks, 0, p.name)}>Play</Button>
            <Button icon={Shuffle} disabled={!tracks.length} onClick={() => { if (!shuffle) toggleShuffle(); playTracks(tracks, Math.floor(Math.random() * tracks.length), p.name); }}>Shuffle</Button>
            {p.is_public ? <Button icon={Share2} onClick={() => nav('/vibeboard', { state: { playlist: p } })}>Share</Button> : null}
            {p.is_mine ? <><IconButton icon={Pencil} label="Edit playlist" onClick={() => setEditing(true)} /><IconButton icon={Trash2} label="Delete playlist" onClick={remove} /></> : null}
          </div>
        </div>
      </header>
      {p.hidden_tracks ? <p className="soft small">{count(p.hidden_tracks, 'track')} in this playlist {p.hidden_tracks === 1 ? 'is' : 'are'} private and not shown.</p> : null}
      {!tracks.length ? <Empty title="This playlist is empty" action={p.is_mine ? <Button kind="sound" to="/music">Find tracks</Button> : null}>{p.is_mine ? 'Open the menu on any track and choose “Add to playlist”.' : null}</Empty>
        : canOrder ? (
          <Reorder.Group axis="y" as="div" values={tracks} onReorder={reorder} className="tracks">
            {tracks.map((t, i) => (
              <Reorder.Item as="div" key={t.id} value={t} onDragEnd={settle} className="sortable">
                <GripVertical size={16} className="grip" aria-hidden="true" />
                <TrackRow track={t} tracks={tracks} i={i} label={p.name} onRemove={drop} extra={<span className="nudge"><IconButton icon={ChevronUp} size={16} label={`Move ${t.title} up`} disabled={!i} onClick={() => step(i, -1)} /><IconButton icon={ChevronDown} size={16} label={`Move ${t.title} down`} disabled={i === tracks.length - 1} onClick={() => step(i, 1)} /></span>} />
              </Reorder.Item>
            ))}
          </Reorder.Group>
        ) : <TrackList tracks={tracks} label={p.name} onRemove={p.is_mine ? drop : undefined} />}
      {editing ? <PlaylistForm playlist={p} onClose={() => setEditing(false)} onSaved={(next) => { q.setData(next); setEditing(false); notify('Playlist saved'); }} /> : null}
    </>
  );
}
