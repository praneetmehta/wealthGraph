import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface PrivacyModeState {
  privacyMode: boolean;
  togglePrivacyMode: () => void;
  setPrivacyMode: (enabled: boolean) => void;
}

const usePrivacyModeStore = create<PrivacyModeState>()(
  persist(
    (set, get) => ({
      privacyMode: false,
      togglePrivacyMode: () => set({ privacyMode: !get().privacyMode }),
      setPrivacyMode: (enabled) => set({ privacyMode: enabled }),
    }),
    { name: 'wealthgraph-privacy-mode' },
  ),
);

export default usePrivacyModeStore;
