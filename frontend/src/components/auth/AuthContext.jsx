import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import * as authApi from "../../services/authApi.js";
import { setCsrfToken } from "../../services/httpClient";

/**
 * Holds who is signed in and keeps the in-memory CSRF token synced with `httpClient`
 * so every authenticated mutation sends `X-CSRF-Token` automatically.
 */
const SIGNED_OUT = { status: "unauthenticated", user: null, csrfToken: null, error: "" };
const AuthContext = createContext(null);

const signedIn = (s) => {
  setCsrfToken(s.csrfToken);
  return { status: "authenticated", user: s.user, csrfToken: s.csrfToken, error: "" };
};

export function AuthProvider({ children }) {
  const [state, setState] = useState({ status: "loading", user: null, csrfToken: null, error: "" });

  useEffect(() => {
    let alive = true;
    authApi.getSession()
      .then((s) => {
        if (!alive) return;
        if (s) setState(signedIn(s));
        else {
          setCsrfToken(null);
          setState(SIGNED_OUT);
        }
      })
      .catch((err) => {
        if (!alive) return;
        setCsrfToken(null);
        setState({ ...SIGNED_OUT, error: err.message });
      });
    return () => { alive = false; };
  }, []);

  const signIn = useCallback(async (credentials) => {
    setState(signedIn(await authApi.login(credentials)));
  }, []);

  const register = useCallback(async (form) => {
    setState(signedIn(await authApi.register(form)));
  }, []);

  const signOut = useCallback(async () => {
    try {
      await authApi.logout(state.csrfToken);
    } catch (err) {
      const fresh = await authApi.getSession().catch(() => { throw err; });
      if (fresh) await authApi.logout(fresh.csrfToken);
    }
    setCsrfToken(null);
    setState(SIGNED_OUT);
  }, [state.csrfToken]);

  const value = useMemo(() => ({ ...state, signIn, register, signOut }), [state, signIn, register, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>.");
  return ctx;
}
