export type UserRole = "OWNER" | "ADMIN" | "USER";

export interface UserPublic {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  email_verified: boolean;
  preferred_locale?: "en" | "gu";
  created_at: string;
}

export interface SessionPublic {
  id: string;
  user_agent: string | null;
  ip_address: string | null;
  created_at: string;
  last_used_at: string;
  expires_at: string;
  is_current: boolean;
}

export interface ApiErrorDetail {
  loc?: (string | number)[];
  message: string;
  type?: string;
}

export interface ApiError {
  code: string;
  message: string;
  details: ApiErrorDetail[];
}

export interface ApiEnvelope<T> {
  success: boolean;
  data: T | null;
  meta: {
    request_id?: string | null;
  };
  error: ApiError | null;
}
