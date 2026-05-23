import { create } from 'zustand';

interface OnboardingState {
  /** Has the server been queried this session? */
  checked: boolean;
  /** True once the user has completed or explicitly skipped onboarding. */
  complete: boolean;
  setChecked: (v: boolean) => void;
  setComplete: (v: boolean) => void;
}

const useOnboardingStore = create<OnboardingState>((set) => ({
  checked: false,
  complete: false,
  setChecked: (v) => set({ checked: v }),
  setComplete: (v) => set({ complete: v }),
}));

export default useOnboardingStore;
