import api from '@api/apiClient';

export interface ProfileResponse {
  onboarding_complete: boolean;
  preference_vector: Record<string, any> | null;
  display_currency?: string;
  display_currencies?: string[];
}

const onboardingService = {
  getProfile: async (): Promise<ProfileResponse> => {
    const res = await api.get<ProfileResponse>('/profile/me');
    return res.data;
  },

  saveOnboarding: async (
    preferenceVector: Record<string, any>
  ): Promise<ProfileResponse> => {
    const res = await api.post<ProfileResponse>('/profile/onboarding', {
      preference_vector: preferenceVector,
    });
    return res.data;
  },
};

export default onboardingService;
