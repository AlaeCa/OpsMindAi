import { create } from "zustand";

interface UserInfo {
  id: string;
  email: string;
  full_name: string;
  role: string;
}

interface AuthState {
  token: string | null;
  user: UserInfo | null;
  setAuth: (token: string, user: UserInfo) => void;
  logout: () => void;
}

const storedToken = typeof window !== "undefined" ? localStorage.getItem("opsmind_token") : null;
const storedUser = typeof window !== "undefined" ? localStorage.getItem("opsmind_user") : null;

export const useAuthStore = create<AuthState>((set) => ({
  token: storedToken,
  user: storedUser ? JSON.parse(storedUser) : null,
  setAuth: (token, user) => {
    localStorage.setItem("opsmind_token", token);
    localStorage.setItem("opsmind_user", JSON.stringify(user));
    set({ token, user });
  },
  logout: () => {
    localStorage.removeItem("opsmind_token");
    localStorage.removeItem("opsmind_user");
    set({ token: null, user: null });
  },
}));
