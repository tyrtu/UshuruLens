import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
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

/** Footer navigation grouped by function; only routes available to every signed-in role. */
const FOOTER_GROUPS: ReadonlyArray<{ heading: string; links: { to: string; label: string }[] }> = [
  {
    heading: "Analysis",
    links: [
      { to: "/", label: "Dashboard" },
      { to: "/businesses", label: "Businesses" },
      { to: "/transactions", label: "Transactions" },
      { to: "/flags", label: "Flags" },
    ],
  },
  {
    heading: "Operations",
    links: [
      { to: "/review-queue", label: "Review Queue" },
      { to: "/data-quality", label: "Data Quality" },
      { to: "/reports", label: "Reports" },
      { to: "/datasets", label: "Dataset" },
    ],
  },
];

const navLinkClass = ({ isActive }: { isActive: boolean }) =>
  [
    "inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium transition-colors",
    "focus-visible:outline-none",
    "focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2",
    isActive
      ? "bg-brand-700 text-white shadow-sm"
      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
  ].join(" ");

/** Keep nav icons legible against both the active (filled) and idle nav backgrounds. */
const navIconClass = (isActive: boolean) =>
  `h-4 w-4 ${isActive ? "brightness-0 invert" : "brightness-0 opacity-50"}`;

/** Up-to-two-letter monogram for the account chip (falls back to "?" for blank names). */
function initialsFromName(name: string | null | undefined): string {
  const parts = (name ?? "").trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  const first = parts[0][0];
  const last = parts.length > 1 ? parts[parts.length - 1][0] : "";
  return (first + last).toUpperCase();
}

const DISCLAIMER_FALLBACK =
  "Educational prototype using synthetic data. Flags are illustrative indicators, not evidence of wrongdoing.";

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
  const notice = noticeQuery.data;

  async function handleSignOut() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-40 shadow-sm">
        {/* Classification strip: makes the environment and data provenance unambiguous. */}
        <div className="bg-slate-900 text-slate-200">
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

        <div className="border-b border-slate-200 bg-white/95 backdrop-blur supports-[backdrop-filter]:bg-white/85">
          <div className="mx-auto flex max-w-7xl items-center gap-3 px-4 py-3">
            <NavLink
              to="/"
              className="flex shrink-0 items-center gap-2.5 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2"
            >
              <img
                src="/assets/logo/ushurulens-logo-mark.png"
                alt=""
                aria-hidden="true"
                className="h-9 w-9 shrink-0 object-contain"
              />
              <span className="leading-tight">
                <span className="block text-lg font-bold tracking-tight text-slate-900">
                  UshuruLens
                </span>
                <span className="block text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                  Revenue Compliance Analytics
                </span>
              </span>
            </NavLink>

            <nav
              aria-label="Primary"
              className="no-scrollbar ml-2 hidden min-w-0 items-center gap-1 overflow-x-auto lg:flex"
            >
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

            <div className="ml-auto flex shrink-0 items-center gap-3">
              {user ? (
                <div className="hidden items-center gap-2 sm:flex">
                  <span
                    aria-hidden="true"
                    className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-gradient-to-br from-brand-700 to-brand-500 text-xs font-semibold text-white shadow-sm"
                  >
                    {initialsFromName(user.full_name)}
                  </span>
                  <div className="max-w-[11rem] text-right text-xs leading-tight">
                    <p className="truncate font-semibold text-slate-700" title={user.full_name}>
                      {user.full_name}
                    </p>
                    <p className="flex items-center justify-end gap-1 text-slate-500">
                      <span className="truncate">@{user.username}</span>
                      <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-slate-500">
                        {user.role}
                      </span>
                    </p>
                  </div>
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
        </div>

        {/* Official accent rule. */}
        <div aria-hidden="true" className="h-0.5 bg-gradient-to-r from-brand-800 via-brand-600 to-gold-400" />

        {menuOpen ? (
          <nav
            id="mobile-nav"
            aria-label="Primary mobile"
            className="border-b border-slate-200 bg-white px-4 py-2 lg:hidden"
          >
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

      <div role="note" className="border-b border-amber-200 bg-amber-50">
        <div className="mx-auto flex max-w-7xl items-start gap-2 px-4 py-2 text-xs text-amber-900 sm:text-sm">
          <span className="mt-0.5 shrink-0 rounded bg-amber-200 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-amber-900">
            Notice
          </span>
          <span>
            <span className="font-semibold">Synthetic data only. </span>
            {notice?.disclaimer ?? DISCLAIMER_FALLBACK}
          </span>
        </div>
      </div>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6">
        <Outlet />
      </main>

      <footer className="border-t border-slate-800 bg-slate-900 text-slate-300">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-8 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-2">
            <div className="flex items-center gap-2.5">
              <img
                src="/assets/logo/ushurulens-logo-mark.png"
                alt=""
                aria-hidden="true"
                className="h-8 w-8 shrink-0 object-contain"
              />
              <span className="text-base font-bold tracking-tight text-white">UshuruLens</span>
            </div>
            <p className="max-w-xs text-xs leading-relaxed text-slate-400">
              Revenue compliance analytics with explainable flags, structured review workflows and
              data-quality checks.
            </p>
          </div>

          {FOOTER_GROUPS.map((group) => (
            <div key={group.heading}>
              <p className="eyebrow !text-slate-400">{group.heading}</p>
              <ul className="mt-3 space-y-2 text-sm">
                {group.links.map((link) => (
                  <li key={link.to}>
                    <Link
                      to={link.to}
                      className="text-slate-300 transition-colors hover:text-white hover:underline"
                    >
                      {link.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}

          <div>
            <p className="eyebrow !text-slate-400">About</p>
            <ul className="mt-3 space-y-2 text-xs text-slate-400">
              <li>Version 0.1.0 · Development</li>
              <li>Data: synthetic only</li>
              <li>All actions are recorded in the audit log.</li>
            </ul>
          </div>
        </div>

        <div className="border-t border-slate-800">
          <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 py-4 text-xs text-slate-400 sm:flex-row sm:items-center sm:justify-between">
            <p>{notice?.non_affiliation}</p>
            <p>UshuruLens is an educational prototype. No real taxpayer or monetary data is used.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
