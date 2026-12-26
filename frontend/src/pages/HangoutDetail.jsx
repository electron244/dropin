import { Building2, CalendarDays, MapPin, Pencil, Users, X } from 'lucide-react';
import { useState } from 'react';
import { useParams } from 'react-router-dom';

import { api } from '../api/client';
import { HangoutForm, JoinButton, isPast } from '../components/hangouts';
import { Button, Loaded, Notice, Page, PersonLink, Section } from '../components/ui';
import { useApi, useTitle } from '../hooks/useApi';
import { confirm, notify } from '../store/ui';
import { count, dayLabel, time } from '../utils/format';

export default function HangoutDetail() {
  const q = useApi(`/hangouts/${useParams().id}`, undefined, { pollMs: 20000 });
  useTitle(q.data?.title ?? 'Hangout');
  const [editing, setEditing] = useState(false);
  const h = q.data;
  const cancel = () => confirm({ title: 'Cancel this hangout?', message: `Everyone who is going to ${h.title} will be told. This cannot be undone.`, action: 'Cancel hangout', keep: 'Keep it', run: async () => { q.setData(await api.post(`/hangouts/${h.id}/cancel`)); notify('Hangout cancelled'); } });
  const live = h && !h.cancelled && !isPast(h);
  return (
    <Page title={h?.title ?? 'Hangout'} tone="narrow" actions={h ? <><JoinButton h={h} onChange={q.reload} />{h.is_mine && live ? <><Button icon={Pencil} onClick={() => setEditing(true)}>Edit</Button><Button kind="danger" icon={X} onClick={cancel}>Cancel</Button></> : null}</> : null}>
      <Loaded q={q}>
        {(x) => (
          <>
            {x.cancelled ? <Notice>This hangout was cancelled.</Notice> : isPast(x) ? <Notice tone="info">This hangout has started or is over.</Notice> : null}
            <ul className="facts"><li><CalendarDays size={20} aria-hidden="true" />{dayLabel(x.starts_at)} at {time(x.starts_at)}</li><li><MapPin size={20} aria-hidden="true" />{x.location}</li><li><Users size={20} aria-hidden="true" />{count(x.going, 'person', 'people')} going{x.capacity ? ` of ${x.capacity} places` : ''}</li>{x.campus ? <li><Building2 size={20} aria-hidden="true" />Only for {x.campus.name}</li> : null}</ul>
            {x.description ? <p className="post-body">{x.description}</p> : null}
            <Section title="Host"><PersonLink person={x.creator} size={48} /></Section>
            <Section title="Going"><div className="people-grid">{x.people.map((p) => <PersonLink key={p.id} person={p} />)}</div></Section>
            {editing ? <HangoutForm hangout={x} onClose={() => setEditing(false)} onSaved={(n) => { q.setData(n); setEditing(false); notify('Hangout saved. Everyone going was told.'); }} /> : null}
          </>
        )}
      </Loaded>
    </Page>
  );
}
