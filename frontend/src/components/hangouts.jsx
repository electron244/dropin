import { Building2, CalendarCheck, MapPin, Users } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { api } from '../api/client';
import { useUser } from '../context/UserContext';
import { useSubmit } from '../hooks/useApi';
import { notify } from '../store/ui';
import { count, dayLabel, localInput, time } from '../utils/format';
import { Button, Dialog, Input, Notice, Switch } from './ui';

export const isPast = (h) => Date.parse(h.starts_at) < Date.now();

/** A wall-calendar date block next to the plan. */
export function HangoutCard({ h }) {
  const d = new Date(h.starts_at);
  return (
    <Link className={`hangout ${h.cancelled || isPast(h) ? 'is-over' : ''}`} to={`/hangouts/${h.id}`}>
      <span className="date" aria-hidden="true"><b>{d.getDate()}</b>{d.toLocaleDateString(undefined, { month: 'short' })}</span>
      <span className="hangout-body"><b>{h.title}</b><span className="soft small">{dayLabel(h.starts_at)} at {time(h.starts_at)}</span><span className="soft small"><MapPin size={14} aria-hidden="true" />{h.location}</span>
        <span className="soft small"><Users size={14} aria-hidden="true" />{count(h.going, 'person', 'people')} going{h.capacity ? `, ${h.capacity} places` : ''}{h.campus ? <span className="tag"><Building2 size={12} aria-hidden="true" />{h.campus.name}</span> : null}</span></span>
      {h.cancelled ? <span className="tag tag-off">Cancelled</span> : h.joined ? <span className="tag tag-on"><CalendarCheck size={12} aria-hidden="true" />{h.is_mine ? 'Hosting' : 'Going'}</span> : null}
    </Link>
  );
}
export function JoinButton({ h, onChange }) {
  const { busy, submit } = useSubmit();
  if (h.is_mine || h.cancelled || isPast(h)) return null;
  const full = !h.joined && h.capacity && h.going >= h.capacity;
  const go = () => submit(async () => { try { await (h.joined ? api.del : api.put)(`/hangouts/${h.id}/join`); notify(h.joined ? 'You left this hangout' : 'You are going'); onChange(); } catch (e) { notify(e.message, 'error'); onChange(); } });
  return <Button kind={h.joined ? 'plain' : 'people'} busy={busy} disabled={full} onClick={go}>{full ? 'Full' : h.joined ? 'Leave' : 'Join'}</Button>;
}
export function HangoutForm({ hangout: h, onClose, onSaved }) {
  const { me } = useUser();
  const [f, setF] = useState({ title: h?.title ?? '', description: h?.description ?? '', location: h?.location ?? '', at: h ? localInput(new Date(h.starts_at)) : '', capacity: h?.capacity ?? '', campus_only: !!h?.campus });
  const { busy, error, submit } = useSubmit();
  const bind = (k) => ({ value: f[k], onChange: (e) => setF({ ...f, [k]: e.target.value }), error: error?.fields?.[k === 'at' ? 'starts_at' : k] });
  const save = (e) => {
    e.preventDefault();
    void submit(async () => {
      const body = { title: f.title, description: f.description, location: f.location, starts_at: new Date(f.at).toISOString(), capacity: f.capacity ? Number(f.capacity) : null, campus_only: f.campus_only };
      onSaved(h ? await api.put(`/hangouts/${h.id}`, body) : await api.post('/hangouts', body));
    });
  };
  return (
    <Dialog title={h ? 'Edit hangout' : 'Plan a hangout'} onClose={onClose} footer={<Button kind="people" type="submit" form="hangout" busy={busy}>{h ? 'Save changes' : 'Create hangout'}</Button>}>
      <form id="hangout" className="stack" onSubmit={save}>
        {error ? <Notice>{error.message}</Notice> : null}
        <Input label="What is happening?" required minLength={3} maxLength={100} {...bind('title')} />
        <Input label="Where?" required minLength={2} maxLength={160} {...bind('location')} />
        <div className="pair"><Input label="When?" type="datetime-local" required min={localInput(new Date())} {...bind('at')} /><Input label="Places (optional)" type="number" min={2} max={1000} {...bind('capacity')} /></div>
        <Input label="Details (optional)" area maxLength={800} {...bind('description')} />
        <Switch label="Only my campus" hint={me.campus ? `Only people from ${me.campus.name} can see and join.` : 'Add your campus in Settings to use this.'} disabled={!me.campus} checked={f.campus_only} onChange={(v) => setF({ ...f, campus_only: v })} />
      </form>
    </Dialog>
  );
}
