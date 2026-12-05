import { apiRequest } from "@/lib/api-client";
import type { SessionPublic, UserPublic } from "@/types/auth";

export const authService = {
  register(payload: {
    full_name: string;
    email: string;
    password: string;
    confirm_password: string;
    terms_accepted: boolean;
  }) {
    return apiRequest<{ user: UserPublic; verification_email_sent: boolean }>(
      "/api/v1/auth/register",
      { method: "POST", body: payload, skipRefresh: true },
    );
  },

  login(payload: { email: string; password: string }) {
    return apiRequest<{ user: UserPublic }>("/api/v1/auth/login", {
      method: "POST",
      body: payload,
      skipRefresh: true,
    });
  },

  logout() {
    return apiRequest<{ message: string }>("/api/v1/auth/logout", {
      method: "POST",
    });
  },

  logoutAll() {
    return apiRequest<{ message: string; revoked_count: number }>(
      "/api/v1/auth/logout-all",
      { method: "POST" },
    );
  },

  verifyEmail(token: string) {
    return apiRequest<{ message: string }>("/api/v1/auth/verify-email", {
      method: "POST",
      body: { token },
      skipRefresh: true,
    });
  },

  resendVerification(email: string) {
    return apiRequest<{ message: string; email_sent: boolean }>(
      "/api/v1/auth/resend-verification",
      { method: "POST", body: { email }, skipRefresh: true },
    );
  },

  forgotPassword(email: string) {
    return apiRequest<{ message: string; email_sent: boolean }>(
      "/api/v1/auth/forgot-password",
      { method: "POST", body: { email }, skipRefresh: true },
    );
  },

  resetPassword(payload: {
    token: string;
    new_password: string;
    confirm_password: string;
  }) {
    return apiRequest<{ message: string }>("/api/v1/auth/reset-password", {
      method: "POST",
      body: payload,
      skipRefresh: true,
    });
  },

  changePassword(payload: {
    current_password: string;
    new_password: string;
    confirm_password: string;
  }) {
    return apiRequest<{ message: string }>("/api/v1/auth/change-password", {
      method: "POST",
      body: payload,
    });
  },

  getMe() {
    return apiRequest<{ user: UserPublic }>("/api/v1/users/me");
  },

  updateMe(payload: { full_name: string }) {
    return apiRequest<{ user: UserPublic }>("/api/v1/users/me", {
      method: "PATCH",
      body: payload,
    });
  },

  listSessions() {
    return apiRequest<{ sessions: SessionPublic[] }>("/api/v1/sessions");
  },

  revokeSession(sessionId: string) {
    return apiRequest<{ message: string }>(`/api/v1/sessions/${sessionId}`, {
      method: "DELETE",
    });
  },
};
