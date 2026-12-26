/** Toasts, confirmations and the few panels that open from anywhere. */
import { create } from 'zustand';

let id = 0;
export const useUI = create((set, get) => ({
  toasts: [],
  confirming: null,
  addingTrack: null, // the track shown in "Add to playlist"
  queueOpen: false,
  pulse: { unread_notifications: 0, unread_messages: 0, follow_requests: 0 },
  toast(message, tone = 'ok') {
    const item = { id: ++id, message, tone };
    set((s) => ({ toasts: [...s.toasts.slice(-2), item] }));
    setTimeout(() => get().dismiss(item.id), tone === 'error' ? 6500 : 3200);
  },
  dismiss: (gone) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== gone) })),
  set,
}));
export const notify = (message, tone) => useUI.getState().toast(message, tone);
/** confirm({title, message, action, run}) opens a dialog; `run` may be async and its errors are shown inside. */
export const confirm = (options) => useUI.setState({ confirming: options });
