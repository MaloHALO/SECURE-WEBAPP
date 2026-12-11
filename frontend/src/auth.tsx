import {
  createContext, useCallback, useContext, useEffect, useState,
  type ReactNode,
} from "react";
import { api, ensureCsrf } from "./api";
import type { Me, ModuleInfo } from "./types";

interface AuthContextValue {
  me: Me | null;
  modules: ModuleInfo[];
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  can: (module: string, action: string) => boolean;
}

const AuthContext = createContext<AuthContextValue>(null!);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [modules, setModules] = useState<ModuleInfo[]>([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      await ensureCsrf();
      const [profile, mods] = await Promise.all([
        api<Me>("/auth/me/"),
        api<ModuleInfo[]>("/modules/"),
      ]);
      setMe(profile);
      setModules(mods);
    } catch {
      setMe(null);
      setModules([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const login = async (username: string, password: string) => {
    await ensureCsrf();
    const data = await api<{ user: Me }>("/auth/login/", {
      method: "POST",
      body: { username, password },
    });
    setMe(data.user);
    const mods = await api<ModuleInfo[]>("/modules/");
    setModules(mods);
  };

  const logout = async () => {
    try {
      await api("/auth/logout/", { method: "POST" });
    } catch {
      /* сессия могла уже истечь */
    }
    setMe(null);
    setModules([]);
  };

  const can = (module: string, action: string) =>
    modules.find((m) => m.code === module)?.allowed.includes(action) ?? false;

  return (
    <AuthContext.Provider value={{ me, modules, loading, login, logout, refresh, can }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
