import { clearTokens, getRefreshToken, saveTokens } from "../auth/tokens";
import { api } from "./client";
import type { AuthResponse, User } from "./types";

export interface LoginInput {
  email: string;
  password: string;
}

export interface RegisterInput {
  email: string;
  full_name: string;
  password: string;
}

export async function login(input: LoginInput): Promise<AuthResponse> {
  const { data } = await api.post<AuthResponse>("/auth/login/", input);
  saveTokens(data.tokens);
  return data;
}

export async function register(input: RegisterInput): Promise<AuthResponse> {
  const { data } = await api.post<AuthResponse>("/auth/register/", input);
  saveTokens(data.tokens);
  return data;
}

/** Blacklists the refresh token server-side; always clears local tokens. */
export async function logout(): Promise<void> {
  const refresh = getRefreshToken();
  try {
    if (refresh) await api.post("/auth/logout/", { refresh });
  } finally {
    clearTokens();
  }
}

export async function fetchMe(): Promise<User> {
  const { data } = await api.get<User>("/auth/me/");
  return data;
}
