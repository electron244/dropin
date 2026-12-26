import { CloudMoon, Focus, Moon, Play, Sun } from 'lucide-react';
import { useState } from 'react';

import { TrackList } from '../components/tracks';
import { Button, Empty, Loaded, Page, Section } from '../components/ui';
import { useApi, useTitle } from '../hooks/useApi';
import { usePlayer } from '../store/player';

export const MOODS = [['calm', 'Calm', 'Slow and soft', CloudMoon], ['focus', 'Focus', 'Stays in the background', Focus], ['upbeat', 'Upbeat', 'Gets you walking', Sun], ['night', 'Night', 'Synths and streetlights', Moon]];

export default function VibeCompanion() {
  useTitle('VibeCompanion');
  const [mood, setMood] = useState(() => { const h = new Date().getHours(); return h >= 20 || h < 5 ? 'night' : h < 11 ? 'upbeat' : h < 17 ? 'focus' : 'calm'; });
  const q = useApi('/companion', { mood });
  const play = usePlayer((s) => s.playTracks);
  return (
    <Page title="VibeCompanion" intro="Pick a mood. It lines up your favorites in that mood first, then tracks you have not heard lately.">
      <div className="moods" role="radiogroup" aria-label="Mood">
        {MOODS.map(([v, name, hint, Icon]) => <button key={v} type="button" role="radio" aria-checked={mood === v} className={`mood mood-${v}`} onClick={() => setMood(v)}><Icon size={30} aria-hidden="true" /><b>{name}</b><span>{hint}</span></button>)}
      </div>
      <Loaded q={q}>
        {({ tracks }) => (tracks.length ? <Section title={`${MOODS.find((m) => m[0] === mood)[1]} for now`} action={<Button kind="sound" icon={Play} onClick={() => play(tracks, 0, `${mood} mix`)}>Play all</Button>}><TrackList tracks={tracks} label={`${mood} mix`} /></Section>
          : <Empty title="No tracks have this mood yet" action={<Button to="/music?tab=uploads">Upload one</Button>} />)}
      </Loaded>
    </Page>
  );
}
