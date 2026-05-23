import { create } from 'zustand';
import profileService from '@features/profile/services/profileService';
import { DEFAULT_DISPLAY_CURRENCIES } from '@/constants/currencies';

interface DisplayCurrencyState {
  displayCurrency: string;
  displayCurrencies: string[];
  loaded: boolean;
  setDisplayCurrency: (code: string) => Promise<void>;
  loadFromProfile: () => Promise<void>;
  setFromProfile: (displayCurrency: string, displayCurrencies: string[]) => void;
}

const useDisplayCurrencyStore = create<DisplayCurrencyState>((set, get) => ({
  displayCurrency: DEFAULT_DISPLAY_CURRENCIES[0],
  displayCurrencies: [...DEFAULT_DISPLAY_CURRENCIES],
  loaded: false,

  setFromProfile: (displayCurrency, displayCurrencies) => {
    const codes = displayCurrencies.length > 0 ? displayCurrencies : [...DEFAULT_DISPLAY_CURRENCIES];
    const active = codes.includes(displayCurrency) ? displayCurrency : codes[0];
    set({ displayCurrency: active, displayCurrencies: codes, loaded: true });
  },

  setDisplayCurrency: async (code: string) => {
    const upper = code.toUpperCase();
    if (upper === get().displayCurrency) return;
    set({ displayCurrency: upper });
    try {
      await profileService.updateDisplayCurrency(upper);
    } catch {
      await get().loadFromProfile();
    }
  },

  loadFromProfile: async () => {
    try {
      const profile = await profileService.getProfile();
      get().setFromProfile(
        profile.display_currency || DEFAULT_DISPLAY_CURRENCIES[0],
        profile.display_currencies?.length ? profile.display_currencies : [...DEFAULT_DISPLAY_CURRENCIES],
      );
    } catch {
      set({ loaded: true });
    }
  },
}));

export default useDisplayCurrencyStore;
