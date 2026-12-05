"use client";

import * as React from "react";
import { ShieldCheck, MailCheck, AlertTriangle } from "lucide-react";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/ui/password-input";
import { useAuth } from "@/hooks/use-auth";
import { useToast } from "@/hooks/use-toast";
import { ApiClientError } from "@/lib/api-client";
import { authService } from "@/services/auth-service";
import { useRouter } from "next/navigation";

export default function ProfilePage() {
  const { user, setUser, refreshUser } = useAuth();
  const { pushToast } = useToast();
  const router = useRouter();

  const [fullNameOverride, setFullNameOverride] = React.useState<string | null>(
    null,
  );
  const fullName = fullNameOverride ?? user?.full_name ?? "";
  const [savingProfile, setSavingProfile] = React.useState(false);

  const [currentPassword, setCurrentPassword] = React.useState("");
  const [newPassword, setNewPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [passwordError, setPasswordError] = React.useState<string | null>(null);
  const [savingPassword, setSavingPassword] = React.useState(false);

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fullName.trim()) return;
    setSavingProfile(true);
    try {
      const res = await authService.updateMe({ full_name: fullName.trim() });
      setUser(res.user);
      pushToast({
        title: "Profile updated",
        description: "Your account details have been saved.",
        variant: "success",
      });
    } catch (err) {
      pushToast({
        title: "Update failed",
        description:
          err instanceof ApiClientError ? err.message : "Could not update profile.",
        variant: "error",
      });
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setPasswordError(null);
    if (newPassword !== confirmPassword) {
      setPasswordError("New passwords do not match.");
      return;
    }

    setSavingPassword(true);
    try {
      await authService.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      await refreshUser();
      pushToast({
        title: "Password changed",
        description: "All sessions were revoked. Please sign in again.",
        variant: "success",
      });
      router.push("/login");
    } catch (err) {
      setPasswordError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to change password.",
      );
    } finally {
      setSavingPassword(false);
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Profile"
              description="Manage your personal identity and password security"
              badge={
                user ? (
                  <Badge variant="accent">
                    <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>{user.role}</span>
                  </Badge>
                ) : null
              }
            />

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <section className="rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-6 shadow-[var(--shadow-xs)]">
                <h2 className="text-h3 text-text-primary">Account Details</h2>
                <p className="mt-1 text-small text-text-secondary">
                  Update your display name. Email and role are protected.
                </p>

                <div className="mt-4 flex flex-wrap items-center gap-2">
                  {user?.email_verified ? (
                    <Badge variant="income">
                      <MailCheck className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Email verified</span>
                    </Badge>
                  ) : (
                    <Badge variant="warning">
                      <AlertTriangle
                        className="h-3.5 w-3.5"
                        aria-hidden="true"
                      />
                      <span>Email unverified</span>
                    </Badge>
                  )}
                </div>

                <form
                  onSubmit={handleProfileSave}
                  className="mt-5 flex flex-col gap-4"
                >
                  <Input
                    label="Full name"
                    value={fullName}
                    onChange={(e) => setFullNameOverride(e.target.value)}
                    required
                  />
                  <Input
                    label="Email address"
                    value={user?.email ?? ""}
                    disabled
                    helperText="Email address cannot be changed directly."
                  />
                  <div className="flex justify-end">
                    <Button type="submit" isLoading={savingProfile}>
                      Save changes
                    </Button>
                  </div>
                </form>
              </section>

              <section className="rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-6 shadow-[var(--shadow-xs)]">
                <h2 className="text-h3 text-text-primary">Change Password</h2>
                <p className="mt-1 text-small text-text-secondary">
                  Changing your password revokes all active sessions across
                  devices.
                </p>

                <form
                  onSubmit={handlePasswordChange}
                  className="mt-5 flex flex-col gap-4"
                >
                  {passwordError ? (
                    <div
                      role="alert"
                      className="rounded-[var(--radius-sm)] border border-expense/30 bg-expense-bg px-3.5 py-2.5 text-small text-expense"
                    >
                      {passwordError}
                    </div>
                  ) : null}

                  <PasswordInput
                    label="Current password"
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    required
                  />
                  <PasswordInput
                    label="New password"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    helperText="At least 10 characters with uppercase, lowercase, digit, and symbol."
                    required
                  />
                  <PasswordInput
                    label="Confirm new password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    required
                  />
                  <div className="flex justify-end">
                    <Button type="submit" isLoading={savingPassword}>
                      Update password
                    </Button>
                  </div>
                </form>
              </section>
            </div>
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
