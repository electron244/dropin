import { Lock, MessageCircle, Pencil } from 'lucide-react';
import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { api } from '../api/client';
import { FollowButton, PersonRow } from '../components/people';
import { Feed } from '../components/posts';
import { PlaylistCard, TrackChip } from '../components/tracks';
import { Avatar, Button, Dialog, Empty, Loaded, More, Section } from '../components/ui';
import { useApi, usePages, useSubmit, useTitle } from '../hooks/useApi';
import { notify } from '../store/ui';
import { ago, count } from '../utils/format';

export default function Profile() {
  const { username } = useParams();
  const q = useApi(`/users/${username}`);
  useTitle(q.data?.display_name ?? 'Profile');
  const nav = useNavigate();
  const [list, setList] = useState(null);
  const { busy, submit } = useSubmit();
  const chat = () => submit(async () => { try { const c = await api.post(`/chats/with/${username}`); nav(`/chats/${c.id}`); } catch (e) { notify(e.message, 'error'); } });
  return (
    <div className="page narrow">
      <Loaded q={q}>
        {(p) => (
          <>
            <header className="profile">
              <Avatar person={p} size={104} />
              <div>
                <h1>{p.display_name}</h1>
                <p className="soft">@{p.username}{p.campus ? `, ${p.campus.name}` : ''}{p.follows_me ? <span className="tag">Follows you</span> : null}</p>
                {p.bio ? <p>{p.bio}</p> : null}
                <div className="row profile-counts"><button type="button" disabled={!p.can_view} onClick={() => setList('followers')}><b>{p.followers}</b> {p.followers === 1 ? 'follower' : 'followers'}</button><button type="button" disabled={!p.can_view} onClick={() => setList('following')}><b>{p.following_count}</b> following</button></div>
                <div className="row">{p.is_me ? <Button icon={Pencil} to="/settings">Edit profile</Button> : <><FollowButton person={p} onChange={() => q.reload()} />{p.can_message ? <Button icon={MessageCircle} busy={busy} onClick={chat}>Message</Button> : null}</>}</div>
              </div>
            </header>
            {!p.can_view ? <Empty title="This account is private"><Lock size={16} aria-hidden="true" /> Follow {p.display_name} to see posts and playlists.</Empty> : (
              <>
                {p.last_listened ? <Section title={`Last listened, ${ago(p.last_listened.at)}`}><TrackChip track={p.last_listened.track} /></Section> : null}
                {p.playlists.length ? <Section title="Playlists"><div className="cards">{p.playlists.map((x) => <PlaylistCard key={x.id} p={x} />)}</div></Section> : null}
                <Section title={count(p.post_count, 'post')}><Feed query={{ author: p.username }} empty={<Empty title={p.is_me ? 'You have not posted yet' : 'No posts yet'} action={p.is_me ? <Button to="/vibeboard">Open the VibeBoard</Button> : null} />} /></Section>
              </>
            )}
            {list ? <Connections username={p.username} which={list} onClose={() => { setList(null); void q.reload(); }} /> : null}
          </>
        )}
      </Loaded>
    </div>
  );
}
function Connections({ username, which, onClose }) {
  const q = usePages(`/users/${username}/${which}`);
  return <Dialog title={which === 'followers' ? 'Followers' : 'Following'} onClose={onClose}><Loaded q={q} empty={<Empty title="Nobody yet" />}>{() => <><div className="person-list" onClick={(e) => { if (e.target.closest('a')) onClose(); }}>{q.items.map((p) => <PersonRow key={p.id} person={p} onChange={(n) => q.setData((d) => ({ ...d, items: d.items.map((x) => (x.id === n.id ? n : x)) }))} />)}</div><More q={q} /></>}</Loaded></Dialog>;
}
