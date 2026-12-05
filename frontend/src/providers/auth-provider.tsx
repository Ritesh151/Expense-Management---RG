"use client";

import * as React from "react";
import { useI18n } from "@/hooks/use-i18n";
import { authService } from "@/services/auth-service";
import type { UserPublic } from "@/types/auth";

export interface AuthContextValue {
  user: UserPublic | null;
  isLoading: boolean;
  setUser: React.Dispatch<React.SetStateAction<UserPublic | null>>;
  refreshUser: () => Promise<UserPublic | null>;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
}

export const AuthContext = React.createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const { syncAuthenticatedLocale } = useI18n();
  const [user, setUser] = React.useState<UserPublic | null>(null);
  const [isLoading, setIsLoading] = React.useState(true);

  const refreshUser = React.useCallback(async () => {
    try {
      const data = await authService.getMe();
      setUser(data.user);
      syncAuthenticatedLocale(data.user.preferred_locale);
      return data.user;
    } catch {
      setUser(null);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, [syncAuthenticatedLocale]);

  React.useEffect(() => {
    let cancelled = false;
    authService
      .getMe()
      .then((data) => {
        if (!cancelled) {
          setUser(data.user);
          syncAuthenticatedLocale(data.user.preferred_locale);
        }
      })
      .catch(() => {
        if (!cancelled) setUser(null);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [syncAuthenticatedLocale]);

  const logout = React.useCallback(async () => {
    try {
      await authService.logout();
    } finally {
      setUser(null);
    }
  }, []);

  const logoutAll = React.useCallback(async () => {
    try {
      await authService.logoutAll();
    } finally {
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, isLoading, setUser, refreshUser, logout, logoutAll }}
    >
      {children}
    </AuthContext.Provider>
  );
}
