import { useNavigate, useParams } from 'react-router-dom';

import { Comments, PostCard } from '../components/posts';
import { Loaded, Page } from '../components/ui';
import { useApi, useTitle } from '../hooks/useApi';

export default function PostDetail() {
  useTitle('Post');
  const q = useApi(`/posts/${useParams().id}`);
  const nav = useNavigate();
  return <Page title="Post" tone="narrow"><Loaded q={q}>{(p) => <><PostCard full post={p} onChange={q.setData} onDeleted={() => nav('/vibeboard')} /><Comments post={p} onCount={(n) => q.setData((d) => ({ ...d, comments: d.comments + n }))} /></>}</Loaded></Page>;
}
