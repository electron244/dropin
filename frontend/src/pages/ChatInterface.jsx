import { AlertCircle, ArrowLeft, Clock, Music2, PenLine, Send } from 'lucide-react';
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link, NavLink, useNavigate, useParams } from 'react-router-dom';

import { api } from '../api/client';
import { TrackPicker } from '../components/posts';
import { TrackChip } from '../components/tracks';
import { Avatar, Button, Dialog, Empty, Failed, IconButton, Input, Loaded, Notice, PersonLink, Skeleton } from '../components/ui';
import { useApi, useDebounced, useSubmit, useTitle } from '../hooks/useApi';
import { notify, useUI } from '../store/ui';
import { ago, dayLabel, newKey, time } from '../utils/format';

const LIST_MS = 8000;
const CHAT_MS = 2500;

export default function ChatInterface() {
  useTitle('Chats');
  const { id } = useParams();
  const q = useApi('/chats', undefined, { pollMs: LIST_MS });
  const [starting, setStarting] = useState(false);
  return (
    <div className={`chats ${id ? 'has-open' : ''}`}>
      <section className="chat-list" aria-label="Conversations">
        <header><h1>Chats</h1><IconButton icon={PenLine} label="New message" onClick={() => setStarting(true)} /></header>
        <Loaded q={q} empty={<Empty title="No conversations yet" action={<Button kind="people" icon={PenLine} onClick={() => setStarting(true)}>New message</Button>} />}>
          {(list) => <nav aria-label="Conversations">{list.map((c) => (
            <NavLink key={c.id} to={`/chats/${c.id}`}>
              {c.with ? <Avatar person={c.with} size={46} /> : <span className="avatar" style={{ width: 46, height: 46 }} />}
              <span><b>{c.with?.display_name ?? 'Deleted account'}</b><span className="soft small">{c.last ? `${c.last.mine ? 'You: ' : ''}${c.last.body || 'Shared a track'}` : 'Say hello'}</span></span>
              <span className="chat-meta">{c.last ? <span className="soft small">{ago(c.last.created_at)}</span> : null}{c.unread ? <span className="badge" aria-label={`${c.unread} unread`}>{c.unread}</span> : null}</span>
            </NavLink>))}</nav>}
        </Loaded>
      </section>
      {id ? <Conversation key={id} id={id} onActivity={q.reload} /> : <div className="chat-none"><Empty title="Choose a conversation">Messages arrive within a few seconds while this page is open.</Empty></div>}
      {starting ? <NewChat onClose={() => setStarting(false)} /> : null}
    </div>
  );
}

function NewChat({ onClose }) {
  const [q, setQ] = useState('');
  const list = useApi('/users', { q: useDebounced(q) });
  const nav = useNavigate();
  const { busy, error, submit } = useSubmit();
  const open = (p) => submit(async () => { const c = await api.post(`/chats/with/${p.username}`); onClose(); nav(`/chats/${c.id}`); });
  return (
    <Dialog title="New message" onClose={onClose}>
      <Input label="To" type="search" autoFocus placeholder="Name or username" value={q} onChange={(e) => setQ(e.target.value)} />{error ? <Notice>{error.message}</Notice> : null}
      <Loaded q={list} empty={<Empty title="Nobody matches" />}>{(d) => <div className="pick-list">{d.items.map((p) => <button key={p.id} type="button" disabled={busy} onClick={() => open(p)}><Avatar person={p} size={44} /><span><b>{p.display_name}</b><span className="soft small">@{p.username}</span></span></button>)}</div>}</Loaded>
    </Dialog>
  );
}

function Conversation({ id, onActivity }) {
  const [chat, setChat] = useState(null);
  const [failed, setFailed] = useState(null);
  const [stale, setStale] = useState(false);
  const [outbox, setOutbox] = useState([]); // shown as "Sending" or "Not sent" until the server confirms
  const [text, setText] = useState('');
  const [picking, setPicking] = useState(false);
  const scroller = useRef(null);
  const stick = useRef(true);
  const lastSeq = useRef(0);
  const readSeq = useRef(0);

  const merge = useCallback((r, front) => {
    setChat((c) => {
      const bySeq = new Map([...(c?.messages ?? []), ...r.messages].map((m) => [m.seq, m]));
      const messages = [...bySeq.values()].sort((a, b) => a.seq - b.seq);
      lastSeq.current = messages.at(-1)?.seq ?? 0;
      return { ...r, messages, has_older: front || !c ? r.has_older : c.has_older };
    });
    const mine = new Set(r.messages.filter((m) => m.mine).map((m) => m.client_key));
    if (mine.size) setOutbox((o) => o.filter((m) => !mine.has(m.client_key)));
  }, []);

  const load = useCallback(async () => {
    setFailed(null);
    try { merge(await api.get(`/chats/${id}`), true); } catch (e) { setFailed(e); }
  }, [id, merge]);
  useEffect(() => { void load(); }, [load]);

  useEffect(() => {
    let live = true;
    const t = setInterval(async () => {
      if (document.visibilityState !== 'visible') return;
      try {
        const r = await api.get(`/chats/${id}`, { after: lastSeq.current });
        if (!live) return;
        setStale(false);
        merge(r);
        if (r.messages.length) onActivity();
      } catch (e) { if (live) setStale(e.status === 0 || e.code === 'offline'); }
    }, CHAT_MS);
    return () => { live = false; clearInterval(t); };
  }, [id, merge, onActivity]);

  const newest = chat?.messages.at(-1)?.seq ?? 0;
  useEffect(() => {
    if (!newest || newest <= readSeq.current || document.visibilityState !== 'visible') return;
    readSeq.current = newest;
    api.post(`/chats/${id}/read`, { seq: newest }).then(async () => { useUI.setState({ pulse: await api.get('/pulse') }); onActivity(); }).catch(() => { readSeq.current = 0; });
  }, [id, newest, onActivity]);

  useLayoutEffect(() => { const el = scroller.current; if (el && stick.current) el.scrollTop = el.scrollHeight; }, [chat?.messages.length, outbox.length]);

  const push = async (m) => {
    setOutbox((o) => [...o.filter((x) => x.client_key !== m.client_key), { ...m, state: 'sending' }]);
    stick.current = true;
    try {
      const done = await api.post(`/chats/${id}/messages`, { body: m.body, track_id: m.track?.id, client_key: m.client_key });
      setOutbox((o) => o.filter((x) => x.client_key !== m.client_key));
      setChat((c) => ({ ...c, messages: [...c.messages.filter((x) => x.seq !== done.seq), done].sort((a, b) => a.seq - b.seq) }));
      onActivity();
    } catch (e) { setOutbox((o) => o.map((x) => (x.client_key === m.client_key ? { ...x, state: 'failed', why: e.message } : x))); }
  };
  const send = (e) => { e?.preventDefault(); const body = text.trim(); if (!body) return; setText(''); void push({ client_key: newKey(), body, track: null }); };
  const older = useSubmit();
  const loadOlder = () => older.submit(async () => {
    const el = scroller.current;
    const from = el.scrollHeight;
    stick.current = false;
    try { merge(await api.get(`/chats/${id}`, { before: chat.messages[0].seq }), true); requestAnimationFrame(() => { el.scrollTop += el.scrollHeight - from; }); } catch (e) { notify(e.message, 'error'); }
  });

  if (failed) return <section className="chat"><Failed error={failed} retry={load} /><Button to="/chats">Back to chats</Button></section>;
  if (!chat) return <section className="chat"><Skeleton rows={6} /></section>;
  let day = '';
  return (
    <section className="chat" aria-label={`Conversation with ${chat.with?.display_name ?? 'deleted account'}`}>
      <header><Link className="icon-btn back" to="/chats" aria-label="Back to chats"><ArrowLeft size={20} /></Link>{chat.with ? <PersonLink person={chat.with} size={42} /> : <b>Deleted account</b>}</header>
      {stale ? <Notice>Not connected. New messages will appear when Musicly answers again.</Notice> : null}
      <div className="messages" ref={scroller} role="log" aria-label="Messages" tabIndex={0} onScroll={(e) => { const el = e.currentTarget; stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80; }}>
        {chat.has_older ? <Button busy={older.busy} onClick={loadOlder}>Show older messages</Button> : null}
        {!chat.messages.length && !outbox.length ? <Empty title="No messages yet">Start with a track. It says more.</Empty> : null}
        {chat.messages.map((m) => {
          const d = dayLabel(m.created_at);
          const head = d !== day;
          day = d;
          return <div key={m.seq}>{head ? <p className="chat-day soft small">{d}</p> : null}<Bubble m={m} note={`${time(m.created_at)}${m.mine && m.seq <= chat.their_read_seq ? ', read' : ''}`} /></div>;
        })}
        {outbox.map((m) => <Bubble key={m.client_key} m={{ ...m, mine: true }} pending note={m.state === 'sending' ? <><Clock size={12} aria-hidden="true" /> Sending</> : <span className="field-error"><AlertCircle size={12} aria-hidden="true" /> Not sent. {m.why} <button type="button" className="link" onClick={() => push(m)}>Try again</button> <button type="button" className="link" onClick={() => setOutbox((o) => o.filter((x) => x !== m))}>Remove</button></span>} />)}
      </div>
      {chat.with ? (
        <form className="chat-form" onSubmit={send}>
          <IconButton icon={Music2} label="Send a track" onClick={() => setPicking(true)} />
          <textarea rows={1} aria-label="Message" placeholder="Message" maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }} />
          <Button kind="people" type="submit" icon={Send} aria-label="Send" disabled={!text.trim()} />
        </form>
      ) : null}
      {picking ? <TrackPicker onClose={() => setPicking(false)} onPick={(track) => { setPicking(false); void push({ client_key: newKey(), body: '', track }); }} /> : null}
    </section>
  );
}
function Bubble({ m, note, pending }) {
  return <div className={`bubble ${m.mine ? 'mine' : ''} ${pending ? 'pending' : ''}`}>{m.body ? <p>{m.body}</p> : null}{m.track ? <TrackChip track={m.track} /> : !m.body ? <p className="soft">This track is no longer available.</p> : null}<span className="small">{note}</span></div>;
}
