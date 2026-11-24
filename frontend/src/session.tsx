import { createContext, useContext, useEffect, useState } from "react";
import type { Session } from "./types";

const KEY = "ca_session";

type AuthValue = {
  session: Session | null;
  setSession: (session: Session | null) => void;
};

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSessionState] = useState<Session | null>(() => {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw) as Session;
    } catch {
      return null;
    }
  });

  function setSession(next: Session | null) {
    setSessionState(next);
    if (next) localStorage.setItem(KEY, JSON.stringify(next));
    else localStorage.removeItem(KEY);
  }

  useEffect(() => {
    const logout = () => setSessionState(null);
    window.addEventListener("ca:unauthorized", logout);
    return () => window.removeEventListener("ca:unauthorized", logout);
  }, []);

  return <AuthContext.Provider value={{ session, setSession }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("AuthProvider is missing");
  return value;
}
