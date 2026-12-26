import { ListPlus, Play, Search, Upload } from 'lucide-react';
import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';

import { api } from '../api/client';
import { PlaylistCard, PlaylistForm, TrackList } from '../components/tracks';
import { Button, Dialog, Empty, Input, Loaded, More, Notice, Page, Select, Skeleton, Switch, Tabs } from '../components/ui';
import { useUser } from '../context/UserContext';
import { useApi, useDebounced, usePages, useSubmit, useTitle } from '../hooks/useApi';
import { usePlayer } from '../store/player';
import { notify } from '../store/ui';
import { readPeaks } from '../utils/peaks';
import { MOODS } from './VibeCompanion';

const TABS = [['all', 'All tracks'], ['playlists', 'Your playlists'], ['favorites', 'Favorites'], ['uploads', 'Your uploads']];

export default function Music() {
  useTitle('Music');
  const [params, setParams] = useSearchParams();
  const tab = TABS.some(([v]) => v === params.get('tab')) ? params.get('tab') : 'all';
  const [form, setForm] = useState(null);
  const nav = useNavigate();
  const [version, setVersion] = useState(0);
  return (
    <Page title="Music" actions={<><Button icon={Upload} onClick={() => setForm('upload')}>Upload</Button><Button kind="sound" icon={ListPlus} onClick={() => setForm('playlist')}>New playlist</Button></>}>
      <Tabs label="Music" value={tab} options={TABS} onChange={(t) => setParams(t === 'all' ? {} : { tab: t }, { replace: true })} />
      {tab === 'all' ? <All key={version} /> : tab === 'playlists' ? <Playlists onNew={() => setForm('playlist')} /> : tab === 'favorites' ? <Favorites /> : <Uploads key={version} onNew={() => setForm('upload')} />}
      {form === 'playlist' ? <PlaylistForm onClose={() => setForm(null)} onSaved={(p) => { notify(`${p.name} created`); nav(`/playlists/${p.id}`); }} /> : null}
      {form === 'upload' ? <UploadForm onClose={() => setForm(null)} onDone={() => { setForm(null); setVersion((v) => v + 1); setParams({ tab: 'uploads' }); }} /> : null}
    </Page>
  );
}

function All() {
  const [q, setQ] = useState('');
  const [genre, setGenre] = useState('');
  const [sort, setSort] = useState('title');
  const term = useDebounced(q);
  const list = usePages('/tracks', { q: term, genre, sort });
  const [genres, setGenres] = useState([]);
  if (list.data?.genres && list.data.genres.join() !== genres.join()) setGenres(list.data.genres);
  const play = usePlayer((s) => s.playTracks);
  return (
    <>
      <div className="filters">
        <div className="search"><Search size={18} aria-hidden="true" /><input type="search" aria-label="Filter tracks" placeholder="Title, artist or album" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <Select label="Genre" value={genre} onChange={(e) => setGenre(e.target.value)} options={[['', 'Every genre'], ...genres.map((g) => [g, g])]} />
        <Select label="Order" value={sort} onChange={(e) => setSort(e.target.value)} options={[['title', 'By title'], ['newest', 'Newest first']]} />
        {list.items.length ? <Button icon={Play} onClick={() => play(list.items, 0, genre || 'All tracks')}>Play these</Button> : null}
      </div>
      <Loaded q={list} empty={<Empty title="No tracks match">Try fewer letters, or another genre.</Empty>}>{() => <><TrackList tracks={list.items} label={genre || 'All tracks'} onDeleted={list.reload} /><More q={list} /></>}</Loaded>
    </>
  );
}
function Playlists({ onNew }) {
  const q = useApi('/playlists');
  return <Loaded q={q} skeleton={<Skeleton rows={4} kind="card" />} empty={<Empty title="No playlists yet" action={<Button kind="sound" icon={ListPlus} onClick={onNew}>New playlist</Button>}>Collect tracks for a bus ride, a study night or a party.</Empty>}>{(list) => <div className="cards">{list.map((p) => <PlaylistCard key={p.id} p={p} />)}</div>}</Loaded>;
}
function Favorites() {
  const q = useApi('/favorites');
  return <Loaded q={q} empty={<Empty title="No favorites yet">Press the heart on any track to keep it here.</Empty>}>{(list) => <TrackList tracks={list} label="Favorites" onFavorite={(t, on) => { if (!on) q.setData((d) => d.filter((x) => x.id !== t.id)); }} />}</Loaded>;
}
function Uploads({ onNew }) {
  const q = usePages('/tracks', { mine: true, sort: 'newest' });
  return <Loaded q={q} empty={<Empty title="You have not uploaded anything" action={<Button kind="sound" icon={Upload} onClick={onNew}>Upload a track</Button>}>Share your own recordings, or music you have permission to use.</Empty>}>{() => <><TrackList tracks={q.items} label="Your uploads" onDeleted={q.reload} /><More q={q} /></>}</Loaded>;
}

function UploadForm({ onClose, onDone }) {
  const { me } = useUser();
  const [file, setFile] = useState(null);
  const [f, setF] = useState({ title: '', artist: me.display_name, genre: '', mood: '', is_public: true, rights_confirmed: false });
  const { busy, error, submit } = useSubmit();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const save = (e) => {
    e.preventDefault();
    void submit(async () => {
      const t = await api.form('POST', '/tracks', { ...f, file, peaks: JSON.stringify(await readPeaks(file)) });
      notify(`${t.title} uploaded`);
      onDone();
    });
  };
  return (
    <Dialog title="Upload a track" onClose={onClose} footer={<Button kind="sound" type="submit" form="upload" icon={Upload} busy={busy} disabled={!file || !f.rights_confirmed}>{busy ? 'Uploading' : 'Upload'}</Button>}>
      <form id="upload" className="stack" onSubmit={save}>
        {error ? <Notice>{error.message}</Notice> : null}
        <Input label="Audio file" type="file" required accept="audio/mpeg,audio/mp4,audio/ogg,audio/flac,audio/wav,.mp3,.m4a,.ogg,.flac,.wav" hint="MP3, M4A, OGG, FLAC or WAV, up to 20 MB." onChange={(e) => { const x = e.target.files[0] ?? null; setFile(x); if (x && !f.title) setF({ ...f, title: x.name.replace(/\.[^.]+$/, '').slice(0, 120) }); }} />
        <Input label="Title" required maxLength={120} value={f.title} onChange={set('title')} />
        <Input label="Artist" required maxLength={120} value={f.artist} onChange={set('artist')} />
        <div className="pair"><Input label="Genre (optional)" maxLength={40} value={f.genre} onChange={set('genre')} /><Select label="Mood (optional)" value={f.mood} onChange={set('mood')} options={[['', 'Not set'], ...MOODS.map(([v, n]) => [v, n])]} /></div>
        <Switch label="Public" hint="Anyone on Musicly can play it." checked={f.is_public} onChange={(v) => setF({ ...f, is_public: v })} />
        <label className="check"><input type="checkbox" checked={f.rights_confirmed} onChange={(e) => setF({ ...f, rights_confirmed: e.target.checked })} />I made this recording, or I have permission to share it.</label>
      </form>
    </Dialog>
  );
}
