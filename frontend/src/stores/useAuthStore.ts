import { create } from 'zustand';
import { apiRequest } from '../api/client';
import type { User } from '../types';

interface AuthState {
  user: User | null;
  loading: boolean;
  theme: 'light' | 'dark';
  activeProjectId: string;
  setActiveProjectId: (id: string) => void;
  toggleTheme: () => void;
  fetchMe: () => Promise<void>;
  setUser: (user: User | null) => void;
  logout: () => Promise<void>;
}

const initialTheme = (localStorage.getItem('asads_theme') as 'light' | 'dark') || 'dark';
if (initialTheme === 'dark') {
  document.documentElement.classList.add('dark');
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  loading: true,
  theme: initialTheme,
  activeProjectId: localStorage.getItem('asads_active_project') || '',
  setActiveProjectId: (id) => {
    localStorage.setItem('asads_active_project', id);
    set({ activeProjectId: id });
  },
  toggleTheme: () =>
    set((s) => {
      const next = s.theme === 'dark' ? 'light' : 'dark';
      localStorage.setItem('asads_theme', next);
      document.documentElement.classList.toggle('dark', next === 'dark');
      return { theme: next };
    }),
  fetchMe: async () => {
    set({ loading: true });
    try {
      const user = await apiRequest<User>('/auth/me');
      set({ user, loading: false });
    } catch {
      set({ user: null, loading: false });
    }
  },
  setUser: (user) => set({ user, loading: false }),
  logout: async () => {
    try {
      await apiRequest('/auth/logout', { method: 'POST' });
    } finally {
      set({ user: null });
    }
  },
}));
