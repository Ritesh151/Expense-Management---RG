"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { AuthCardShell } from "@/components/features/auth/auth-card-shell";
import { LoadingIndicator } from "@/components/feedback/loading-indicator";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/ui/password-input";
import { useToast } from "@/hooks/use-toast";
import { ApiClientError } from "@/lib/api-client";
import { authService } from "@/services/auth-service";

function ResetPasswordForm() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { pushToast } = useToast();

  const [token, setToken] = React.useState(
    () => searchParams.get("token") ?? "",
  );
  const [newPassword, setNewPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!token.trim()) {
      setError("Reset token is required.");
      return;
    }
    if (newPassword.length < 10) {
      setError("Password must be at least 10 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await authService.resetPassword({
        token: token.trim(),
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      pushToast({
        title: "Password updated",
        description: "You can now sign in with your new password.",
        variant: "success",
      });
      router.push("/login");
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to reset password.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
      {error ? (
        <div
          role="alert"
          className="rounded-[var(--radius-sm)] border border-expense/30 bg-expense-bg px-3.5 py-2.5 text-small text-expense"
        >
          {error}
        </div>
      ) : null}

      <Input
        label="Reset token"
        type="text"
        placeholder="Paste your reset token"
        value={token}
        onChange={(e) => setToken(e.target.value)}
        required
      />

      <PasswordInput
        label="New password"
        autoComplete="new-password"
        placeholder="At least 10 characters"
        value={newPassword}
        onChange={(e) => setNewPassword(e.target.value)}
        required
      />

      <PasswordInput
        label="Confirm new password"
        autoComplete="new-password"
        placeholder="Re-enter your new password"
        value={confirmPassword}
        onChange={(e) => setConfirmPassword(e.target.value)}
        required
      />

      <Button type="submit" isLoading={submitting} className="w-full">
        Update password
      </Button>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <AuthCardShell
      title="Set new password"
      subtitle="Choose a strong password for your account"
      footer={
        <Link
          href="/login"
          className="font-medium text-accent-primary hover:underline"
        >
          Back to sign in
        </Link>
      }
    >
      <React.Suspense
        fallback={<LoadingIndicator label="Loading reset form..." />}
      >
        <ResetPasswordForm />
      </React.Suspense>
    </AuthCardShell>
  );
}
