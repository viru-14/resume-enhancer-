/**
 * JWT storage. v1 keeps tokens in localStorage for simplicity; the tradeoff
 * (XSS exposure) is accepted for now and revisited in the hardening milestone
 * (httpOnly cookie sessions are the upgrade path).
 */
import type { AuthTokens } from "../api/types";

const ACCESS_KEY = "re.auth.access";
const REFRESH_KEY = "re.auth.refresh";

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY);
}

export function saveTokens(tokens: AuthTokens): void {
  localStorage.setItem(ACCESS_KEY, tokens.access);
  localStorage.setItem(REFRESH_KEY, tokens.refresh);
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

/** A stored refresh token is what makes a session restorable. */
export function hasTokens(): boolean {
  return getRefreshToken() !== null;
}
