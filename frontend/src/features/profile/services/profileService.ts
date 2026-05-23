import api from '@api/apiClient';

export const ERASE_ALL_DATA_CONFIRMATION = 'ERASE ALL MY DATA';

export interface Profile {
  onboarding_complete: boolean;
  preference_vector: Record<string, unknown> | null;
  display_currency: string;
  display_currencies: string[];
}

export interface EraseUserDataResponse {
  message: string;
  deleted: Record<string, number>;
}

const profileService = {
  getProfile: async (): Promise<Profile> => {
    const { data } = await api.get<Profile>('/profile/me');
    return data;
  },

  updateDisplayCurrency: async (display_currency: string): Promise<Profile> => {
    const { data } = await api.patch<Profile>('/profile/display-currency', { display_currency });
    return data;
  },

  eraseAllData: async (confirmation: string): Promise<EraseUserDataResponse> => {
    const { data } = await api.post<EraseUserDataResponse>('/profile/erase-data', { confirmation });
    return data;
  },
};

export default profileService;
