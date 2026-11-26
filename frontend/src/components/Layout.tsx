import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { apiGet } from "../lib/api";
import { assetIcon } from "../lib/assets";
import { useAuth } from "../lib/auth";
import { Icon } from "./Icon";
import type { Notice } from "../types";

interface NavItem {
  to: string;
  label: string;
  end?: boolean;
  adminOnly?: boolean;
  icon: string;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Dashboard", end: true, icon: assetIcon("icon-analytics-growth") },
  { to: "/businesses", label: "Businesses", icon: assetIcon("icon-building") },
  { to: "/transactions", label: "Transactions", icon: assetIcon("icon-document") },
  { to: "/review-queue", label: "Review Queue", icon: assetIcon("icon-checklist") },
  { to: "/flags", label: "Flags", icon: assetIcon("icon-warning") },
  { to: "/data-quality", label: "Data Quality", icon: assetIcon("icon-shield-check") },
  { to: "/reports", label: "Reports", icon: assetIcon("icon-report-chart") },
  { to: "/datasets", label: "Dataset", icon: assetIcon("icon-database") },
  { to: "/audit-log", label: "Audit Log", adminOnly: true, icon: assetIcon("icon-clock-history") },
  { to: "/users", label: "Users", adminOnly: true, icon: assetIcon("icon-users") },
];

const navLinkClass = ({ isActive }: { isActive: boolean }) =>
  [
    "inline-flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors",
    "focus-visible:outline-none",
    "focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2",
    isActive ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
  ].join(" ");

/** Keep nav icons legible against both the active (filled) and idle nav backgrounds. */
const navIconClass = (isActive: boolean) =>
  `h-4 w-4 ${isActive ? "brightness-0 invert" : "brightness-0 opacity-50"}`;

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
            <img
              src="/assets/logo/ushurulens-logo-mark.png"
              alt=""
              aria-hidden="true"
              className="h-8 w-8 shrink-0 object-contain"
            />
            UshuruLens
          </NavLink>

          <nav aria-label="Primary" className="ml-4 hidden items-center gap-1 lg:flex">
            {items.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end} className={navLinkClass}>
                {({ isActive }) => (
                  <>
                    <Icon src={item.icon} className={navIconClass(isActive)} />
                    {item.label}
                  </>
                )}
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
                  {({ isActive }) => (
                    <>
                      <Icon src={item.icon} className={navIconClass(isActive)} />
                      {item.label}
                    </>
                  )}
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
