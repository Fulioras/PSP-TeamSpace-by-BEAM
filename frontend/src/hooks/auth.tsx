import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, refreshAccessToken, session, unwrap, type Me } from "../api/client";

type LoginResult = { accessToken?: string; user?: Me };

type AuthState = {
  user: Me | null;
  ready: boolean;
  signIn: (result: LoginResult) => void;
  signOut: () => Promise<void>;
  setUser: (user: Me) => void;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null);
  const [ready, setReady] = useState(false);
  const queryClient = useQueryClient();

  useEffect(() => {
    refreshAccessToken()
      .then(async (token) => (token ? setUser(await unwrap(api.GET("/users/me"))) : null))
      .catch(() => setUser(null))
      .finally(() => setReady(true));
  }, []);

  useEffect(
    () =>
      session.subscribe((token) => {
        if (token === null) setUser(null);
      }),
    [],
  );

  const signIn = useCallback((result: LoginResult) => {
    session.set(result.accessToken ?? null);
    setUser(result.user ?? null);
  }, []);

  const signOut = useCallback(async () => {
    await api.POST("/auth/logout", { body: { refreshToken: "" } }).catch(() => undefined);
    session.set(null);
    queryClient.clear();
  }, [queryClient]);

  const value = useMemo(() => ({ user, ready, signIn, signOut, setUser }), [user, ready, signIn, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const state = useContext(AuthContext);
  if (!state) throw new Error("useAuth must be used inside AuthProvider");
  return state;
}

export function useMe(): Me {
  const { user } = useAuth();
  if (!user) throw new Error("Not signed in");
  return user;
}
