import { ImagePlus, LogOut, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { api } from '../api/client';
import { Avatar, Button, Input, Notice, Page, Section, Select, Switch, Tabs } from '../components/ui';
import { useUser } from '../context/UserContext';
import { useApi, useSubmit, useTitle } from '../hooks/useApi';
import { confirm, notify } from '../store/ui';

export default function Settings() {
  useTitle('Settings');
  const [tab, setTab] = useState('profile');
  return (
    <Page title="Settings" tone="narrow">
      <Tabs label="Settings" value={tab} onChange={setTab} options={[['profile', 'Profile'], ['app', 'App and privacy'], ['account', 'Account']]} />
      {tab === 'profile' ? <ProfileTab /> : tab === 'app' ? <AppTab /> : <AccountTab />}
    </Page>
  );
}

function ProfileTab() {
  const { me, setMe } = useUser();
  const campuses = useApi('/campuses');
  const [f, setF] = useState({ display_name: me.display_name, username: me.username, bio: me.bio, campus_id: me.campus?.id ?? '' });
  const { busy, error, submit } = useSubmit();
  const photo = useSubmit();
  const bind = (k) => ({ value: f[k], onChange: (e) => setF({ ...f, [k]: e.target.value }), error: error?.fields?.[k] ?? (k === 'username' && error?.code === 'username_taken' ? error.message : undefined) });
  const save = (e) => { e.preventDefault(); void submit(async () => { setMe(await api.patch('/me', { ...f, campus_id: f.campus_id || null })); notify('Profile saved'); }); };
  return (
    <form className="stack settings" onSubmit={save}>
      <div className="row"><Avatar person={me} size={84} />
        <label className="btn btn-plain"><ImagePlus size={18} aria-hidden="true" /><span>{photo.busy ? 'Uploading' : 'Choose a picture'}</span><input className="hidden-file" type="file" accept="image/png,image/jpeg,image/webp" disabled={photo.busy} onChange={(e) => { const file = e.target.files[0]; e.target.value = ''; if (file) void photo.submit(async () => { setMe(await api.form('PUT', '/me/avatar', { file })); notify('Picture changed'); }); }} /></label>
        {me.avatar ? <Button onClick={() => photo.submit(async () => setMe(await api.del('/me/avatar')))}>Remove</Button> : null}</div>
      {photo.error ? <Notice>{photo.error.message}</Notice> : null}
      {error ? <Notice>{error.message}</Notice> : null}
      <Input label="Name" required maxLength={60} {...bind('display_name')} /><Input label="Username" required maxLength={24} autoCapitalize="none" {...bind('username')} /><Input label="About you" area maxLength={300} {...bind('bio')} />
      <Select label="Campus" {...bind('campus_id')} hint={campuses.data?.length === 0 ? 'No campuses have been added yet. Whoever runs this Musicly can add one.' : undefined} options={[['', 'Not set'], ...(campuses.data ?? []).map((c) => [c.id, c.email_domain ? `${c.name} (needs an @${c.email_domain} email)` : c.name])]} />
      <Button kind="sound" type="submit" busy={busy}>Save profile</Button>
    </form>
  );
}

/** Each switch saves itself, and goes back if saving fails. */
function AppTab() {
  const { me, setMe } = useUser();
  const { busy, submit } = useSubmit();
  const save = (patch) => submit(async () => {
    const before = me;
    setMe({ ...me, ...patch, preferences: { ...me.preferences, ...patch.preferences } });
    try { setMe(await api.patch('/me', { ...patch, ...(patch.preferences && { preferences: { ...me.preferences, ...patch.preferences } }) })); } catch (e) { setMe(before); notify(`Not saved. ${e.message}`, 'error'); }
  });
  const p = me.preferences;
  const pref = (key, label, hint) => <Switch label={label} hint={hint} checked={p[key]} disabled={busy} onChange={(v) => save({ preferences: { [key]: v } })} />;
  return (
    <div className="settings">
      <Section title="Look"><Tabs label="Theme" value={p.theme} onChange={(theme) => save({ preferences: { theme } })} options={[['dark', 'Dark'], ['light', 'Light']]} /></Section>
      <Section title="Playback">{pref('keep_playing', 'Keep playing', 'When the queue ends, continue with tracks in the same mood.')}</Section>
      <Section title="Privacy">
        <Switch label="Private account" hint="People ask before following. Only followers see your posts and playlists." checked={me.is_private} disabled={busy} onChange={(v) => save({ is_private: v })} />
        <Switch label="Show what I last listened to" hint="Appears on your profile." checked={me.share_listening} disabled={busy} onChange={(v) => save({ share_listening: v })} />
        <Switch label="Messages only from people I follow" checked={me.messages_from === 'following'} disabled={busy} onChange={(v) => save({ messages_from: v ? 'following' : 'everyone' })} />
      </Section>
      <Section title="Notify me about">{pref('notify_follows', 'Follows and requests')}{pref('notify_posts', 'Likes and comments')}{pref('notify_messages', 'Messages', 'Unread counts still show in Chats.')}{pref('notify_hangouts', 'Hangouts')}</Section>
    </div>
  );
}

function AccountTab() {
  const { me, logout, forget } = useUser();
  const nav = useNavigate();
  const [f, setF] = useState({ current_password: '', new_password: '', again: '' });
  const { busy, error, submit, setError } = useSubmit();
  const bind = (k) => ({ type: 'password', required: true, value: f[k], onChange: (e) => setF({ ...f, [k]: e.target.value }) });
  const save = (e) => {
    e.preventDefault();
    if (f.new_password !== f.again) { setError({ message: 'The two new passwords do not match.' }); return; }
    void submit(async () => { await api.post('/auth/password', { current_password: f.current_password, new_password: f.new_password }); setF({ current_password: '', new_password: '', again: '' }); notify('Password changed. Other devices were logged out.'); });
  };
  const remove = () => confirm({ title: 'Delete your account?', message: 'Your profile, uploads, playlists, posts and messages are removed for good.', action: 'Delete my account', keep: 'Keep my account', password: true, run: async (password) => { await api.post('/auth/delete-account', { password }); forget(); nav('/login'); notify('Your account was deleted'); } });
  return (
    <div className="settings">
      <Section title="Email"><p>{me.email}</p></Section>
      <Section title="Change password"><form className="stack" onSubmit={save}>{error ? <Notice>{error.message}</Notice> : null}<Input label="Current password" autoComplete="current-password" {...bind('current_password')} /><Input label="New password" autoComplete="new-password" minLength={10} hint="At least 10 characters." {...bind('new_password')} /><Input label="New password again" autoComplete="new-password" {...bind('again')} /><Button kind="sound" type="submit" busy={busy}>Change password</Button></form></Section>
      <Section title="Leave"><div className="row"><Button icon={LogOut} onClick={async () => { try { await logout(); nav('/login'); } catch (e) { notify(e.message, 'error'); } }}>Log out</Button><Button kind="danger" icon={Trash2} onClick={remove}>Delete account</Button></div></Section>
    </div>
  );
}
