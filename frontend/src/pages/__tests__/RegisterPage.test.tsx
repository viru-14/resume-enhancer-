import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";

import * as authApi from "../../api/auth";
import { renderWithProviders } from "../../test/utils";
import { RegisterPage } from "../RegisterPage";

vi.mock("../../api/auth", () => ({
  login: vi.fn(),
  register: vi.fn(),
  logout: vi.fn(),
  fetchMe: vi.fn(),
}));

const mockedRegister = vi.mocked(authApi.register);

function renderRegister() {
  return renderWithProviders(
    <Routes>
      <Route path="/register" element={<RegisterPage />} />
    </Routes>,
    { route: "/register" },
  );
}

test("mismatched passwords are caught client-side", async () => {
  renderRegister();

  await userEvent.type(screen.getByLabelText("Full name"), "Demo Student");
  await userEvent.type(screen.getByLabelText("Email"), "student@example.com");
  await userEvent.type(screen.getByLabelText("Password"), "Str0ng-Pass-2026");
  await userEvent.type(screen.getByLabelText("Confirm password"), "different-pass");
  await userEvent.click(screen.getByRole("button", { name: "Create account" }));

  expect(await screen.findByText("Passwords do not match.")).toBeInTheDocument();
  expect(mockedRegister).not.toHaveBeenCalled();
});
