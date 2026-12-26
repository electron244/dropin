import { Search } from 'lucide-react';
import { useState } from 'react';

import { PersonRow } from '../components/people';
import { Button, Empty, Loaded, More, Page, Tabs } from '../components/ui';
import { useUser } from '../context/UserContext';
import { useDebounced, usePages, useTitle } from '../hooks/useApi';

export default function People() {
  useTitle('People');
  const { me } = useUser();
  const [q, setQ] = useState('');
  const [who, setWho] = useState('all');
  const noCampus = who === 'campus' && !me.campus;
  const list = usePages(noCampus ? null : '/users', { q: useDebounced(q), ...(who === 'campus' && { campus: 'mine' }), ...(who === 'following' && { following: true }) });
  const change = (p) => list.setData((d) => ({ ...d, items: d.items.map((x) => (x.id === p.id ? p : x)) }));
  return (
    <Page title="People" tone="narrow">
      <div className="filters"><div className="search"><Search size={18} aria-hidden="true" /><input type="search" aria-label="Find people" placeholder="Name or username" value={q} onChange={(e) => setQ(e.target.value)} /></div><Tabs label="Show" value={who} onChange={setWho} options={[['all', 'Everyone'], ['campus', 'My campus'], ['following', 'Following']]} /></div>
      {noCampus ? <Empty title="You have not set a campus" action={<Button to="/settings">Open settings</Button>} /> : <Loaded q={list} empty={<Empty title={q ? 'Nobody matches' : who === 'following' ? 'You follow nobody yet' : 'Nobody else is here yet'} />}>{() => <><div className="person-list">{list.items.map((p) => <PersonRow key={p.id} person={p} onChange={change} />)}</div><More q={list} /></>}</Loaded>}
    </Page>
  );
}
