import api from '@api/apiClient';

interface LoginResponse {
  access_token: string;
  token_type: string;
}

interface RegisterResponse {
  access_token: string;
  token_type: string;
}

const authService = {
  login: async (username: string, password: string): Promise<LoginResponse> => {
    const formData = new FormData();
    formData.append('username', username);
             formData.append('password', password);

    const response = await api.post<LoginResponse>('/auth/login', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },

  register: async (username: string, password: string): Promise<RegisterResponse> => {
    const response = await api.post<RegisterResponse>('/auth/register', {
      username,
      password,
    });
    return response.data;
  },
};

export default authService;
