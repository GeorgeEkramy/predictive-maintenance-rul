import { useQueryClient } from "@tanstack/react-query";
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import * as api from "./api";
import { msg } from "../i18n";
import { AppError } from "./errors";
import type { Session } from "./types";

interface Auth {
  session: Session | null;
  restoring: boolean;
  /** Why the person is looking at the sign-in page, if not by choice. */
  notice: AppError | null;
  signIn: (username: string, password: string, code?: string) => Promise<void>;
  signInDemo: () => Promise<void>;
  signOut: () => Promise<void>;
  /** Show the app as this person: used after they have saved their recovery code. */
  enter: (session: Session) => void;
  /** Forget everything on this device without telling the server: the account is gone. */
  leave: () => void;
}

const AuthContext = createContext<Auth | null>(null);

/** The shared account of the public demo (see the server's DEMO_USERNAME). */
export const isDemo = (session: Session | null) => session?.username === "demo-visitor";

/** Who is shown the admin screens. The server decides what they may do there. */
export const seesAdmin = (session: Session | null) => session?.role === "admin" || isDemo(session);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [restoring, setRestoring] = useState(true);
  const [notice, setNotice] = useState<AppError | null>(null);
  const queries = useQueryClient();

  useEffect(() => {
    api.setSignOutHandler(() => {
      queries.clear();
      setSession(null);
      setNotice(new AppError(msg("Your session has ended. Please sign in again."), {}, 401));
    });
    api
      .refreshSession()
      .then(setSession)
      .catch((error) => setNotice(error instanceof AppError ? error : null))
      .finally(() => setRestoring(false));
  }, [queries]);

  const leave = useCallback(() => {
    queries.clear(); // the next user must not see cached data
    setSession(null);
  }, [queries]);

  const value = useMemo<Auth>(
    () => ({
      session,
      restoring,
      notice,
      signIn: async (username, password, code) => {
        setSession(await api.login(username, password, code));
        setNotice(null);
      },
      signInDemo: async () => {
        setSession(await api.demoLogin());
        setNotice(null);
      },
      signOut: async () => {
        await api.logout();
        leave();
      },
      enter: (next) => {
        queries.clear(); // nothing cached for anybody else
        setSession(next);
        setNotice(null);
      },
      leave,
    }),
    [session, restoring, notice, queries, leave],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth needs an AuthProvider");
  return auth;
}
