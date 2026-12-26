import { Pause, Play } from 'lucide-react';
import { useEffect, useState } from 'react';

import { Cover } from '../components/Cover';
import { HangoutCard } from '../components/hangouts';
import { PostCard } from '../components/posts';
import { TrackList } from '../components/tracks';
import { Button, Empty, Loaded, Page, Reveal, Section, Skeleton } from '../components/ui';
import { useUser } from '../context/UserContext';
import { useApi, useTitle } from '../hooks/useApi';
import { usePlayer } from '../store/player';

/** The station that is on air right now, as one wide waveform. */
function OnAir({ stations, reload }) {
  const { source, status, tune, toggle } = usePlayer();
  const hour = new Date().getHours();
  const wanted = hour >= 21 || hour < 5 ? 'After Curfew' : hour < 11 ? 'First Bell' : 'Reading Room';
  const s = stations.find((x) => x.name === wanted && x.now) ?? stations.find((x) => x.now);
  const [start] = useState(() => Date.now());
  const [now, setNow] = useState(start);
  const end = s?.now ? s.now.track.duration_ms : 0;
  const at = s?.now ? s.now.offset_ms + now - start : 0;
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  useEffect(() => { if (end && at > end + 800) reload(); }, [at, end, reload]);
  if (!s) return null;
  const playing = source?.station?.id === s.id && (status === 'playing' || status === 'loading');
  const t = s.now.track;
  return (
    <section className="onair" aria-label="On air now">
      <div className="onair-wave" aria-hidden="true">{t.peaks.map((p, i) => <i key={i} style={{ height: `${Math.max(5, p)}%` }} className={(i + 0.5) / t.peaks.length <= at / end ? 'on' : ''} />)}</div>
      <div className="onair-body">
        <Cover track={t} size={92} />
        <div><p>{s.name} is playing</p><h2>{t.title}</h2><p>{t.artist}. Next, {s.now.next.title}.</p></div>
        <Button kind="sound" icon={playing ? Pause : Play} onClick={() => (playing ? toggle() : tune(s))}>{playing ? 'Stop' : 'Tune in'}</Button>
      </div>
    </section>
  );
}

export default function Dashboard() {
  useTitle('');
  const { me } = useUser();
  const radios = useApi('/radios');
  const recent = useApi('/tracks/recent');
  const trends = useApi('/trends', { days: 7 });
  const posts = useApi('/posts');
  const hangouts = useApi('/hangouts');
  const swap = (p) => posts.setData((d) => ({ ...d, items: d.items.map((x) => (x.id === p.id ? p : x)) }));
  return (
    <Page title={`Hi, ${me.display_name.split(' ')[0]}`}>
      <Loaded q={radios} skeleton={<Skeleton rows={1} kind="hero" />}>{(list) => <OnAir key={list.map((s) => s.now?.track.id).join()} stations={list} reload={radios.reload} />}</Loaded>
      <div className="split">
        <div>
          {recent.data?.length ? <Section title="Played lately"><TrackList tracks={recent.data.slice(0, 4)} label="Played lately" /></Section> : null}
          <Section title="Popular this week" action={<Button to="/trends">See all</Button>}>
            <Loaded q={trends}>{(d) => (d.tracks.length ? <TrackList tracks={d.tracks.slice(0, 5).map((x) => x.track)} label="Popular this week" /> : <Empty title="No listens this week" action={<Button to="/music">Browse music</Button>}>The first one could be yours.</Empty>)}</Loaded>
          </Section>
        </div>
        <div className="people-side">
          <Section title="Coming up" action={<Button to="/hangouts">All hangouts</Button>}>
            <Loaded q={hangouts} empty={<Empty title="Nothing planned" action={<Button to="/hangouts">Plan something</Button>} />}>{(d) => <div className="stack">{d.items.slice(0, 3).map((h, i) => <Reveal key={h.id} i={i}><HangoutCard h={h} /></Reveal>)}</div>}</Loaded>
          </Section>
          <Section title="On the VibeBoard" action={<Button to="/vibeboard">Open</Button>}>
            <Loaded q={posts} empty={<Empty title="No posts yet" action={<Button to="/vibeboard">Write the first</Button>} />}>{(d) => <div className="feed">{d.items.slice(0, 3).map((p, i) => <Reveal key={p.id} i={i}><PostCard post={p} onChange={swap} onDeleted={posts.reload} /></Reveal>)}</div>}</Loaded>
          </Section>
        </div>
      </div>
    </Page>
  );
}
