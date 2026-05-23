import { create } from 'zustand';
import snapshotService, { type SnapshotRebuildStatus } from '@features/snapshots/services/snapshotService';

const POLL_MS = 1500;
const DISMISS_AFTER_MS = 8000;

interface SnapshotRebuildStore {
  status: SnapshotRebuildStatus | null;
  polling: boolean;
  pollTimer: ReturnType<typeof setInterval> | null;
  dismissTimer: ReturnType<typeof setTimeout> | null;
  startPolling: () => void;
  stopPolling: () => void;
  fetchStatus: () => Promise<void>;
  dismiss: () => void;
}

const useSnapshotRebuildStore = create<SnapshotRebuildStore>((set, get) => ({
  status: null,
  polling: false,
  pollTimer: null,
  dismissTimer: null,

  stopPolling: () => {
    const { pollTimer, dismissTimer } = get();
    if (pollTimer) clearInterval(pollTimer);
    if (dismissTimer) clearTimeout(dismissTimer);
    set({ polling: false, pollTimer: null, dismissTimer: null });
  },

  fetchStatus: async () => {
    try {
      const status = await snapshotService.getRebuildStatus();
      set({ status });
      if (status.status === 'complete') {
        get().stopPolling();
        const dismissTimer = setTimeout(() => {
          set({ status: null, dismissTimer: null });
        }, DISMISS_AFTER_MS);
        set({ dismissTimer });
      } else if (status.status === 'error') {
        get().stopPolling();
      }
    } catch {
      get().stopPolling();
    }
  },

  startPolling: () => {
    const { polling, stopPolling } = get();
    if (polling) return;
    stopPolling();
    void get().fetchStatus();
    const pollTimer = setInterval(() => {
      void get().fetchStatus();
    }, POLL_MS);
    set({ polling: true, pollTimer });
  },

  dismiss: () => {
    get().stopPolling();
    set({ status: null });
  },
}));

export default useSnapshotRebuildStore;
