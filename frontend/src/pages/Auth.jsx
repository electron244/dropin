import { motion } from 'framer-motion';
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { Button, Input, Notice } from '../components/ui';
import { useUser } from '../context/UserContext';
import { useSubmit, useTitle } from '../hooks/useApi';

/** A decorative waveform: marigold for sound, periwinkle for people. */
const BARS = [9, 14, 22, 30, 38, 41, 47, 52, 60, 58, 64, 71, 66, 74, 80, 77, 85, 90, 84, 92, 100, 94, 88, 91, 82, 86, 75, 70, 73, 62, 57, 60, 48, 42, 37, 31, 26, 18, 12, 8];

function Frame({ title, children, foot }) {
  return (
    <div className="auth">
      <div className="auth-art">
        <div className="logo"><img src="/icon.svg" alt="" width="38" height="38" />Musicly</div>
        <div className="auth-wave" aria-hidden="true">{BARS.map((h, i) => <motion.i key={i} initial={{ scaleY: 0.04 }} animate={{ scaleY: 1 }} transition={{ delay: 0.1 + i * 0.018, type: 'spring', stiffness: 160, damping: 14 }} style={{ height: `${h}%` }} className={i > 26 ? 'p' : ''} />)}</div>
        <p>Music for the corridor, the canteen and the last bus. Bring the people too.</p>
      </div>
      <main className="auth-form"><h1>{title}</h1>{children}<p className="soft">{foot}</p></main>
    </div>
  );
}

export function Login() {
  useTitle('Log in');
  const { login } = useUser();
  const [f, setF] = useState({ login: '', password: '' });
  const { busy, error, submit } = useSubmit();
  return (
    <Frame title="Log in" foot={<>New here? <Link to="/register">Create an account</Link></>}>
      <form className="stack" onSubmit={(e) => { e.preventDefault(); void submit(() => login(f.login, f.password)); }}>
        {error ? <Notice>{error.message}</Notice> : null}
        <Input label="Username or email" autoComplete="username" autoCapitalize="none" required value={f.login} onChange={(e) => setF({ ...f, login: e.target.value })} />
        <Input label="Password" type="password" autoComplete="current-password" required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
        <Button kind="sound" type="submit" busy={busy}>Log in</Button>
      </form>
    </Frame>
  );
}

export function Register() {
  useTitle('Create an account');
  const { register } = useUser();
  const [f, setF] = useState({ display_name: '', username: '', email: '', password: '' });
  const { busy, error, submit } = useSubmit();
  const taken = { username_taken: 'username', email_taken: 'email' }[error?.code];
  const bind = (k) => ({ value: f[k], onChange: (e) => setF({ ...f, [k]: e.target.value }), error: error?.fields?.[k] ?? (taken === k ? error.message : undefined), required: true });
  return (
    <Frame title="Create an account" foot={<>Already have one? <Link to="/login">Log in</Link></>}>
      <form className="stack" onSubmit={(e) => { e.preventDefault(); void submit(() => register(f)); }}>
        {error && !taken && !Object.keys(error.fields ?? {}).length ? <Notice>{error.message}</Notice> : null}
        <Input label="Name" autoComplete="name" maxLength={60} {...bind('display_name')} />
        <Input label="Username" autoComplete="username" autoCapitalize="none" maxLength={24} hint="Letters, numbers and underscores." {...bind('username')} />
        <Input label="Email" type="email" autoComplete="email" hint="Only you can see this." {...bind('email')} />
        <Input label="Password" type="password" autoComplete="new-password" minLength={10} hint="At least 10 characters." {...bind('password')} />
        <Button kind="sound" type="submit" busy={busy}>Create account</Button>
      </form>
    </Frame>
  );
}
