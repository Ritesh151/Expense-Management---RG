"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AuthCardShell } from "@/components/features/auth/auth-card-shell";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/ui/password-input";
import { useToast } from "@/hooks/use-toast";
import { ApiClientError } from "@/lib/api-client";
import { authService } from "@/services/auth-service";

export default function RegisterPage() {
  const router = useRouter();
  const { pushToast } = useToast();

  const [fullName, setFullName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [termsAccepted, setTermsAccepted] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!fullName.trim()) {
      setError("Full name is required.");
      return;
    }
    if (!email.trim()) {
      setError("Email address is required.");
      return;
    }
    if (password.length < 10) {
      setError("Password must be at least 10 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    if (!termsAccepted) {
      setError("Please accept the Terms of Service to continue.");
      return;
    }

    setSubmitting(true);
    try {
      const result = await authService.register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        confirm_password: confirmPassword,
        terms_accepted: termsAccepted,
      });

      pushToast({
        title: "Account created",
        description: result.verification_email_sent
          ? "Check your inbox to verify your email."
          : "Your account is created. You can now sign in.",
        variant: "success",
      });
      router.push("/login");
    } catch (err) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Unable to create account.";
      setError(message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthCardShell
      title="Create account"
      subtitle="Start managing your personal finances with clarity"
      footer={
        <>
          Already have an account?{" "}
          <Link
            href="/login"
            className="font-medium text-accent-primary hover:underline"
          >
            Sign in
          </Link>
        </>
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

        <Input
          label="Full name"
          type="text"
          autoComplete="name"
          placeholder="Alex Morgan"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          required
        />

        <Input
          label="Email"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <PasswordInput
          label="Password"
          autoComplete="new-password"
          placeholder="At least 10 characters"
          helperText="Include uppercase, lowercase, number, and special character."
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        <PasswordInput
          label="Confirm password"
          autoComplete="new-password"
          placeholder="Re-enter your password"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          required
        />

        <Checkbox
          checked={termsAccepted}
          onChange={(e) => setTermsAccepted(e.target.checked)}
          label="I accept the Terms of Service and Privacy Policy"
        />

        <Button type="submit" isLoading={submitting} className="mt-1 w-full">
          Create account
        </Button>
      </form>
    </AuthCardShell>
  );
}
