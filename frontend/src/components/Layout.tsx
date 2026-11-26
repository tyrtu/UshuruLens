import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { apiGet } from "../lib/api";
import { useAuth } from "../lib/auth";
import type { Notice } from "../types";

interface NavItem {
  to: string;
  label: string;
  end?: boolean;
  adminOnly?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/businesses", label: "Businesses" },
  { to: "/transactions", label: "Transactions" },
  { to: "/review-queue", label: "Review Queue" },
  { to: "/flags", label: "Flags" },
  { to: "/data-quality", label: "Data Quality" },
  { to: "/reports", label: "Reports" },
  { to: "/datasets", label: "Dataset" },
  { to: "/audit-log", label: "Audit Log", adminOnly: true },
  { to: "/users", label: "Users", adminOnly: true },
];

const navLinkClass = ({ isActive }: { isActive: boolean }) =>
  [
    "rounded-md px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none",
    "focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2",
    isActive ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
  ].join(" ");

function DisclaimerBanner({ notice }: { notice: Notice | undefined }) {
  return (
    <div
      role="note"
      className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-900 sm:text-sm"
    >
      <span className="font-semibold">Synthetic data only. </span>
      {notice?.disclaimer ??
        "Educational prototype using synthetic data. Flags are illustrative indicators, not evidence of wrongdoing."}
    </div>
  );
}

export function Layout() {
  const { user, logout, isAdmin } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  const noticeQuery = useQuery({
    queryKey: ["meta", "notice"],
    queryFn: () => apiGet<Notice>("/meta/notice"),
    staleTime: Infinity,
  });

  const items = NAV_ITEMS.filter((item) => !item.adminOnly || isAdmin);

  async function handleSignOut() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-3">
          <NavLink
            to="/"
            className="flex items-center gap-2 text-lg font-bold text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2"
          >
            <span aria-hidden="true" className="text-brand-600">
              ◆
            </span>
            UshuruLens
          </NavLink>

          <nav aria-label="Primary" className="ml-4 hidden items-center gap-1 lg:flex">
            {items.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end} className={navLinkClass}>
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="ml-auto flex items-center gap-3">
            {user ? (
              <div className="hidden text-right text-xs leading-tight sm:block">
                <p className="font-semibold text-slate-700">{user.full_name}</p>
                <p className="text-slate-500">
                  @{user.username} · {user.role}
                </p>
              </div>
            ) : null}
            <button type="button" className="btn btn-secondary" onClick={handleSignOut}>
              Sign out
            </button>
            <button
              type="button"
              className="btn btn-secondary lg:hidden"
              aria-expanded={menuOpen}
              aria-controls="mobile-nav"
              onClick={() => setMenuOpen((open) => !open)}
            >
              Menu
            </button>
          </div>
        </div>

        {menuOpen ? (
          <nav id="mobile-nav" aria-label="Primary mobile" className="border-t border-slate-200 bg-white px-4 py-2 lg:hidden">
            <div className="flex flex-col gap-1">
              {items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={navLinkClass}
                  onClick={() => setMenuOpen(false)}
                >
                  {item.label}
                </NavLink>
              ))}
            </div>
          </nav>
        ) : null}
      </header>

      <DisclaimerBanner notice={noticeQuery.data} />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white px-4 py-4 text-xs text-slate-500">
        <div className="mx-auto max-w-7xl space-y-1">
          <p>{noticeQuery.data?.non_affiliation}</p>
          <p>
            UshuruLens is an educational prototype. Synthetic data only — no real taxpayer or
            monetary data is used.
          </p>
        </div>
      </footer>
    </div>
  );
}
