import { createContext } from "react";

import type { LoginInput, RegisterInput } from "../api/auth";
import type { User } from "../api/types";

export interface AuthState {
  user: User | null;
  /** True while a stored session is being restored on first load. */
  isLoading: boolean;
  login: (input: LoginInput) => Promise<void>;
  register: (input: RegisterInput) => Promise<void>;
  logout: () => Promise<void>;
}

export const AuthContext = createContext<AuthState | null>(null);
