import { useCallback, useEffect, useRef, useState } from 'react';

import { api } from '../api/client';
import { notify } from '../store/ui';

/** Loads `path` (or nothing when it is null), and reloads when path or query change. Optional quiet polling. */
export function useApi(path, query, { pollMs } = {}) {
  const key = path === null ? null : JSON.stringify([path, query ?? {}]);
  const [state, setState] = useState({ key: null, data: undefined, error: null });
  const ticket = useRef(0);

  const load = useCallback(async () => {
    if (!key) return;
    const mine = ++ticket.current;
    const [p, q] = JSON.parse(key);
    try {
      const data = await api.get(p, q);
      if (mine === ticket.current) setState({ key, data, error: null });
    } catch (error) {
      if (mine === ticket.current) setState((s) => ({ key, data: s.key === key ? s.data : undefined, error }));
    }
  }, [key]);

  useEffect(() => { void load(); return () => { ticket.current += 1; }; }, [load]);
  useEffect(() => {
    if (!pollMs || !key) return undefined;
    const t = setInterval(() => { if (document.visibilityState === 'visible') void load(); }, pollMs);
    return () => clearInterval(t);
  }, [pollMs, key, load]);

  const setData = useCallback((change) => {
    ticket.current += 1; // an older reply must not overwrite this
    setState((s) => ({ key, error: null, data: typeof change === 'function' ? change(s.data) : change }));
  }, [key]);
  const fresh = state.key === key;
  return { data: fresh ? state.data : undefined, error: fresh ? state.error : null, loading: !!key && (!fresh || (state.data === undefined && !state.error)), reload: load, setData };
}

/** Adds "load more" to endpoints that answer {items, has_more}. */
export function usePages(path, query) {
  const first = useApi(path, query);
  const [more, setMore] = useState({ pages: [], hasMore: null, busy: false });
  const key = JSON.stringify([path, query]);
  useEffect(() => setMore({ pages: [], hasMore: null, busy: false }), [key, first.data]);
  const items = [...(first.data?.items ?? []), ...more.pages.flat()];
  const next = async () => {
    setMore((m) => ({ ...m, busy: true }));
    try {
      const r = await api.get(path, { ...query, page: more.pages.length + 2 });
      setMore((m) => ({ pages: [...m.pages, r.items], hasMore: r.has_more, busy: false }));
    } catch (e) { notify(e.message, 'error'); setMore((m) => ({ ...m, busy: false })); }
  };
  return { ...first, items, hasMore: more.hasMore ?? first.data?.has_more ?? false, next, busy: more.busy };
}

/** One submission at a time, with its error. */
export function useSubmit() {
  const busyRef = useRef(false);
  const alive = useRef(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const submit = useCallback(async (work) => {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    setError(null);
    try { await work(); } catch (e) { if (alive.current) setError(e); } finally { busyRef.current = false; if (alive.current) setBusy(false); }
  }, []);
  return { busy, error, submit, setError };
}
export function useDebounced(value, ms = 250) {
  const [v, set] = useState(value);
  useEffect(() => { const t = setTimeout(() => set(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}
export function useTitle(title) {
  useEffect(() => { document.title = title ? `${title} | Musicly` : 'Musicly'; }, [title]);
}
