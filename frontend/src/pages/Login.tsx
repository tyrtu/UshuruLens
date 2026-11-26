import { useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";

interface LocationState {
  from?: string;
}

/** Fixed demo accounts (synthetic). Clicking one fills the form to avoid credential mix-ups. */
const DEMO_ACCOUNTS: ReadonlyArray<{ label: string; username: string; password: string }> = [
  { label: "Admin", username: "admin", password: "AdminDemo123!" },
  { label: "Analyst", username: "analyst", password: "AnalystDemo123!" },
];

export function LoginPage() {
  const { login, status } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as LocationState | null)?.from ?? "/";

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (status === "authenticated") {
    return null;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!username.trim() || !password) {
      setError("Enter your username and password.");
      return;
    }

    setSubmitting(true);
    try {
      await login(username.trim(), password);
      navigate(from, { replace: true });
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 429) {
        setError(
          "Too many sign-in attempts. Please wait a moment before trying again (rate limited).",
        );
      } else if (caught instanceof ApiError && caught.status === 401) {
        setError("Invalid username or password.");
      } else if (caught instanceof ApiError) {
        setError(caught.message);
      } else {
        setError("Unable to sign in. Please check your connection and try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 px-4 py-10">
      <div className="grid w-full max-w-4xl items-center gap-10 lg:grid-cols-2">
        <div className="hidden flex-col gap-4 lg:flex">
          <img
            src="/assets/graphics/dashboard-mockup.png"
            alt=""
            aria-hidden="true"
            className="w-full max-w-md object-contain"
          />
          <p className="max-w-sm text-sm text-slate-600">
            Explainable flags, structured review workflows and data-quality checks — all on
            synthetic data.
          </p>
          <img
            src="/assets/graphics/brand-color-dots.png"
            alt=""
            aria-hidden="true"
            className="h-6 w-auto opacity-90"
          />
        </div>

        <div className="mx-auto w-full max-w-md">
          <div className="mb-6 text-center">
            <h1>
              <img
                src="/assets/logo/ushurulens-logo-full.png"
                alt="UshuruLens"
                className="mx-auto block h-12 w-auto"
              />
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Revenue compliance analytics — educational prototype using synthetic data.
            </p>
          </div>

          <div className="card card-pad">
            <form className="space-y-4" onSubmit={handleSubmit} noValidate>
              <div>
                <label className="label" htmlFor="username">
                  Username
                </label>
                <input
                  id="username"
                  name="username"
                  className="input"
                  autoComplete="username"
                  value={username}
                  onChange={(event) => setUsername(event.target.value)}
                  aria-invalid={error ? true : undefined}
                />
              </div>

              <div>
                <label className="label" htmlFor="password">
                  Password
                </label>
                <input
                  id="password"
                  name="password"
                  type="password"
                  className="input"
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  aria-invalid={error ? true : undefined}
                />
              </div>

              {error ? (
                <p role="alert" className="field-error">
                  {error}
                </p>
              ) : null}

              <button type="submit" className="btn btn-primary w-full" disabled={submitting}>
                {submitting ? "Signing in…" : "Sign in"}
              </button>
            </form>

            <div className="mt-5 rounded-md border border-slate-200 bg-slate-50 px-3 py-3 text-xs text-slate-600">
              <p className="font-semibold text-slate-700">Demo accounts (synthetic)</p>
              <ul className="mt-1 space-y-0.5">
                {DEMO_ACCOUNTS.map((account) => (
                  <li key={account.username}>
                    <button
                      type="button"
                      className="text-left hover:text-brand-700 hover:underline"
                      onClick={() => {
                        setUsername(account.username);
                        setPassword(account.password);
                        setError(null);
                      }}
                    >
                      {account.label}: <code className="font-mono">{account.username}</code> /{" "}
                      <code className="font-mono">{account.password}</code>
                    </button>
                  </li>
                ))}
              </ul>
              <p className="mt-1 text-slate-500">Click an account to fill the form.</p>
            </div>
          </div>

          <p className="mt-4 text-center text-xs text-slate-500">
            Not affiliated with the Kenya Revenue Authority (KRA) or any government system.
          </p>
        </div>
      </div>
    </div>
  );
}
