import { AudioLines, Drum } from 'lucide-react';
import { Link } from 'react-router-dom';

import { Empty, Loaded, Page, PersonLink, Section } from '../components/ui';
import { useApi, useTitle } from '../hooks/useApi';

export default function Games() {
  useTitle('Games');
  const q = useApi('/games/quiz/leaders');
  return (
    <Page title="Games" intro="Both games use the music in the library.">
      <div className="games">
        <Link className="game" to="/games/name-that-track"><AudioLines size={44} aria-hidden="true" /><h2>Name That Track</h2><p>Hear a clip and pick the title. Faster answers score more.</p></Link>
        <Link className="game game-beat" to="/games/tap-the-beat"><Drum size={44} aria-hidden="true" /><h2>Tap the Beat</h2><p>Keep time with a track for twenty seconds.</p></Link>
      </div>
      <Section title="Best at Name That Track"><Loaded q={q} empty={<Empty title="No finished rounds yet">Play all five questions to appear here.</Empty>}>{(list) => <ol className="leaders">{list.map((x, i) => <li key={x.person.id}><span className="rank">{i + 1}</span><PersonLink person={x.person} /><b>{x.score}</b></li>)}</ol>}</Loaded></Section>
    </Page>
  );
}
