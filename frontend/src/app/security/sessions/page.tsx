"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Laptop, LogOut, Trash2 } from "lucide-react";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ConfirmationDialog } from "@/components/feedback/confirmation-dialog";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/hooks/use-auth";
import { useToast } from "@/hooks/use-toast";
import { ApiClientError } from "@/lib/api-client";
import { formatCompactDate } from "@/lib/format";
import { authService } from "@/services/auth-service";
import type { SessionPublic } from "@/types/auth";

export default function SessionsPage() {
  const { logoutAll } = useAuth();
  const { pushToast } = useToast();
  const router = useRouter();

  const [sessions, setSessions] = React.useState<SessionPublic[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [confirmLogoutAll, setConfirmLogoutAll] = React.useState(false);
  const [revokingAll, setRevokingAll] = React.useState(false);

  const loadSessions = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await authService.listSessions();
      setSessions(data.sessions);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to load active sessions.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    let cancelled = false;
    authService
      .listSessions()
      .then((data) => {
        if (!cancelled) setSessions(data.sessions);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiClientError
              ? err.message
              : "Unable to load active sessions.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleRevoke = async (sessionId: string) => {
    try {
      await authService.revokeSession(sessionId);
      setSessions((prev) => prev.filter((s) => s.id !== sessionId));
      pushToast({
        title: "Session revoked",
        description: "The selected session has been signed out.",
        variant: "success",
      });
    } catch (err) {
      pushToast({
        title: "Revocation failed",
        description:
          err instanceof ApiClientError ? err.message : "Could not revoke session.",
        variant: "error",
      });
    }
  };

  const handleLogoutAll = async () => {
    setRevokingAll(true);
    try {
      await logoutAll();
      setConfirmLogoutAll(false);
      pushToast({
        title: "All sessions revoked",
        description: "You have been signed out from all devices.",
        variant: "info",
      });
      router.push("/login");
    } finally {
      setRevokingAll(false);
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Active Sessions"
              description="Review and revoke devices currently signed into your account"
              actions={
                <Button
                  variant="danger"
                  leftIcon={<LogOut className="h-4 w-4" aria-hidden="true" />}
                  onClick={() => setConfirmLogoutAll(true)}
                >
                  Logout All Devices
                </Button>
              }
            />

            {loading ? (
              <div className="flex flex-col gap-3">
                <Skeleton variant="card" className="h-24" />
                <Skeleton variant="card" className="h-24" />
              </div>
            ) : error ? (
              <ErrorState message={error} onRetry={() => void loadSessions()} />
            ) : (
              <div className="flex flex-col gap-3">
                {sessions.map((session) => (
                  <div
                    key={session.id}
                    className="flex flex-col justify-between gap-4 rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-5 shadow-[var(--shadow-xs)] sm:flex-row sm:items-center"
                  >
                    <div className="flex items-start gap-3.5">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[var(--radius-md)] bg-bg-secondary text-text-primary">
                        <Laptop className="h-5 w-5" aria-hidden="true" />
                      </div>
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="text-small font-medium text-text-primary">
                            {session.user_agent ?? "Unknown browser"}
                          </p>
                          {session.is_current ? (
                            <Badge variant="accent">Current session</Badge>
                          ) : null}
                        </div>
                        <p className="mt-1 text-caption text-text-secondary">
                          IP: {session.ip_address ?? "Unknown"} · Last active{" "}
                          {formatCompactDate(session.last_used_at)} · Expires{" "}
                          {formatCompactDate(session.expires_at)}
                        </p>
                      </div>
                    </div>

                    <Button
                      variant="secondary"
                      size="sm"
                      leftIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden="true" />}
                      onClick={() => void handleRevoke(session.id)}
                    >
                      Revoke
                    </Button>
                  </div>
                ))}
              </div>
            )}

            <ConfirmationDialog
              open={confirmLogoutAll}
              onClose={() => setConfirmLogoutAll(false)}
              onConfirm={() => void handleLogoutAll()}
              title="Logout from all devices?"
              description="This immediately revokes every active session including your current device."
              confirmLabel="Logout all devices"
              variant="danger"
              isLoading={revokingAll}
            />
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
