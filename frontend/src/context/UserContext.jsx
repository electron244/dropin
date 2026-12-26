import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import { api, setSignedOutHandler } from '../api/client';
import { endSession, setKeepPlaying, startSession } from '../store/player';

const Ctx = createContext(null);
export const useUser = () => useContext(Ctx);

export function UserProvider({ children }) {
  const [state, setState] = useState({ status: 'loading', me: null });

  const load = useCallback(async () => {
    setState((s) => ({ ...s, status: 'loading' }));
    try {
      setState({ status: 'in', me: await api.get('/auth/me') });
    } catch (e) {
      setState({ status: e.status === 401 ? 'out' : 'offline', me: null });
    }
  }, []);

  useEffect(() => {
    setSignedOutHandler(() => { endSession(); setState({ status: 'out', me: null }); });
    void load();
  }, [load]);

  const me = state.me;
  useEffect(() => { if (me?.id) void startSession(me.id); }, [me?.id]);
  useEffect(() => { setKeepPlaying(me?.preferences.keep_playing ?? true); }, [me?.preferences.keep_playing]);
  useEffect(() => {
    const theme = me?.preferences.theme ?? 'dark';
    document.documentElement.dataset.theme = theme;
    document.querySelector('meta[name=theme-color]').content = theme === 'dark' ? '#16141b' : '#f4f2f7';
  }, [me?.preferences.theme]);

  const value = useMemo(() => ({
    ...state,
    reload: load,
    setMe: (next) => setState({ status: 'in', me: next }),
    login: async (login, password) => setState({ status: 'in', me: await api.post('/auth/login', { login, password }) }),
    register: async (body) => setState({ status: 'in', me: await api.post('/auth/register', body) }),
    logout: async () => { await api.post('/auth/logout'); endSession(); setState({ status: 'out', me: null }); },
    forget: () => { endSession(); setState({ status: 'out', me: null }); },
  }), [state, load]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
