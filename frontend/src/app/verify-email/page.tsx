"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AuthCardShell } from "@/components/features/auth/auth-card-shell";
import { LoadingIndicator } from "@/components/feedback/loading-indicator";
import { Button } from "@/components/ui/button";
import { Divider } from "@/components/ui/divider";
import { Input } from "@/components/ui/input";
import { ApiClientError } from "@/lib/api-client";
import { authService } from "@/services/auth-service";

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const initialToken = searchParams.get("token") ?? "";

  const [token, setToken] = React.useState(initialToken);
  const [resendEmail, setResendEmail] = React.useState("");
  const [statusMessage, setStatusMessage] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [verifying, setVerifying] = React.useState(Boolean(initialToken));
  const [resending, setResending] = React.useState(false);

  const handleVerify = React.useCallback(async (rawToken: string) => {
    setError(null);
    setStatusMessage(null);
    if (!rawToken.trim()) {
      setError("Verification token is required.");
      return;
    }
    setVerifying(true);
    try {
      const res = await authService.verifyEmail(rawToken.trim());
      setStatusMessage(res.message);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Verification failed or token expired.",
      );
    } finally {
      setVerifying(false);
    }
  }, []);

  React.useEffect(() => {
    if (!initialToken) return;
    let cancelled = false;
    authService
      .verifyEmail(initialToken.trim())
      .then((res) => {
        if (!cancelled) setStatusMessage(res.message);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiClientError
              ? err.message
              : "Verification failed or token expired.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setVerifying(false);
      });
    return () => {
      cancelled = true;
    };
  }, [initialToken]);

  const handleResend = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setStatusMessage(null);
    if (!resendEmail.trim()) {
      setError("Enter your email to resend verification.");
      return;
    }
    setResending(true);
    try {
      const res = await authService.resendVerification(resendEmail.trim());
      setStatusMessage(res.message);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to resend verification email.",
      );
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {error ? (
        <div
          role="alert"
          className="rounded-[var(--radius-sm)] border border-expense/30 bg-expense-bg px-3.5 py-2.5 text-small text-expense"
        >
          {error}
        </div>
      ) : null}

      {statusMessage ? (
        <div
          role="status"
          className="rounded-[var(--radius-sm)] border border-income/30 bg-income-bg px-3.5 py-2.5 text-small text-income"
        >
          {statusMessage}
        </div>
      ) : null}

      <div className="flex flex-col gap-3">
        <Input
          label="Verification token"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          placeholder="Paste verification token"
        />
        <Button
          onClick={() => void handleVerify(token)}
          isLoading={verifying}
          className="w-full"
        >
          Verify email
        </Button>
      </div>

      <Divider label="Need a new link?" />

      <form onSubmit={handleResend} className="flex flex-col gap-3" noValidate>
        <Input
          label="Email address"
          type="email"
          value={resendEmail}
          onChange={(e) => setResendEmail(e.target.value)}
          placeholder="you@example.com"
        />
        <Button
          type="submit"
          variant="secondary"
          isLoading={resending}
          className="w-full"
        >
          Resend verification email
        </Button>
      </form>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <AuthCardShell
      title="Verify your email"
      subtitle="Confirm your email address to secure your account"
      footer={
        <Link
          href="/login"
          className="font-medium text-accent-primary hover:underline"
        >
          Proceed to sign in
        </Link>
      }
    >
      <React.Suspense
        fallback={<LoadingIndicator label="Verifying token..." />}
      >
        <VerifyEmailContent />
      </React.Suspense>
    </AuthCardShell>
  );
}
