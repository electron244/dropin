import { Lock, UserCheck, UserPlus } from 'lucide-react';

import { api } from '../api/client';
import { useSubmit } from '../hooks/useApi';
import { notify } from '../store/ui';
import { count } from '../utils/format';
import { Button, PersonLink } from './ui';

export function FollowButton({ person, onChange }) {
  const { busy, submit } = useSubmit();
  if (person.is_me) return null;
  const on = person.follow_state !== 'none';
  const go = () => submit(async () => {
    try {
      const next = await (on ? api.del : api.post)(`/users/${person.username}/follow`);
      onChange(next);
      if (next.follow_state === 'requested') notify(`${person.display_name} will see your request`);
    } catch (e) { notify(e.message, 'error'); }
  });
  return <Button kind={on ? 'plain' : 'people'} icon={on ? UserCheck : UserPlus} busy={busy} onClick={go}>{{ none: person.is_private ? 'Ask to follow' : 'Follow', following: 'Following', requested: 'Requested' }[person.follow_state]}</Button>;
}
export function PersonRow({ person: p, onChange, action }) {
  return (
    <div className="person-row">
      <PersonLink person={p} size={48}>@{p.username}{p.campus ? `, ${p.campus.name}` : ''}{p.is_private ? <Lock size={12} aria-label="Private account" /> : null}</PersonLink>
      <span className="soft small person-count">{count(p.followers, 'follower')}</span>{action ?? <FollowButton person={p} onChange={onChange} />}
    </div>
  );
}
