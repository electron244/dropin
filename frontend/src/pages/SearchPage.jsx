import { useSearchParams } from 'react-router-dom';

import { HangoutCard } from '../components/hangouts';
import { PlaylistCard, TrackList } from '../components/tracks';
import { Empty, Loaded, Page, PersonLink, Section } from '../components/ui';
import { useApi, useTitle } from '../hooks/useApi';

export default function SearchPage() {
  const q = (useSearchParams()[0].get('q') ?? '').trim().slice(0, 80);
  useTitle(q ? `Search: ${q}` : 'Search');
  const r = useApi(q ? '/search' : null, { q });
  if (!q) return <Page title="Search"><Empty title="Type something in the search box">Tracks, artists, people, playlists and hangouts.</Empty></Page>;
  return (
    <Page title={`Results for “${q}”`}>
      <Loaded q={r}>
        {(d) => (![d.tracks, d.people, d.playlists, d.hangouts].some((x) => x.length) ? <Empty title="Nothing matches">Try a shorter word, or check the spelling.</Empty> : (
          <>
            {d.tracks.length ? <Section title="Tracks"><TrackList tracks={d.tracks} label={`Search: ${q}`} /></Section> : null}
            {d.people.length ? <Section title="People"><div className="people-grid">{d.people.map((p) => <PersonLink key={p.id} person={p} size={46} />)}</div></Section> : null}
            {d.playlists.length ? <Section title="Playlists"><div className="cards">{d.playlists.map((p) => <PlaylistCard key={p.id} p={p} />)}</div></Section> : null}
            {d.hangouts.length ? <Section title="Hangouts"><div className="stack">{d.hangouts.map((h) => <HangoutCard key={h.id} h={h} />)}</div></Section> : null}
          </>
        ))}
      </Loaded>
    </Page>
  );
}
