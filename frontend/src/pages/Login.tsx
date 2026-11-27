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
    <div className="relative isolate flex min-h-screen flex-col bg-slate-950">
      <div aria-hidden="true" className="fixed inset-0 z-0">
        <img
          src="/assets/graphics/bg.jpg"
          alt=""
          className="h-full w-full object-cover object-center"
        />
        <div className="absolute inset-0 bg-slate-950/70" />
      </div>
      <div className="relative z-10 bg-slate-950/75 text-slate-200 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-1.5">
          <p className="flex items-center gap-2 text-[11px] font-medium uppercase tracking-[0.14em]">
            <span aria-hidden="true" className="inline-block h-1.5 w-1.5 rounded-full bg-gold-400" />
            Demonstration environment
            <span aria-hidden="true" className="text-slate-600">
              |
            </span>
            <span className="text-gold-300">Synthetic data — not operational</span>
          </p>
          <p className="hidden text-[11px] uppercase tracking-[0.14em] text-slate-400 sm:block">
            Revenue Compliance Analytics Platform · v0.1.0
          </p>
        </div>
      </div>
      <div
        aria-hidden="true"
        className="relative z-10 h-0.5 bg-gradient-to-r from-brand-800 via-brand-600 to-gold-400"
      />

      <div className="relative z-10 flex flex-1 items-center justify-center px-4 py-10">
        <div className="grid w-full max-w-4xl items-center gap-10 lg:grid-cols-2">
          <div className="hidden min-w-0 flex-col gap-5 lg:flex">
            <header>
              <p className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-slate-950/55 px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-white">
                <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-gold-400" />
                A clear, accountable workflow
              </p>
              <h2 className="mt-2 font-serif text-3xl font-semibold leading-tight text-white">
                From records to
                <br />
                documented review.
              </h2>
              <p className="mt-2 max-w-sm text-sm leading-6 text-slate-100">
                Explore how revenue data can be checked, unusual patterns explained and follow-up
                recorded in one workspace.
              </p>
            </header>

            <section
              aria-label="Illustrative analysis workflow"
              className="relative overflow-hidden rounded-xl border border-white/25 bg-slate-950/55 p-5 backdrop-blur-sm"
            >
              <div
                aria-hidden="true"
                className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-brand-500 via-brand-300 to-gold-400"
              />
              <div className="flex items-center justify-between gap-3">
                <p className="text-xs font-semibold uppercase tracking-[0.12em] text-white">
                  Analysis workflow
                </p>
                <span className="rounded-full border border-white/25 bg-white/10 px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-slate-100">
                  Illustrative
                </span>
              </div>

              <ol className="mt-5 space-y-4">
                <li className="relative flex gap-3">
                  <span
                    aria-hidden="true"
                    className="relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white bg-white text-xs font-bold text-brand-900"
                  >
                    01
                  </span>
                  <div className="pt-0.5">
                    <h3 className="text-sm font-semibold text-white">Validate source data</h3>
                    <p className="mt-0.5 text-xs leading-5 text-slate-200">
                      Check records and surface data-quality issues.
                    </p>
                  </div>
                  <span
                    aria-hidden="true"
                    className="absolute left-[15px] top-8 h-8 border-l border-white/35"
                  />
                </li>
                <li className="relative flex gap-3">
                  <span
                    aria-hidden="true"
                    className="relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white bg-white text-xs font-bold text-brand-900"
                  >
                    02
                  </span>
                  <div className="pt-0.5">
                    <h3 className="text-sm font-semibold text-white">Review explainable flags</h3>
                    <p className="mt-0.5 text-xs leading-5 text-slate-200">
                      See which rule surfaced an indicator and why.
                    </p>
                  </div>
                  <span
                    aria-hidden="true"
                    className="absolute left-[15px] top-8 h-8 border-l border-white/35"
                  />
                </li>
                <li className="flex gap-3">
<span
                    aria-hidden="true"
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white bg-white text-xs font-bold text-brand-900"
                  >
                    03
                  </span>
                  <div className="pt-0.5">
                    <h3 className="text-sm font-semibold text-white">Record the outcome</h3>
                    <p className="mt-0.5 text-xs leading-5 text-slate-200">
                      Keep review notes and decisions in an audit trail.
                    </p>
                  </div>
                </li>
              </ol>
            </section>
            <p className="inline-flex w-fit items-center gap-2 rounded-full border border-white/20 bg-slate-950/60 px-3 py-1 text-[10px] font-medium tracking-wide text-white/95">
              <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-gold-400" />
              Nairobi · contextual photo
            </p>
          </div>

          <div className="mx-auto w-full min-w-0 max-w-md">
            <div className="card overflow-hidden">
              <div className="border-b border-slate-200 bg-white px-5 py-4">
                <div className="flex items-center gap-4">
                  <img
                    src="/assets/logo/ushurulens-logo-full.png"
                    alt="UshuruLens"
                    className="h-10 w-auto shrink-0"
                  />
                  <div className="min-w-0 border-l border-slate-200 pl-4">
                    <p className="text-xs font-semibold uppercase tracking-[0.08em] text-brand-800">
                      Revenue Compliance Analytics
                    </p>
                    <p className="mt-1 text-xs text-slate-500">Demonstration access</p>
                  </div>
                </div>
              </div>
              <div className="border-b border-slate-200 bg-slate-50 px-5 py-3">
                <h1 className="text-base font-semibold text-slate-800">Sign in to continue</h1>
                <p className="text-xs text-slate-500">Authorised demonstration accounts only.</p>
              </div>
              <div className="card-pad">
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
            </div>

            <p className="mt-4 text-center text-xs text-white/90">
              Not affiliated with the Kenya Revenue Authority (KRA) or any government system.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
