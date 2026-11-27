import type { ReactNode } from "react";

import { Icon } from "./Icon";
import { assetIcon, assetStatus } from "../lib/assets";
import { ApiError } from "../lib/api";

export function Spinner({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <span
      role="status"
      aria-label="Loading"
      className={`inline-block animate-spin rounded-full border-2 border-slate-300 border-t-brand-600 ${className}`}
    />
  );
}

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 py-10 text-sm text-slate-500" role="status">
      <Spinner />
      <span>{label}</span>
    </div>
  );
}

export function EmptyState({
  title = "Nothing to show",
  message,
  action,
  icon = assetIcon("icon-folder"),
}: {
  title?: string;
  message?: string;
  action?: ReactNode;
  icon?: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-slate-300 bg-white/70 px-6 py-12 text-center">
      <span className="grid h-14 w-14 place-items-center rounded-full bg-slate-100">
        <Icon src={icon} className="h-7 w-7 opacity-70" />
      </span>
      <p className="text-sm font-semibold text-slate-700">{title}</p>
      {message ? <p className="max-w-md text-sm text-slate-500">{message}</p> : null}
      {action}
    </div>
  );
}

function messageFor(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 403) {
      return "You do not have permission to view this content. Ask an administrator for access.";
    }
    return error.message;
  }
  if (error instanceof Error) return error.message;
  return "Something went wrong.";
}

export function ErrorState({
  error,
  onRetry,
  title = "Could not load data",
}: {
  error: unknown;
  onRetry?: () => void;
  title?: string;
}) {
  const forbidden = error instanceof ApiError && error.status === 403;
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-5 py-6 text-sm text-red-800"
    >
      <p className="flex items-center gap-2 font-semibold">
        <Icon src={assetStatus("status-icon-error")} className="h-4 w-4" />
        {forbidden ? "Access denied" : title}
      </p>
      <p className="text-red-700">{messageFor(error)}</p>
      {onRetry && !forbidden ? (
        <button type="button" className="btn btn-secondary" onClick={onRetry}>
          Try again
        </button>
      ) : null}
    </div>
  );
}
