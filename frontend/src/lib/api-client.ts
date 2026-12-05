import { publicEnv } from "@/lib/env";
import type { ApiEnvelope } from "@/types/auth";

export class ApiClientError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(message: string, code: string, status: number) {
    super(message);
    this.name = "ApiClientError";
    this.code = code;
    this.status = status;
  }
}

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const prefix = `${name}=`;
  const parts = document.cookie.split(";");
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return null;
}

let refreshPromise: Promise<boolean> | null = null;

async function attemptTokenRefresh(): Promise<boolean> {
  if (refreshPromise) {
    return refreshPromise;
  }

  refreshPromise = (async () => {
    try {
      const csrf = getCookie("csrf_token");
      const res = await fetch(`${publicEnv.apiBaseUrl}/api/v1/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: csrf ? { "X-CSRF-Token": csrf } : {},
      });
      return res.ok;
    } catch {
      return false;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  skipRefresh?: boolean;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { body, headers, method = "GET", skipRefresh = false, ...rest } = options;
  const upperMethod = method.toUpperCase();
  const isMutation = !["GET", "HEAD", "OPTIONS"].includes(upperMethod);

  const mergedHeaders = new Headers(headers);
  if (body !== undefined && !mergedHeaders.has("Content-Type")) {
    mergedHeaders.set("Content-Type", "application/json");
  }
  if (isMutation) {
    const csrf = getCookie("csrf_token");
    if (csrf) {
      mergedHeaders.set("X-CSRF-Token", csrf);
    }
  }

  const execute = () =>
    fetch(`${publicEnv.apiBaseUrl}${path}`, {
      ...rest,
      method: upperMethod,
      credentials: "include",
      headers: mergedHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });

  let response = await execute();

  if (
    response.status === 401 &&
    !skipRefresh &&
    !path.startsWith("/api/v1/auth/login") &&
    !path.startsWith("/api/v1/auth/refresh")
  ) {
    const refreshed = await attemptTokenRefresh();
    if (refreshed) {
      const updatedCsrf = getCookie("csrf_token");
      if (isMutation && updatedCsrf) {
        mergedHeaders.set("X-CSRF-Token", updatedCsrf);
      }
      response = await execute();
    }
  }

  let payload: ApiEnvelope<T> | null = null;
  try {
    payload = (await response.json()) as ApiEnvelope<T>;
  } catch {
    payload = null;
  }

  if (!response.ok || !payload?.success || payload.data === null) {
    const message =
      payload?.error?.message ?? `Request failed with status ${response.status}`;
    const code = payload?.error?.code ?? "REQUEST_FAILED";
    throw new ApiClientError(message, code, response.status);
  }

  return payload.data;
}
