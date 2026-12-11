import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, refreshAccessToken, session, unwrap, type Me } from "../api/client";

type LoginResult = { accessToken?: string; refreshToken?: string; user?: Me };

type AuthState = {
  user: Me | null;
  ready: boolean;
  signIn: (result: LoginResult) => Promise<void>;
  signOut: () => Promise<void>;
  setUser: (user: Me) => void;
};

/** Called on sign-out before the session ends, e.g. to delete the device's push token (spec 2.1 Logout). */
type SignOutHook = () => Promise<{ deviceId?: number } | void>;
const signOutHooks = new Set<SignOutHook>();
export function onSignOut(hook: SignOutHook) {
  signOutHooks.add(hook);
  return () => {
    signOutHooks.delete(hook);
  };
}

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

  const signIn = useCallback(async (result: LoginResult) => {
    await session.start(result);
    setUser(result.user ?? null);
  }, []);

  const signOut = useCallback(async () => {
    let deviceId: number | undefined;
    for (const hook of signOutHooks) {
      const result = await hook().catch(() => undefined);
      if (result?.deviceId) deviceId = result.deviceId;
    }
    const refreshToken = (await session.refreshToken()) ?? undefined;
    await api.POST("/auth/logout", { body: { refreshToken: refreshToken ?? "", deviceId } }).catch(() => undefined);
    await session.end();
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
