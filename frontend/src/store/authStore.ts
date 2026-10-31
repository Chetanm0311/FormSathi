import { create } from "zustand";
import { persist } from "zustand/middleware";
import api from "../services/api";

interface AuthState {
  token: string | null;
  userId: string | null;
  userName: string | null;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string, language?: string) => Promise<void>;
  logout: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      userId: null,
      userName: null,
      isAuthenticated: false,

      login: async (email, password) => {
        const { data } = await api.post("/auth/login", { email, password });
        set({
          token: data.access_token,
          userId: data.user_id,
          userName: data.name,
          isAuthenticated: true,
        });
      },

      register: async (name, email, password, language = "en") => {
        const { data } = await api.post("/auth/register", {
          name,
          email,
          password,
          preferred_language: language,
        });
        set({
          token: data.access_token,
          userId: data.user_id,
          userName: data.name,
          isAuthenticated: true,
        });
      },

      logout: () =>
        set({ token: null, userId: null, userName: null, isAuthenticated: false }),
    }),
    { name: "formsathi-auth" }
  )
);
