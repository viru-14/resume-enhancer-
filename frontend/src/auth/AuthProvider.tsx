import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";

import * as authApi from "../api/auth";
import type { LoginInput, RegisterInput } from "../api/auth";
import { SESSION_EXPIRED_EVENT } from "../api/client";
import { AuthContext, type AuthState } from "./context";
import { hasTokens } from "./tokens";

const ME_QUERY_KEY = ["auth", "me"] as const;

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  // Whether a (possibly stale) session exists locally; the me-query proves it.
  const [sessionPresent, setSessionPresent] = useState(hasTokens);

  const meQuery = useQuery({
    queryKey: ME_QUERY_KEY,
    queryFn: authApi.fetchMe,
    enabled: sessionPresent,
    retry: false,
    staleTime: 5 * 60 * 1000,
  });

  // The api client fires this when a token refresh finally fails.
  useEffect(() => {
    const onSessionExpired = () => {
      setSessionPresent(false);
      queryClient.removeQueries({ queryKey: ME_QUERY_KEY });
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, onSessionExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onSessionExpired);
  }, [queryClient]);

  const login = useCallback(
    async (input: LoginInput) => {
      const { user } = await authApi.login(input);
      queryClient.setQueryData(ME_QUERY_KEY, user);
      setSessionPresent(true);
    },
    [queryClient],
  );

  const register = useCallback(
    async (input: RegisterInput) => {
      const { user } = await authApi.register(input);
      queryClient.setQueryData(ME_QUERY_KEY, user);
      setSessionPresent(true);
    },
    [queryClient],
  );

  const logout = useCallback(async () => {
    await authApi.logout();
    setSessionPresent(false);
    queryClient.clear();
  }, [queryClient]);

  const value = useMemo<AuthState>(
    () => ({
      user: sessionPresent ? (meQuery.data ?? null) : null,
      isLoading: sessionPresent && meQuery.isPending,
      login,
      register,
      logout,
    }),
    [sessionPresent, meQuery.data, meQuery.isPending, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
