/**
 * The single axios instance every API call goes through.
 *
 * Responsibilities:
 *  - attach the JWT access token,
 *  - transparently refresh once on 401 (single-flight: concurrent 401s share
 *    one refresh request), then retry the original request,
 *  - normalize every failure into ApiError mirroring the backend envelope,
 *    so UI code never touches axios internals.
 */
import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";

import { clearTokens, getAccessToken, getRefreshToken, saveTokens } from "../auth/tokens";
import type { AuthTokens, ErrorEnvelope } from "./types";

export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

/** Fired on window when a session cannot be restored (refresh failed). */
export const SESSION_EXPIRED_EVENT = "auth:session-expired";

export class ApiError extends Error {
  readonly code: string;
  readonly details: Record<string, unknown>;
  readonly status: number | null;

  constructor(envelope: ErrorEnvelope, status: number | null) {
    super(envelope.message);
    this.name = "ApiError";
    this.code = envelope.code;
    this.details = envelope.details;
    this.status = status;
  }

  /** First message for a field error ({email: ["taken"]}) or null. */
  fieldError(field: string): string | null {
    const value = this.details[field];
    if (Array.isArray(value) && value.length > 0) return String(value[0]);
    if (typeof value === "string") return value;
    return null;
  }
}

export const api = axios.create({ baseURL: API_BASE_URL, timeout: 15000 });

// Endpoints that neither carry an Authorization header nor trigger a refresh.
const AUTH_FREE_PATHS = ["/auth/login/", "/auth/register/", "/auth/refresh/"];

function isAuthFree(url: string | undefined): boolean {
  return Boolean(url && AUTH_FREE_PATHS.some((path) => url.includes(path)));
}

api.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token && !isAuthFree(config.url)) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let refreshInFlight: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;
  try {
    // Raw axios on purpose: the refresh call must not recurse into these interceptors.
    const { data } = await axios.post<AuthTokens>(`${API_BASE_URL}/auth/refresh/`, { refresh });
    // Rotation: the backend returns a new refresh token and blacklists the old one.
    saveTokens({ access: data.access, refresh: data.refresh ?? refresh });
    return data.access;
  } catch {
    clearTokens();
    return null;
  }
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError<ErrorEnvelope>) => {
    const config = error.config as
      (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined;

    if (error.response?.status === 401 && config && !config._retried && !isAuthFree(config.url)) {
      refreshInFlight ??= refreshAccessToken().finally(() => {
        refreshInFlight = null;
      });
      const newAccess = await refreshInFlight;
      if (newAccess) {
        config._retried = true;
        config.headers.Authorization = `Bearer ${newAccess}`;
        return api(config);
      }
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    }
    throw toApiError(error);
  },
);

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (axios.isAxiosError(error)) {
    const envelope = error.response?.data as Partial<ErrorEnvelope> | undefined;
    if (envelope && typeof envelope.code === "string" && typeof envelope.message === "string") {
      return new ApiError(
        { code: envelope.code, message: envelope.message, details: envelope.details ?? {} },
        error.response?.status ?? null,
      );
    }
    if (error.response) {
      return new ApiError(
        {
          code: "http_error",
          message: `Request failed with status ${error.response.status}.`,
          details: {},
        },
        error.response.status,
      );
    }
    return new ApiError(
      {
        code: "network_error",
        message: "Could not reach the server. Check your connection and try again.",
        details: {},
      },
      null,
    );
  }
  return new ApiError(
    { code: "unknown_error", message: "Something went wrong.", details: {} },
    null,
  );
}
