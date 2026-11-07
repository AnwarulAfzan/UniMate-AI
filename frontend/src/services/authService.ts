import api from './api';
import { AuthResponse, User } from '../types';

export const authService = {
  async register(data: { email: string; password: string; full_name: string }): Promise<User> {
    const res = await api.post<User>('/auth/register', data);
    return res.data;
  },

  async login(data: { email: string; password: string }): Promise<AuthResponse> {
    const res = await api.post<AuthResponse>('/auth/login', data);
    if (res.data.access_token) {
      localStorage.setItem('unimate_token', res.data.access_token);
      localStorage.setItem('unimate_user', JSON.stringify(res.data.user));
    }
    return res.data;
  },

  logout(): void {
    localStorage.removeItem('unimate_token');
    localStorage.removeItem('unimate_user');
  },

  getCurrentUser(): User | null {
    const userStr = localStorage.getItem('unimate_user');
    if (!userStr) return null;
    try {
      return JSON.parse(userStr);
    } catch {
      return null;
    }
  },

  isAuthenticated(): boolean {
    return !!localStorage.getItem('unimate_token');
  },

  async fetchMe(): Promise<User> {
    const res = await api.get<User>('/auth/me');
    localStorage.setItem('unimate_user', JSON.stringify(res.data));
    return res.data;
  },
};
