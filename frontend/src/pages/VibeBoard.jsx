import { useState } from 'react';
import { useLocation } from 'react-router-dom';

import { Feed } from '../components/posts';
import { Button, Empty, Page, Tabs } from '../components/ui';
import { useUser } from '../context/UserContext';
import { useTitle } from '../hooks/useApi';

export default function VibeBoard() {
  useTitle('VibeBoard');
  const { me } = useUser();
  const attach = useLocation().state;
  const [scope, setScope] = useState('everyone');
  const empty = {
    everyone: <Empty title="The board is blank">Post a track and say why.</Empty>,
    following: <Empty title="Nothing from people you follow" action={<Button to="/people">Find people</Button>} />,
    campus: me.campus ? <Empty title={`Nothing from ${me.campus.name} yet`} /> : <Empty title="You have not set a campus" action={<Button to="/settings">Open settings</Button>}>Choose one to see what people there are playing.</Empty>,
  }[scope];
  return (
    <Page title="VibeBoard" tone="narrow" actions={<Tabs label="Whose posts" value={scope} onChange={setScope} options={[['everyone', 'Everyone'], ['following', 'Following'], ['campus', 'My campus']]} />}>
      <Feed query={{ scope }} compose attach={attach} empty={empty} />
    </Page>
  );
}
