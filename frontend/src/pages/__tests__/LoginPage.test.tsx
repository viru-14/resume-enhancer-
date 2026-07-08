import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";

import * as authApi from "../../api/auth";
import { ApiError } from "../../api/client";
import type { AuthResponse } from "../../api/types";
import { renderWithProviders } from "../../test/utils";
import { LoginPage } from "../LoginPage";

vi.mock("../../api/auth", () => ({
  login: vi.fn(),
  register: vi.fn(),
  logout: vi.fn(),
  fetchMe: vi.fn(),
}));

const mockedLogin = vi.mocked(authApi.login);

const AUTH_RESPONSE: AuthResponse = {
  user: {
    id: 1,
    email: "student@example.com",
    full_name: "Demo Student",
    date_joined: "2026-07-08T00:00:00Z",
  },
  tokens: { access: "access-token", refresh: "refresh-token" },
};

function renderLogin() {
  return renderWithProviders(
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/dashboard" element={<div>dashboard-home</div>} />
    </Routes>,
    { route: "/login" },
  );
}

test("renders the sign-in form", () => {
  renderLogin();

  expect(screen.getByLabelText("Email")).toBeInTheDocument();
  expect(screen.getByLabelText("Password")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
});

test("successful login navigates to the dashboard", async () => {
  mockedLogin.mockResolvedValueOnce(AUTH_RESPONSE);
  renderLogin();

  await userEvent.type(screen.getByLabelText("Email"), "student@example.com");
  await userEvent.type(screen.getByLabelText("Password"), "NxtWave#Dev2026");
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

  expect(await screen.findByText("dashboard-home")).toBeInTheDocument();
  expect(mockedLogin).toHaveBeenCalledWith({
    email: "student@example.com",
    password: "NxtWave#Dev2026",
  });
});

test("shows the backend envelope message on failure", async () => {
  mockedLogin.mockRejectedValueOnce(
    new ApiError(
      {
        code: "no_active_account",
        message: "No active account found with the given credentials",
        details: {},
      },
      401,
    ),
  );
  renderLogin();

  await userEvent.type(screen.getByLabelText("Email"), "student@example.com");
  await userEvent.type(screen.getByLabelText("Password"), "wrong-password");
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

  expect(
    await screen.findByText("No active account found with the given credentials"),
  ).toBeInTheDocument();
});
