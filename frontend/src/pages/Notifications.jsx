import { CheckCheck } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

import { api } from '../api/client';
import { PersonRow } from '../components/people';
import { Avatar, Button, Empty, Loaded, More, Page, Section } from '../components/ui';
import { useApi, usePages, useTitle } from '../hooks/useApi';
import { notify, useUI } from '../store/ui';
import { ago } from '../utils/format';

const KINDS = {
  follow: ['started following you', (n) => `/people/${n.actor.username}`], follow_request: ['asked to follow you', (n) => `/people/${n.actor.username}`], follow_accepted: ['accepted your follow request', (n) => `/people/${n.actor.username}`],
  like: ['liked your post', (n) => `/vibeboard/${n.target_id}`], comment: ['commented on your post', (n) => `/vibeboard/${n.target_id}`],
  hangout_join: ['is coming to', (n) => `/hangouts/${n.target_id}`], hangout_changed: ['changed', (n) => `/hangouts/${n.target_id}`], hangout_cancelled: ['cancelled', (n) => `/hangouts/${n.target_id}`],
};
const refresh = async () => { try { useUI.setState({ pulse: await api.get('/pulse') }); } catch { /* the next poll corrects it */ } };

export default function Notifications() {
  useTitle('Notifications');
  const nav = useNavigate();
  const q = usePages('/notifications');
  const requests = useApi('/follow-requests');
  const { pulse } = useUI();
  const open = (n) => { if (!n.read) void api.post(`/notifications/${n.id}/read`).then(refresh, () => {}); nav(KINDS[n.kind][1](n)); };
  const all = async () => { try { await api.post('/notifications/read-all'); await Promise.all([q.reload(), refresh()]); } catch (e) { notify(e.message, 'error'); } };
  const answer = async (p, yes) => { try { await api.post(`/follow-requests/${p.username}/${yes ? 'accept' : 'decline'}`); requests.setData((d) => d.filter((x) => x.id !== p.id)); notify(yes ? `${p.display_name} now follows you` : 'Request declined'); void refresh(); } catch (e) { notify(e.message, 'error'); void requests.reload(); } };
  return (
    <Page title="Notifications" tone="narrow" actions={pulse.unread_notifications ? <Button icon={CheckCheck} onClick={all}>Mark all as read</Button> : null}>
      {requests.data?.length ? <Section title="Follow requests"><div className="person-list">{requests.data.map((p) => <PersonRow key={p.id} person={p} action={<div className="row"><Button kind="people" onClick={() => answer(p, true)}>Accept</Button><Button onClick={() => answer(p, false)}>Decline</Button></div>} />)}</div></Section> : null}
      <Loaded q={q} empty={<Empty title="Nothing yet">Likes, comments, follows and hangout changes show up here.</Empty>}>
        {() => <><ul className="notes">{q.items.map((n) => <li key={n.id}><button type="button" className={n.read ? '' : 'unread'} onClick={() => open(n)}><Avatar person={n.actor} size={44} /><span><span><b>{n.actor.display_name}</b> {KINDS[n.kind]?.[0]}{n.kind.startsWith('hangout') ? <b> {n.text}</b> : ''}</span>{n.text && !n.kind.startsWith('hangout') ? <span className="soft small">{n.text}</span> : null}<span className="soft small">{ago(n.created_at)}</span></span>{n.read ? null : <i role="img" aria-label="Unread" />}</button></li>)}</ul><More q={q} /></>}
      </Loaded>
    </Page>
  );
}
