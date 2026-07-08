import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router";

import * as authApi from "../../api/auth";
import type { User } from "../../api/types";
import { renderWithProviders } from "../../test/utils";
import { RedirectIfAuthed, RequireAuth } from "../guards";
import { saveTokens } from "../tokens";

vi.mock("../../api/auth", () => ({
  login: vi.fn(),
  register: vi.fn(),
  logout: vi.fn(),
  fetchMe: vi.fn(),
}));

const mockedFetchMe = vi.mocked(authApi.fetchMe);

const USER: User = {
  id: 1,
  email: "student@example.com",
  full_name: "Demo Student",
  date_joined: "2026-07-08T00:00:00Z",
};

test("RequireAuth redirects to /login when no session exists", async () => {
  renderWithProviders(
    <Routes>
      <Route
        path="/secret"
        element={
          <RequireAuth>
            <div>secret-content</div>
          </RequireAuth>
        }
      />
      <Route path="/login" element={<div>login-page</div>} />
    </Routes>,
    { route: "/secret" },
  );

  expect(await screen.findByText("login-page")).toBeInTheDocument();
  expect(screen.queryByText("secret-content")).not.toBeInTheDocument();
});

test("RequireAuth renders children once the session is restored", async () => {
  saveTokens({ access: "a", refresh: "r" });
  mockedFetchMe.mockResolvedValueOnce(USER);

  renderWithProviders(
    <Routes>
      <Route
        path="/secret"
        element={
          <RequireAuth>
            <div>secret-content</div>
          </RequireAuth>
        }
      />
      <Route path="/login" element={<div>login-page</div>} />
    </Routes>,
    { route: "/secret" },
  );

  expect(await screen.findByText("secret-content")).toBeInTheDocument();
});

test("RedirectIfAuthed sends an authenticated user to the dashboard", async () => {
  saveTokens({ access: "a", refresh: "r" });
  mockedFetchMe.mockResolvedValueOnce(USER);

  renderWithProviders(
    <Routes>
      <Route
        path="/login"
        element={
          <RedirectIfAuthed>
            <div>login-page</div>
          </RedirectIfAuthed>
        }
      />
      <Route path="/dashboard" element={<div>dashboard-home</div>} />
    </Routes>,
    { route: "/login" },
  );

  expect(await screen.findByText("dashboard-home")).toBeInTheDocument();
});
