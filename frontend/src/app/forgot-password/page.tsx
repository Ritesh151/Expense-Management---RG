"use client";

import * as React from "react";
import Link from "next/link";
import { AuthCardShell } from "@/components/features/auth/auth-card-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiClientError } from "@/lib/api-client";
import { authService } from "@/services/auth-service";

export default function ForgotPasswordPage() {
  const [email, setEmail] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [submittedMessage, setSubmittedMessage] = React.useState<string | null>(
    null,
  );
  const [submitting, setSubmitting] = React.useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmittedMessage(null);

    if (!email.trim()) {
      setError("Please enter your email address.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await authService.forgotPassword(email.trim());
      setSubmittedMessage(res.message);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to process password reset request.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthCardShell
      title="Reset password"
      subtitle="Enter your email to receive a single-use reset link"
      footer={
        <Link
          href="/login"
          className="font-medium text-accent-primary hover:underline"
        >
          Back to sign in
        </Link>
      }
    >
      <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
        {error ? (
          <div
            role="alert"
            className="rounded-[var(--radius-sm)] border border-expense/30 bg-expense-bg px-3.5 py-2.5 text-small text-expense"
          >
            {error}
          </div>
        ) : null}

        {submittedMessage ? (
          <div
            role="status"
            className="rounded-[var(--radius-sm)] border border-income/30 bg-income-bg px-3.5 py-2.5 text-small text-income"
          >
            {submittedMessage}
          </div>
        ) : null}

        <Input
          label="Email"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <Button type="submit" isLoading={submitting} className="w-full">
          Send reset link
        </Button>
      </form>
    </AuthCardShell>
  );
}
