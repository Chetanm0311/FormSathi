import { create } from "zustand";
import { persist } from "zustand/middleware";
import api from "../services/api";

export type Role = "citizen" | "admin";

interface AuthState {
  token: string | null;
  userId: string | null;
  userName: string | null;
  // Used only to choose which area of the UI to show. The server re-checks the role from the
  // database on every admin request, so editing this value in the browser grants nothing.
  role: Role;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<Role>;
  register: (name: string, email: string, password: string, language?: string) => Promise<Role>;
  logout: () => void;
}

const toRole = (value: unknown): Role => (value === "admin" ? "admin" : "citizen");

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      userId: null,
      userName: null,
      role: "citizen",
      isAuthenticated: false,

      login: async (email, password) => {
        const { data } = await api.post("/auth/login", { email, password });
        const role = toRole(data.role);
        set({
          token: data.access_token,
          userId: data.user_id,
          userName: data.name,
          role,
          isAuthenticated: true,
        });
        return role;
      },

      register: async (name, email, password, language = "en") => {
        const { data } = await api.post("/auth/register", {
          name,
          email,
          password,
          preferred_language: language,
        });
        const role = toRole(data.role);
        set({
          token: data.access_token,
          userId: data.user_id,
          userName: data.name,
          role,
          isAuthenticated: true,
        });
        return role;
      },

      logout: () =>
        set({ token: null, userId: null, userName: null, role: "citizen", isAuthenticated: false }),
    }),
    { name: "formsathi-auth" }
  )
);
