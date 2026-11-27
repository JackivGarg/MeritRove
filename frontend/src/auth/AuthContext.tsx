import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, clearSharedSessionCache } from "../api/client";
import type { UserRole } from "../types";

interface AuthState {
  token: string | null;
  role: UserRole | null;
  username: string | null;
  isAuthenticated: boolean;
  isBootstrapping: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (name: string, email: string, password: string, phone?: string) => Promise<void>;
  logout: () => void;
  refreshIdentity: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

const TOKEN_KEY = "interviewer.token";
const ROLE_KEY = "interviewer.role";
const USERNAME_KEY = "interviewer.username";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));
  const [role, setRole] = useState<UserRole | null>(() => localStorage.getItem(ROLE_KEY) as UserRole | null);
  const [username, setUsername] = useState<string | null>(() => localStorage.getItem(USERNAME_KEY));
  const [isBootstrapping, setBootstrapping] = useState(true);

  useEffect(() => {
    let cancelled = false;
    async function bootstrap() {
      if (!token) {
        setBootstrapping(false);
        return;
      }
      try {
        const user = await api.me(token);
        if (cancelled) return;
        setRole(user.role as UserRole);
        setUsername(user.username);
        localStorage.setItem(ROLE_KEY, user.role);
        localStorage.setItem(USERNAME_KEY, user.username);
      } catch {
        if (cancelled) return;
        clearAuthStorage();
        setToken(null);
        setRole(null);
        setUsername(null);
      } finally {
        if (!cancelled) setBootstrapping(false);
      }
    }
    bootstrap();
    return () => {
      cancelled = true;
    };
  }, [token]);

  async function login(email: string, password: string) {
    // Session storage is browser-tab scoped, not account scoped. Remove the
    // previous account's short-lived view data before accepting a new login.
    clearSharedSessionCache();
    const result = await api.login(email, password);
    setToken(result.access_token);
    setRole(result.role);
    localStorage.setItem(TOKEN_KEY, result.access_token);
    localStorage.setItem(ROLE_KEY, result.role);
    try {
      const user = await api.me(result.access_token);
      setUsername(user.username || email);
      setRole(user.role as UserRole);
      localStorage.setItem(USERNAME_KEY, user.username || email);
      localStorage.setItem(ROLE_KEY, user.role);
    } catch {
      setUsername(email);
      localStorage.setItem(USERNAME_KEY, email);
    }
  }

  async function signup(name: string, email: string, password: string, phone?: string) {
    await api.signup(name, email, password, phone);
    await login(email, password);
  }

  function logout() {
    clearAuthStorage();
    setToken(null);
    setRole(null);
    setUsername(null);
  }

  async function refreshIdentity() {
    if (!token) return;
    const user = await api.me(token);
    setUsername(user.username);
    setRole(user.role as UserRole);
    localStorage.setItem(USERNAME_KEY, user.username);
    localStorage.setItem(ROLE_KEY, user.role);
  }

  const value = useMemo<AuthState>(() => ({
    token,
    role,
    username,
    isAuthenticated: Boolean(token),
    isBootstrapping,
    login,
    signup,
    logout,
    refreshIdentity
  }), [token, role, username, isBootstrapping]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

function clearAuthStorage() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(ROLE_KEY);
  localStorage.removeItem(USERNAME_KEY);
  clearSharedSessionCache();
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
