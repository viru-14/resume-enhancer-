export interface User {
  id: number;
  email: string;
  full_name: string;
  date_joined: string;
}

export interface AuthTokens {
  access: string;
  refresh: string;
}

/** Shape of /auth/login/ and /auth/register/ responses. */
export interface AuthResponse {
  user: User;
  tokens: AuthTokens;
}

/** The global API error envelope — every backend error has exactly this shape. */
export interface ErrorEnvelope {
  code: string;
  message: string;
  details: Record<string, unknown>;
}
