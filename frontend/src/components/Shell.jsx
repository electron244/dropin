import { AnimatePresence, motion } from 'framer-motion';
import { Bell, CalendarDays, Gamepad2, House, Library, LogOut, Menu as MenuIcon, MessageCircle, Radio, Search, Settings, StickyNote, TrendingUp, UserRound, Users, WandSparkles } from 'lucide-react';
import { Suspense, useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';

import { api } from '../api/client';
import { useUser } from '../context/UserContext';
import { confirm, useUI } from '../store/ui';
import { MusicPlayer } from './MusicPlayer';
import { AddToPlaylist } from './tracks';
import { Avatar, ConfirmHost, Dialog, Menu, Skeleton } from './ui';

/** Sound links are marigold when active, people links are periwinkle. */
const sound = [['/', 'Home', House], ['/music', 'Music', Library], ['/radios', 'Radios', Radio], ['/trends', 'Trends', TrendingUp], ['/companion', 'VibeCompanion', WandSparkles]];
const people = [['/vibeboard', 'VibeBoard', StickyNote], ['/people', 'People', Users], ['/chats', 'Chats', MessageCircle], ['/hangouts', 'Hangouts', CalendarDays], ['/games', 'Games', Gamepad2]];

export function usePulse() {
  useEffect(() => {
    let live = true;
    const beat = async () => {
      if (document.visibilityState !== 'visible') return;
      try { const pulse = await api.get('/pulse'); if (live) useUI.setState({ pulse }); } catch { /* badges wait for the next try */ }
    };
    void beat();
    const t = setInterval(beat, 10000);
    document.addEventListener('visibilitychange', beat);
    return () => { live = false; clearInterval(t); document.removeEventListener('visibilitychange', beat); };
  }, []);
}
const Badge = ({ n, what }) => (n ? <span className="badge" aria-label={`${n} ${what}`}>{n > 99 ? '99+' : n}</span> : null);

/** `pill` slides between items. Only the sidebar passes it, so hidden menus never take part in the animation. */
function Item({ to, label, icon: Icon, tone, onClick, badge, pill }) {
  return <NavLink to={to} end={to === '/'} className={`nav-item ${tone}`} onClick={onClick}>{({ isActive }) => <>{isActive && pill ? <motion.span layoutId="nav" className="nav-pill" transition={{ type: 'spring', stiffness: 460, damping: 40 }} /> : null}<Icon size={20} aria-hidden="true" /><span>{label}</span>{badge}</>}</NavLink>;
}

function SearchBox() {
  const nav = useNavigate();
  const loc = useLocation();
  const [q, setQ] = useState(new URLSearchParams(loc.search).get('q') ?? '');
  useEffect(() => { if (!loc.pathname.startsWith('/search')) setQ(''); }, [loc.pathname]);
  return (
    <form role="search" className="search" onSubmit={(e) => { e.preventDefault(); if (q.trim()) nav(`/search?q=${encodeURIComponent(q.trim())}`); }}>
      <Search size={18} aria-hidden="true" /><input type="search" aria-label="Search music, people, playlists and hangouts" placeholder="Search music, people, hangouts" value={q} maxLength={80} onChange={(e) => setQ(e.target.value)} />
    </form>
  );
}

export function Shell() {
  usePulse();
  const { me, logout } = useUser();
  const { pulse } = useUI();
  const nav = useNavigate();
  const loc = useLocation();
  const [more, setMore] = useState(false);
  useEffect(() => { setMore(false); window.scrollTo(0, 0); }, [loc.pathname]);
  const leave = () => confirm({ title: 'Log out?', message: 'Music stops, and you will need your password to come back.', action: 'Log out', keep: 'Stay', run: async () => { await logout(); nav('/login'); } });
  const chats = <Badge n={pulse.unread_messages} what="unread messages" />;
  const bell = pulse.unread_notifications;
  return (
    <div className="app">
      <a className="skip" href="#main">Skip to content</a>
      <aside className="sidebar">
        <NavLink to="/" className="logo"><img src="/icon.svg" alt="" width="34" height="34" />Musicly</NavLink>
        <nav aria-label="Main">
          <div>{sound.map(([to, label, icon]) => <Item key={to} pill {...{ to, label, icon }} tone="sound" />)}</div>
          <div>{people.map(([to, label, icon]) => <Item key={to} pill {...{ to, label, icon }} tone="people" badge={to === '/chats' ? chats : null} />)}</div>
        </nav>
      </aside>
      <header className="topbar">
        <NavLink to="/" className="logo logo-small" aria-label="Musicly home"><img src="/icon.svg" alt="" width="34" height="34" /></NavLink>
        <SearchBox />
        <NavLink to="/notifications" className="icon-btn bell" aria-label={bell ? `Notifications, ${bell} unread` : 'Notifications'} title="Notifications"><Bell size={20} aria-hidden="true" />{bell ? <span className="badge" aria-hidden="true">{bell > 99 ? '99+' : bell}</span> : null}</NavLink>
        <Menu icon={() => <Avatar person={me} size={34} />} label="Your account" items={[
          { label: 'Your profile', icon: UserRound, run: () => nav(`/people/${me.username}`) }, { label: 'Settings', icon: Settings, run: () => nav('/settings') }, { label: 'Log out', icon: LogOut, run: leave }]} />
      </header>
      <main id="main" tabIndex={-1}>
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={loc.pathname} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.16 }}><Suspense fallback={<div className="page"><Skeleton /></div>}><Outlet /></Suspense></motion.div>
        </AnimatePresence>
      </main>
      <MusicPlayer />
      <nav className="tabbar" aria-label="Main">
        {[sound[0], sound[1]].map(([to, label, icon]) => <Item key={to} {...{ to, label, icon }} tone="sound" />)}
        {[people[0], people[2]].map(([to, label, icon]) => <Item key={to} {...{ to, label, icon }} tone="people" badge={to === '/chats' ? chats : null} />)}
        <button type="button" className="nav-item" aria-haspopup="dialog" onClick={() => setMore(true)}><MenuIcon size={20} aria-hidden="true" /><span>More</span></button>
      </nav>
      {more ? <Dialog title="More" onClose={() => setMore(false)}><nav aria-label="More" className="more-nav">{[...sound.slice(2).map((x) => [...x, 'sound']), ...[people[1], people[3], people[4]].map((x) => [...x, 'people']), ['/settings', 'Settings', Settings, '']].map(([to, label, icon, tone]) => <Item key={to} {...{ to, label, icon, tone }} onClick={() => setMore(false)} />)}</nav></Dialog> : null}
      <AddToPlaylist />
      <ConfirmHost />
    </div>
  );
}
