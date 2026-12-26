import { MotionConfig } from 'framer-motion';
import { RefreshCw } from 'lucide-react';
import { Component, lazy } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';

import { Shell } from './components/Shell';
import { Button, Toasts } from './components/ui';
import { UserProvider, useUser } from './context/UserContext';
import { Login, Register } from './pages/Auth';
import Dashboard from './pages/Dashboard';
import NotFound from './pages/NotFound';

const page = (load) => lazy(load);
const Music = page(() => import('./pages/Music'));
const PlaylistDetail = page(() => import('./pages/PlaylistDetail'));
const Radios = page(() => import('./pages/Radios'));
const Trends = page(() => import('./pages/Trends'));
const VibeCompanion = page(() => import('./pages/VibeCompanion'));
const VibeBoard = page(() => import('./pages/VibeBoard'));
const PostDetail = page(() => import('./pages/PostDetail'));
const People = page(() => import('./pages/People'));
const Profile = page(() => import('./pages/Profile'));
const ChatInterface = page(() => import('./pages/ChatInterface'));
const Hangouts = page(() => import('./pages/Hangouts'));
const HangoutDetail = page(() => import('./pages/HangoutDetail'));
const Games = page(() => import('./pages/Games'));
const NameThatTrack = page(() => import('./pages/NameThatTrack'));
const TapTheBeat = page(() => import('./pages/TapTheBeat'));
const Notifications = page(() => import('./pages/Notifications'));
const Settings = page(() => import('./pages/Settings'));
const SearchPage = page(() => import('./pages/SearchPage'));

function Full({ title, children }) {
  return <div className="full"><img src="/icon.svg" alt="" width="56" height="56" /><h1>{title}</h1>{children}</div>;
}
/** A crash in one screen shows this instead of a blank page. */
class Boundary extends Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (!this.state.failed) return this.props.children;
    return <Full title="This screen stopped working"><p className="soft">Your account and playlists are safe on the server.</p><Button kind="sound" icon={RefreshCw} onClick={() => window.location.assign('/')}>Reload Musicly</Button></Full>;
  }
}

function Private() {
  const { status, reload } = useUser();
  const loc = useLocation();
  if (status === 'loading') return <div className="full" role="status" aria-label="Loading"><img className="breathe" src="/icon.svg" alt="" width="56" height="56" /></div>;
  if (status === 'offline') return <Full title="Musicly is not answering"><p className="soft">The server may be starting, or your connection dropped.</p><Button kind="sound" icon={RefreshCw} onClick={reload}>Try again</Button></Full>;
  if (status === 'out') return <Navigate to="/login" replace state={{ from: loc.pathname + loc.search }} />;
  return <Shell />;
}
function Guest({ children }) {
  const { status } = useUser();
  const from = useLocation().state?.from;
  return status === 'in' ? <Navigate to={from ?? '/'} replace /> : children;
}

export default function App() {
  return (
    <Boundary>
      <MotionConfig reducedMotion="user">
        <BrowserRouter>
          <UserProvider>
            <Routes>
              <Route path="/login" element={<Guest><Login /></Guest>} />
              <Route path="/register" element={<Guest><Register /></Guest>} />
              <Route element={<Private />}>
                <Route index element={<Dashboard />} />
                <Route path="music" element={<Music />} />
                <Route path="playlists/:id" element={<PlaylistDetail />} />
                <Route path="radios" element={<Radios />} />
                <Route path="trends" element={<Trends />} />
                <Route path="companion" element={<VibeCompanion />} />
                <Route path="vibeboard" element={<VibeBoard />} />
                <Route path="vibeboard/:id" element={<PostDetail />} />
                <Route path="people" element={<People />} />
                <Route path="people/:username" element={<Profile />} />
                <Route path="chats" element={<ChatInterface />} />
                <Route path="chats/:id" element={<ChatInterface />} />
                <Route path="hangouts" element={<Hangouts />} />
                <Route path="hangouts/:id" element={<HangoutDetail />} />
                <Route path="games" element={<Games />} />
                <Route path="games/name-that-track" element={<NameThatTrack />} />
                <Route path="games/tap-the-beat" element={<TapTheBeat />} />
                <Route path="notifications" element={<Notifications />} />
                <Route path="settings" element={<Settings />} />
                <Route path="search" element={<SearchPage />} />
                <Route path="*" element={<NotFound />} />
              </Route>
            </Routes>
            <Toasts />
          </UserProvider>
        </BrowserRouter>
      </MotionConfig>
    </Boundary>
  );
}
