import { useState } from 'react';

import { PlaylistCard, TrackRow } from '../components/tracks';
import { Button, Empty, Loaded, Page, Reveal, Section, Tabs } from '../components/ui';
import { useApi, useTitle } from '../hooks/useApi';
import { count } from '../utils/format';

export default function Trends() {
  useTitle('Trends');
  const [days, setDays] = useState(7);
  const q = useApi('/trends', { days });
  return (
    <Page title="Trends" intro="Ranked by real listens: at least 30 seconds, or half of a short track." actions={<Tabs label="Period" value={days} onChange={setDays} options={[[1, 'Today'], [7, 'This week'], [30, 'This month']]} />}>
      <Loaded q={q}>
        {(d) => {
          const list = d.tracks.map((x) => x.track);
          return (
            <>
              <Section title="Most played">
                {list.length ? <ol className="tracks ranked">{d.tracks.map((x, i) => <Reveal as="li" key={x.track.id} i={i}><span className="rank">{i + 1}</span><TrackRow track={x.track} tracks={list} i={i} label="Trends" note={`${count(x.plays, 'listen')} by ${count(x.listeners, 'person', 'people')}`} /></Reveal>)}</ol>
                  : <Empty title="Nobody has listened yet" action={<Button kind="sound" to="/music">Find something to play</Button>}>Play a track for 30 seconds and it starts the chart.</Empty>}
              </Section>
              {d.playlists.length ? <Section title="Playlists on the move"><div className="cards">{d.playlists.map((p) => <PlaylistCard key={p.id} p={p} />)}</div></Section> : null}
            </>
          );
        }}
      </Loaded>
    </Page>
  );
}
