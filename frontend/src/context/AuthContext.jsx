import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import apiClient, {
  setUnauthorizedHandler,
  TOKEN_STORAGE_KEY,
  USER_STORAGE_KEY,
} from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_STORAGE_KEY));
  const [user, setUser] = useState(() => {
    const raw = localStorage.getItem(USER_STORAGE_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch {
      return null;
    }
  });
  const [initializing, setInitializing] = useState(Boolean(localStorage.getItem(TOKEN_STORAGE_KEY)));

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    localStorage.removeItem(USER_STORAGE_KEY);
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    return () => setUnauthorizedHandler(null);
  }, [logout]);

  useEffect(() => {
    let active = true;
    async function verifySession() {
      if (!token) {
        if (active) setInitializing(false);
        return;
      }
      try {
        const res = await apiClient.get("/auth/me");
        if (active) {
          setUser(res.data);
          localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(res.data));
        }
      } catch (err) {
        const status = err?.response?.status;
        if (active && (status === 401 || status === 403)) {
          logout();
        }
      } finally {
        if (active) setInitializing(false);
      }
    }
    verifySession();
    return () => {
      active = false;
    };
  }, [token, logout]);

  const persistAuth = useCallback((authPayload) => {
    localStorage.setItem(TOKEN_STORAGE_KEY, authPayload.access_token);
    localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(authPayload.user));
    setToken(authPayload.access_token);
    setUser(authPayload.user);
  }, []);

  const login = useCallback(
    async (email, password) => {
      const res = await apiClient.post("/auth/login", { email, password });
      persistAuth(res.data);
      return res.data;
    },
    [persistAuth]
  );

  const register = useCallback(
    async ({ email, full_name, organization, password }) => {
      const res = await apiClient.post("/auth/register", {
        email,
        full_name,
        organization: organization || null,
        password,
      });
      persistAuth(res.data);
      return res.data;
    },
    [persistAuth]
  );

  const value = useMemo(
    () => ({
      token,
      user,
      initializing,
      isAuthenticated: Boolean(token && user),
      login,
      register,
      logout,
    }),
    [token, user, initializing, login, register, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
