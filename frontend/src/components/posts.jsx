import { AnimatePresence, motion } from 'framer-motion';
import { Ellipsis, Heart, MessageSquare, Music2, Pencil, Send, Trash2, UsersRound, X } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { api } from '../api/client';
import { useApi, useDebounced, useSubmit } from '../hooks/useApi';
import { confirm, notify } from '../store/ui';
import { ago, count } from '../utils/format';
import { Cover, PlaylistCover } from './Cover';
import { TrackChip } from './tracks';
import { Avatar, Button, Dialog, Empty, Field, IconButton, Input, Loaded, Menu, Notice, PersonLink, Switch } from './ui';

export function PlaylistChip({ playlist: p }) {
  return <Link className="chip-track" to={`/playlists/${p.id}`}><PlaylistCover covers={p.covers} size={44} /><span><b>{p.name}</b><span className="small">Playlist, {count(p.track_count, 'track')}</span></span></Link>;
}

/** Choose a public track to attach to a post or message. */
export function TrackPicker({ onPick, onClose }) {
  const [q, setQ] = useState('');
  const list = useApi('/tracks', { q: useDebounced(q), page_size: 30 });
  return (
    <Dialog title="Attach a track" onClose={onClose}>
      <Input label="Search" type="search" autoFocus value={q} onChange={(e) => setQ(e.target.value)} />
      <Loaded q={list} empty={<Empty title="No tracks match" />}>{(d) => <div className="pick-list">{d.items.filter((t) => t.is_public).map((t) => <button key={t.id} type="button" onClick={() => onPick(t)}><Cover track={t} size={44} /><span><b>{t.title}</b><span className="soft small">{t.artist}</span></span></button>)}</div>}</Loaded>
    </Dialog>
  );
}

export function Composer({ attach, onPosted }) {
  const [body, setBody] = useState('');
  const [track, setTrack] = useState(attach?.track ?? null);
  const [playlist, setPlaylist] = useState(attach?.playlist ?? null);
  const [close, setClose] = useState(false);
  const [picking, setPicking] = useState(false);
  const { busy, error, submit } = useSubmit();
  const send = (e) => {
    e.preventDefault();
    void submit(async () => {
      const post = await api.post('/posts', { body, track_id: track?.id, playlist_id: playlist?.id, followers_only: close });
      setBody(''); setTrack(null); setPlaylist(null);
      notify('Posted');
      onPosted(post);
    });
  };
  return (
    <form className="composer" onSubmit={send}>
      <Field label="What are you listening to?">{(p) => <textarea rows={2} maxLength={600} {...p} value={body} onChange={(e) => setBody(e.target.value)} />}</Field>
      {track ? <div className="attached"><TrackChip track={track} /><IconButton icon={X} label="Remove track" onClick={() => setTrack(null)} /></div> : null}
      {playlist ? <div className="attached"><PlaylistChip playlist={playlist} /><IconButton icon={X} label="Remove playlist" onClick={() => setPlaylist(null)} /></div> : null}
      {error ? <Notice>{error.message}</Notice> : null}
      <div className="composer-foot">
        {!track && !playlist ? <Button icon={Music2} onClick={() => setPicking(true)}>Attach a track</Button> : null}
        <label className="check"><input type="checkbox" checked={close} onChange={(e) => setClose(e.target.checked)} />Followers only</label>
        {body.length > 500 ? <span className="soft small">{600 - body.length} left</span> : null}
        <Button kind="people" type="submit" icon={Send} busy={busy} disabled={!body.trim() && !track && !playlist}>Post</Button>
      </div>
      {picking ? <TrackPicker onClose={() => setPicking(false)} onPick={(t) => { setTrack(t); setPicking(false); }} /> : null}
    </form>
  );
}

export function PostCard({ post, onChange, onDeleted, full }) {
  const [editing, setEditing] = useState(false);
  const like = useSubmit();
  const flip = () => like.submit(async () => { try { onChange(await (post.liked ? api.del : api.put)(`/posts/${post.id}/like`)); } catch (e) { notify(e.message, 'error'); } });
  const remove = () => confirm({ title: 'Delete this post?', message: 'Its likes and comments go too. This cannot be undone.', action: 'Delete post', keep: 'Keep it', run: async () => { await api.del(`/posts/${post.id}`); notify('Post deleted'); onDeleted(post); } });
  return (
    <article className="post">
      <header><PersonLink person={post.author}>{ago(post.created_at)}{post.edited_at ? ', edited' : ''}{post.followers_only ? <span className="tag"><UsersRound size={12} aria-hidden="true" />Followers only</span> : null}</PersonLink>
        {post.is_mine ? <Menu icon={Ellipsis} label="Post options" items={[{ label: 'Edit', icon: Pencil, run: () => setEditing(true) }, { label: 'Delete', icon: Trash2, danger: true, run: remove }]} /> : null}</header>
      {post.body ? <p className="post-body">{post.body}</p> : null}
      {post.track ? <TrackChip track={post.track} /> : null}{post.playlist ? <PlaylistChip playlist={post.playlist} /> : null}
      <footer>
        <button type="button" className={`react ${post.liked ? 'on' : ''}`} aria-pressed={post.liked} aria-label={`${post.liked ? 'Unlike' : 'Like'}, ${count(post.likes, 'like')}`} onClick={flip}><motion.span key={post.liked} initial={{ scale: post.liked ? 0.6 : 1 }} animate={{ scale: 1 }} transition={{ type: 'spring', stiffness: 500, damping: 14 }}><Heart size={18} fill={post.liked ? 'currentColor' : 'none'} /></motion.span>{post.likes}</button>
        {full ? <span className="react"><MessageSquare size={18} aria-hidden="true" />{count(post.comments, 'comment')}</span> : <Link className="react" to={`/vibeboard/${post.id}`} aria-label={`Open, ${count(post.comments, 'comment')}`}><MessageSquare size={18} aria-hidden="true" />{post.comments}</Link>}
      </footer>
      {editing ? <EditPost post={post} onClose={() => setEditing(false)} onSaved={(p) => { setEditing(false); onChange(p); notify('Post saved'); }} /> : null}
    </article>
  );
}
function EditPost({ post, onClose, onSaved }) {
  const [body, setBody] = useState(post.body);
  const [close, setClose] = useState(post.followers_only);
  const { busy, error, submit } = useSubmit();
  return (
    <Dialog title="Edit post" onClose={onClose} footer={<Button kind="people" busy={busy} onClick={() => submit(async () => onSaved(await api.patch(`/posts/${post.id}`, { body, followers_only: close })))}>Save changes</Button>}>
      {error ? <Notice>{error.message}</Notice> : null}
      <Input label="Post" area maxLength={600} value={body} onChange={(e) => setBody(e.target.value)} /><Switch label="Followers only" checked={close} onChange={setClose} />
    </Dialog>
  );
}

/** A feed that loads more from a cursor, so new posts never shift or repeat what you have read. */
export function Feed({ query, compose, attach, empty }) {
  const first = useApi('/posts', query);
  const { busy, submit } = useSubmit();
  const change = (p) => first.setData((d) => ({ ...d, items: d.items.map((x) => (x.id === p.id ? p : x)) }));
  const load = () => submit(async () => {
    try {
      const r = await api.get('/posts', { ...query, ...first.data.next });
      first.setData((d) => ({ items: [...d.items, ...r.items], next: r.next }));
    } catch (e) { notify(e.message, 'error'); }
  });
  return (
    <>
      {compose ? <Composer attach={attach} onPosted={(p) => first.setData((d) => (d ? { ...d, items: [p, ...d.items] } : d))} /> : null}
      <Loaded q={first} empty={empty ?? <Empty title="No posts yet" />}>
        {(d) => (
          <div className="feed">
            <AnimatePresence initial={false}>{d.items.map((p) => <motion.div key={p.id} layout="position" initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.22 }}><PostCard post={p} onChange={change} onDeleted={(x) => first.setData((y) => ({ ...y, items: y.items.filter((z) => z.id !== x.id) }))} /></motion.div>)}</AnimatePresence>
            {d.next ? <Button className="more" busy={busy} onClick={load}>Show older posts</Button> : null}
          </div>
        )}
      </Loaded>
    </>
  );
}

export function Comments({ post, onCount }) {
  const q = useApi(`/posts/${post.id}/comments`);
  const [body, setBody] = useState('');
  const { busy, error, submit } = useSubmit();
  const send = (e) => { e.preventDefault(); void submit(async () => { const c = await api.post(`/posts/${post.id}/comments`, { body }); setBody(''); q.setData((d) => [...(d ?? []), c]); onCount(1); }); };
  const remove = (c) => confirm({ title: 'Delete this comment?', message: c.body, action: 'Delete comment', keep: 'Keep it', run: async () => { await api.del(`/posts/${post.id}/comments/${c.id}`); q.setData((d) => d.filter((x) => x.id !== c.id)); onCount(-1); } });
  return (
    <section className="comments">
      <Loaded q={q} empty={<Empty title="No comments yet">Say something about it.</Empty>}>{(list) => <ul>{list.map((c) => <li key={c.id}><Avatar person={c.author} size={34} /><div><Link to={`/people/${c.author.username}`}><b>{c.author.display_name}</b></Link> <span className="soft small">{ago(c.created_at)}</span><p>{c.body}</p></div>{c.can_delete ? <IconButton icon={Trash2} size={16} label="Delete comment" onClick={() => remove(c)} /> : null}</li>)}</ul>}</Loaded>
      <form className="inline-form" onSubmit={send}><Input label="Add a comment" maxLength={400} value={body} onChange={(e) => setBody(e.target.value)} /><Button kind="people" type="submit" icon={Send} busy={busy} disabled={!body.trim()}>Comment</Button></form>
      {error ? <Notice>{error.message}</Notice> : null}
    </section>
  );
}
