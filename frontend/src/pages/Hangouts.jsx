import { Plus, Search } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { HangoutCard, HangoutForm } from '../components/hangouts';
import { Button, Empty, Loaded, More, Page, Reveal, Tabs } from '../components/ui';
import { useDebounced, usePages, useTitle } from '../hooks/useApi';
import { notify } from '../store/ui';

export default function Hangouts() {
  useTitle('Hangouts');
  const [when, setWhen] = useState('upcoming');
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const nav = useNavigate();
  const list = usePages('/hangouts', { when, q: useDebounced(q) });
  const plan = <Button kind="people" icon={Plus} onClick={() => setOpen(true)}>Plan a hangout</Button>;
  return (
    <Page title="Hangouts" tone="narrow" actions={plan}>
      <div className="filters"><div className="search"><Search size={18} aria-hidden="true" /><input type="search" aria-label="Search hangouts" placeholder="What or where" value={q} onChange={(e) => setQ(e.target.value)} /></div><Tabs label="When" value={when} onChange={setWhen} options={[['upcoming', 'Upcoming'], ['joined', 'Going'], ['past', 'Past']]} /></div>
      <Loaded q={list} empty={<Empty title={q ? 'No hangouts match' : { upcoming: 'Nothing is planned yet', joined: 'You are not going to anything yet', past: 'Nothing has happened yet' }[when]} />}>{() => <><div className="stack">{list.items.map((h, i) => <Reveal key={h.id} i={i}><HangoutCard h={h} /></Reveal>)}</div><More q={list} /></>}</Loaded>
      {open ? <HangoutForm onClose={() => setOpen(false)} onSaved={(h) => { notify('Hangout created'); nav(`/hangouts/${h.id}`); }} /> : null}
    </Page>
  );
}
