import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { LoginResponse, User } from "../types";

const mocks = vi.hoisted(() => ({
  getToken: vi.fn(),
  setToken: vi.fn(),
  clearToken: vi.fn(),
  apiGet: vi.fn(),
  apiPost: vi.fn(),
}));

vi.mock("./api", () => ({
  TOKEN_KEY: "ushurulens.token",
  UNAUTHORIZED_EVENT: "ushurulens:unauthorized",
  getToken: mocks.getToken,
  setToken: mocks.setToken,
  clearToken: mocks.clearToken,
  apiGet: mocks.apiGet,
  apiPost: mocks.apiPost,
}));

import { AuthProvider, RequireAuth, useAuth } from "./auth";

const ANALYST: User = { id: 2, username: "analyst", full_name: "Analyst Demo", role: "analyst" };
const ADMIN: User = { id: 1, username: "admin", full_name: "Admin Demo", role: "admin" };

function renderGuarded(initialPath = "/") {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<div>Login page</div>} />
          <Route
            path="/"
            element={
              <RequireAuth>
                <div>Protected content</div>
              </RequireAuth>
            }
          />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

afterEach(() => {
  vi.clearAllMocks();
});

describe("RequireAuth", () => {
  it("redirects unauthenticated visitors to the login page", async () => {
    mocks.getToken.mockReturnValue(null);

    renderGuarded();

    expect(await screen.findByText("Login page")).toBeInTheDocument();
    expect(screen.queryByText("Protected content")).not.toBeInTheDocument();
  });

  it("shows a loading indicator while the session is being restored", () => {
    mocks.getToken.mockReturnValue("valid-token");
    mocks.apiGet.mockReturnValue(new Promise(() => {})); // never resolves

    renderGuarded();

    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(screen.queryByText("Protected content")).not.toBeInTheDocument();
  });

  it("renders the protected route once the session is restored", async () => {
    mocks.getToken.mockReturnValue("valid-token");
    mocks.apiGet.mockResolvedValue(ANALYST);

    renderGuarded();

    expect(await screen.findByText("Protected content")).toBeInTheDocument();
    expect(mocks.apiGet).toHaveBeenCalledWith("/auth/me");
  });

  it("clears the session and redirects when /auth/me rejects", async () => {
    mocks.getToken.mockReturnValue("stale-token");
    mocks.apiGet.mockRejectedValue(new Error("unauthorized"));

    renderGuarded();

    expect(await screen.findByText("Login page")).toBeInTheDocument();
    expect(mocks.clearToken).toHaveBeenCalled();
  });
});

describe("useAuth", () => {
  function Probe() {
    const { user, isAdmin, status } = useAuth();
    return (
      <div>
        <span data-testid="status">{status}</span>
        <span data-testid="is-admin">{String(isAdmin)}</span>
        <span data-testid="username">{user?.username ?? "none"}</span>
      </div>
    );
  }

  it("exposes the authenticated user and derives isAdmin from the role", async () => {
    mocks.getToken.mockReturnValue("valid-token");
    mocks.apiGet.mockResolvedValue(ADMIN);

    render(
      <MemoryRouter>
        <AuthProvider>
          <Probe />
        </AuthProvider>
      </MemoryRouter>,
    );

    await waitFor(() => expect(screen.getByTestId("status")).toHaveTextContent("authenticated"));
    expect(screen.getByTestId("is-admin")).toHaveTextContent("true");
    expect(screen.getByTestId("username")).toHaveTextContent("admin");
  });

  it("treats an analyst as non-admin", async () => {
    mocks.getToken.mockReturnValue("valid-token");
    mocks.apiGet.mockResolvedValue(ANALYST);

    render(
      <MemoryRouter>
        <AuthProvider>
          <Probe />
        </AuthProvider>
      </MemoryRouter>,
    );

    await waitFor(() => expect(screen.getByTestId("status")).toHaveTextContent("authenticated"));
    expect(screen.getByTestId("is-admin")).toHaveTextContent("false");
  });
});

describe("login", () => {
  function LoginProbe() {
    const { login, user } = useAuth();
    return (
      <button type="button" onClick={() => void login("analyst", "pw")}>
        {user ? `signed in as ${user.username}` : "sign in"}
      </button>
    );
  }

  it("stores the returned token and user after a successful login", async () => {
    mocks.getToken.mockReturnValue(null);
    const response: LoginResponse = {
      access_token: "new-token",
      token_type: "bearer",
      expires_in: 3600,
      user: ANALYST,
    };
    mocks.apiPost.mockResolvedValue(response);

    render(
      <MemoryRouter>
        <AuthProvider>
          <LoginProbe />
        </AuthProvider>
      </MemoryRouter>,
    );

    const user = userEvent.setup();
    const button = await screen.findByRole("button");
    await user.click(button);

    expect(await screen.findByText("signed in as analyst")).toBeInTheDocument();
    expect(mocks.setToken).toHaveBeenCalledWith("new-token");
    expect(mocks.apiPost).toHaveBeenCalledWith("/auth/login", {
      username: "analyst",
      password: "pw",
    });
  });
});
