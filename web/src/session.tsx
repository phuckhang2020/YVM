/** The signed-in family member and the categories they may see. */
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { useNavigate } from "react-router";
import { AUTH_EXPIRED_EVENT, api, type Category, type Me, tokens, unwrap } from "./api/client";

interface Session {
  me: Me | null;
  categories: Category[];
  loading: boolean;
  setMe: (me: Me) => void;
  refresh: () => Promise<void>;
  signOut: () => void;
}

const SessionContext = createContext<Session | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const [me, setMe] = useState<Me | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    if (!tokens.profile()) {
      setMe(null);
      setCategories([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [meData, cats] = await Promise.all([
        api.GET("/api/v1/me").then(unwrap),
        api.GET("/api/v1/me/categories").then(unwrap),
      ]);
      setMe(meData);
      setCategories(cats);
    } catch {
      setMe(null);
    } finally {
      setLoading(false);
    }
  }, []);

  const signOut = useCallback(() => {
    tokens.setProfile(null);
    setMe(null);
    setCategories([]);
    navigate("/profiles");
  }, [navigate]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    const onExpired = (e: Event) => {
      if ((e as CustomEvent).detail === "profile") {
        setMe(null);
        navigate("/profiles");
      }
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  }, [navigate]);

  return (
    <SessionContext.Provider value={{ me, categories, loading, setMe, refresh, signOut }}>
      {children}
    </SessionContext.Provider>
  );
}

export function useSession(): Session {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession outside SessionProvider");
  return ctx;
}
