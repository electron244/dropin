import { AnimatePresence, motion } from 'framer-motion';
import { Check, CircleAlert, RefreshCw, X } from 'lucide-react';
import { useEffect, useId, useRef, useState } from 'react';
import { Link } from 'react-router-dom';

import { useSubmit } from '../hooks/useApi';
import { useUI } from '../store/ui';

export function Button({ kind = 'plain', icon: Icon, busy, children, className = '', to, ...rest }) {
  const inner = <>{Icon ? <Icon size={18} aria-hidden="true" /> : null}{children ? <span>{children}</span> : null}</>;
  const cls = `btn btn-${kind} ${children ? '' : 'btn-icon'} ${className}`;
  if (to) return <Link to={to} className={cls} {...rest}>{inner}</Link>;
  return <button type="button" className={cls} aria-busy={busy || undefined} {...rest} disabled={rest.disabled || busy}>{inner}</button>;
}
/** An icon with a name for screen readers and a tooltip for everyone else. */
export function IconButton({ icon: Icon, label, on, tone = '', size = 20, className = '', ...rest }) {
  return <button type="button" className={`icon-btn ${on ? 'is-on' : ''} ${tone} ${className}`} aria-label={label} title={label} aria-pressed={on === undefined ? undefined : on} {...rest}><Icon size={size} aria-hidden="true" /></button>;
}

export function Page({ title, intro, actions, children, tone = '' }) {
  return (
    <div className={`page ${tone}`}>
      <header className="page-head"><div><h1>{title}</h1>{intro ? <p className="soft">{intro}</p> : null}</div>{actions ? <div className="row">{actions}</div> : null}</header>
      {children}
    </div>
  );
}
export function Section({ title, action, children }) {
  return <section className="section"><div className="section-head"><h2>{title}</h2>{action}</div>{children}</section>;
}
/** Items slide in one after another the first time they scroll into view. */
export function Reveal({ children, i = 0, className, as = 'div', ...rest }) {
  const M = motion[as];
  return <M className={className} initial={{ opacity: 0, y: 14 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '0px 0px -24px' }} transition={{ duration: 0.32, delay: Math.min(i, 8) * 0.04, ease: [0.2, 0.7, 0.2, 1] }} {...rest}>{children}</M>;
}

export function Tabs({ value, options, onChange, label }) {
  const group = useId();
  return (
    <div className="tabs" role="tablist" aria-label={label}>
      {options.map(([v, text]) => (
        <button key={v} type="button" role="tab" aria-selected={v === value} className={v === value ? 'on' : ''} onClick={() => onChange(v)}>
          {v === value ? <motion.span layoutId={group} className="tab-pill" transition={{ type: 'spring', stiffness: 480, damping: 38 }} /> : null}<span>{text}</span>
        </button>
      ))}
    </div>
  );
}

export function Empty({ title, children, action }) {
  return <div className="empty"><h3>{title}</h3>{children ? <p className="soft">{children}</p> : null}{action}</div>;
}
export function Failed({ error, retry }) {
  return <div className="empty" role="alert"><h3>{error?.status === 404 ? 'This is not here' : 'This did not load'}</h3><p className="soft">{error?.message}</p>{retry && error?.status !== 404 ? <Button icon={RefreshCw} onClick={retry}>Try again</Button> : null}</div>;
}
export function Skeleton({ rows = 5, kind = 'row' }) {
  return <div className={`skeleton skeleton-${kind}`} role="status" aria-label="Loading">{Array.from({ length: rows }, (_, i) => <div key={i}><span /><span /><span /></div>)}</div>;
}
/** Loading, failed, empty or ready: every list goes through this. */
export function Loaded({ q, empty, skeleton, children }) {
  if (q.loading) return skeleton ?? <Skeleton />;
  if (q.data === undefined) return <Failed error={q.error} retry={q.reload} />;
  const list = Array.isArray(q.data) ? q.data : q.data?.items;
  return <>{q.error ? <Notice>{`Showing earlier results. ${q.error.message}`} <button type="button" className="link" onClick={q.reload}>Try again</button></Notice> : null}{empty && list?.length === 0 ? empty : children(q.data)}</>;
}
export function More({ q }) {
  return q.hasMore ? <Button className="more" busy={q.busy} onClick={q.next}>Show more</Button> : null;
}
export function Notice({ children, tone = 'error' }) {
  return <p className={`notice notice-${tone}`} role={tone === 'error' ? 'alert' : undefined}><CircleAlert size={18} aria-hidden="true" /><span>{children}</span></p>;
}

export function Field({ label, hint, error, children }) {
  const id = useId();
  return (
    <div className={`field ${error ? 'has-error' : ''}`}>
      <label htmlFor={id}>{label}</label>
      {children({ id, 'aria-invalid': error ? true : undefined, 'aria-describedby': error || hint ? `${id}-n` : undefined })}
      {error || hint ? <p id={`${id}-n`} className={error ? 'field-error' : 'soft small'}>{error || hint}</p> : null}
    </div>
  );
}
export function Input({ label, hint, error, area, ...rest }) {
  return <Field label={label} hint={hint} error={error}>{(p) => (area ? <textarea rows={3} {...p} {...rest} /> : <input {...p} {...rest} />)}</Field>;
}
export function Select({ label, hint, error, options, ...rest }) {
  return <Field label={label} hint={hint} error={error}>{(p) => <select {...p} {...rest}>{options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>}</Field>;
}
export function Switch({ label, hint, checked, onChange, disabled }) {
  return (
    <label className="switch"><span><b>{label}</b>{hint ? <span className="soft small">{hint}</span> : null}</span>
      <input type="checkbox" role="switch" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} /><i aria-hidden="true" />
    </label>
  );
}

export function Dialog({ title, onClose, children, footer, wide }) {
  const ref = useRef(null);
  const close = useRef(onClose);
  useEffect(() => { close.current = onClose; });
  useEffect(() => {
    const el = ref.current;
    if (!el.open) el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog ref={ref} className={`dialog ${wide ? 'dialog-wide' : ''}`} aria-label={title} onCancel={(e) => { e.preventDefault(); close.current(); }} onPointerDown={(e) => { if (e.target === ref.current) close.current(); }}>
      <motion.div initial={{ opacity: 0, y: 18, scale: 0.985 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ duration: 0.2, ease: [0.2, 0.7, 0.2, 1] }}>
        <header><h2>{title}</h2><IconButton icon={X} label="Close" onClick={onClose} /></header>
        <div className="dialog-body">{children}</div>
        {footer ? <footer>{footer}</footer> : null}
      </motion.div>
    </dialog>
  );
}
export function ConfirmHost() {
  const { confirming: c, set } = useUI();
  return c ? <Confirm key={c.title} c={c} close={() => set({ confirming: null })} /> : null;
}
function Confirm({ c, close }) {
  const { busy, error, submit } = useSubmit();
  const [text, setText] = useState('');
  return (
    <Dialog title={c.title} onClose={close} footer={<><Button onClick={close}>{c.keep ?? 'Go back'}</Button><Button kind={c.safe ? 'sound' : 'danger'} busy={busy} disabled={c.password && !text} onClick={() => submit(async () => { await c.run(text); close(); })}>{c.action}</Button></>}>
      <p>{c.message}</p>
      {c.password ? <Input label="Your password" type="password" autoComplete="current-password" value={text} onChange={(e) => setText(e.target.value)} /> : null}
      {error ? <Notice>{error.message}</Notice> : null}
    </Dialog>
  );
}
export function Toasts() {
  const { toasts, dismiss } = useUI();
  return (
    <div className="toasts" role="status" aria-live="polite">
      <AnimatePresence>
        {toasts.map((t) => (
          <motion.div key={t.id} layout className={`toast toast-${t.tone}`} initial={{ opacity: 0, y: -14 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, scale: 0.96 }} transition={{ duration: 0.2 }}>
            {t.tone === 'ok' ? <Check size={18} aria-hidden="true" /> : <CircleAlert size={18} aria-hidden="true" />}<span>{t.message}</span><IconButton icon={X} size={16} label="Dismiss" onClick={() => dismiss(t.id)} />
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}

/** A button that opens a small list of actions. Arrow keys, Escape and clicking away all work. */
export function Menu({ icon, label, items }) {
  const [open, setOpen] = useState(false);
  const [up, setUp] = useState(false);
  const box = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    box.current.querySelector('[role=menuitem]')?.focus();
    const away = (e) => { if (!box.current?.contains(e.target)) setOpen(false); };
    document.addEventListener('pointerdown', away);
    return () => document.removeEventListener('pointerdown', away);
  }, [open]);
  const keys = (e) => {
    if (!open) return;
    if (e.key === 'Escape') { e.stopPropagation(); setOpen(false); box.current.querySelector('button').focus(); }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const all = [...box.current.querySelectorAll('[role=menuitem]')];
      all[(all.indexOf(document.activeElement) + (e.key === 'ArrowDown' ? 1 : -1) + all.length) % all.length]?.focus();
    }
  };
  const list = items.filter(Boolean);
  return (
    <div className="menu" ref={box} onKeyDown={keys}>
      <IconButton icon={icon} label={label} aria-haspopup="menu" aria-expanded={open} onClick={(e) => { setUp(e.currentTarget.getBoundingClientRect().bottom + list.length * 44 + 110 > window.innerHeight); setOpen(!open); }} />
      {open ? (
        <motion.div role="menu" className={up ? 'menu-list up' : 'menu-list'} initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.12 }}>
          {list.map(({ label: text, icon: Icon, run, danger }) => <button key={text} type="button" role="menuitem" className={danger ? 'danger' : ''} onClick={() => { setOpen(false); run(); }}><Icon size={18} aria-hidden="true" />{text}</button>)}
        </motion.div>
      ) : null}
    </div>
  );
}

export function Avatar({ person, size = 40 }) {
  const letters = person.display_name.split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase();
  return person.avatar ? <img className="avatar" src={person.avatar} alt="" width={size} height={size} /> : <span className="avatar" style={{ width: size, height: size, fontSize: size * 0.38 }} aria-hidden="true">{letters}</span>;
}
export function PersonLink({ person, children, size = 40 }) {
  return <Link className="person" to={`/people/${person.username}`}><Avatar person={person} size={size} /><span><b>{person.display_name}</b><span className="soft small">{children ?? `@${person.username}`}</span></span></Link>;
}
