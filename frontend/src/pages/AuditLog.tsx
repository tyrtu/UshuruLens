import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";

import { Pagination } from "../components/Pagination";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { apiGet } from "../lib/api";
import { useAuth } from "../lib/auth";
import { auditActionLabel, formatDateTime, formatNumber, humanize } from "../lib/format";
import type { AuditLogEntry, FilterOptions, Paginated } from "../types";

/** Format one metadata value: counts get separators, stored enum tokens are humanized. */
function metadataValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "number") return formatNumber(value);
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "string") {
    return /^[A-Z][A-Z0-9_]*$/.test(value) ? humanize(value) : value;
  }
  // Nested values (e.g. per-rule counts) are flattened rather than rendered as "[object Object]".
  if (Array.isArray(value)) {
    return value.length > 0 ? value.map(metadataValue).join(" · ") : "—";
  }
  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    if (entries.length === 0) return "—";
    return entries.map(([key, nested]) => `${key} ${metadataValue(nested)}`).join(" · ");
  }
  return String(value);
}

function metadataPreview(metadata: Record<string, unknown>): string {
  const entries = Object.entries(metadata ?? {});
  if (entries.length === 0) return "—";
  return entries.map(([key, value]) => `${humanize(key)}: ${metadataValue(value)}`).join(", ");
}

export function AuditLogPage() {
  const { isAdmin } = useAuth();
  const [action, setAction] = useState("");
  const [actor, setActor] = useState("");
  const [targetType, setTargetType] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);

  const filtersQuery = useQuery({
    queryKey: ["meta", "filters"],
    queryFn: () => apiGet<FilterOptions>("/meta/filters"),
    staleTime: 5 * 60_000,
    enabled: isAdmin,
  });

  const query = useMemo(
    () => ({
      page,
      page_size: pageSize,
      action,
      actor_username: actor,
      target_type: targetType,
      date_from: dateFrom,
      date_to: dateTo,
      sort: "created_at",
      order: "desc" as const,
    }),
    [page, pageSize, action, actor, targetType, dateFrom, dateTo],
  );

  const auditQuery = useQuery({
    queryKey: ["audit-log", query],
    queryFn: () => apiGet<Paginated<AuditLogEntry>>("/audit-log", query),
    enabled: isAdmin,
    placeholderData: (previous) => previous,
  });

  if (!isAdmin) {
    return (
      <div className="space-y-5">
        <h1 className="text-2xl font-bold text-slate-900">Audit Log</h1>
        <EmptyState
          title="Administrators only"
          message="The audit log is restricted to administrators. You are signed in with an analyst role."
        />
      </div>
    );
  }

  const audit = auditQuery.data;
  const rows = audit?.items ?? [];

  function resetAll() {
    setAction("");
    setActor("");
    setTargetType("");
    setDateFrom("");
    setDateTo("");
    setPage(1);
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Audit Log</h1>
        <p className="text-sm text-slate-500">
          Append-only record of logins, review transitions, exports and admin actions.
        </p>
      </div>

      <section className="card card-pad" aria-label="Audit filters">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className="label" htmlFor="audit-action">
              Action
            </label>
            <select
              id="audit-action"
              className="input"
              value={action}
              onChange={(event) => {
                setAction(event.target.value);
                setPage(1);
              }}
            >
              <option value="">All actions</option>
              {(filtersQuery.data?.audit_actions ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {auditActionLabel(option.value)}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="audit-actor">
              Actor
            </label>
            <input
              id="audit-actor"
              className="input"
              value={actor}
              onChange={(event) => {
                setActor(event.target.value);
                setPage(1);
              }}
              placeholder="username"
            />
          </div>
          <div>
            <label className="label" htmlFor="audit-target">
              Target type
            </label>
            <input
              id="audit-target"
              className="input"
              value={targetType}
              onChange={(event) => {
                setTargetType(event.target.value);
                setPage(1);
              }}
              placeholder="e.g. flag, export"
            />
          </div>
          <div>
            <label className="label" htmlFor="audit-from">
              From
            </label>
            <input
              id="audit-from"
              type="date"
              className="input"
              value={dateFrom}
              onChange={(event) => {
                setDateFrom(event.target.value);
                setPage(1);
              }}
            />
          </div>
          <div>
            <label className="label" htmlFor="audit-to">
              To
            </label>
            <input
              id="audit-to"
              type="date"
              className="input"
              value={dateTo}
              onChange={(event) => {
                setDateTo(event.target.value);
                setPage(1);
              }}
            />
          </div>
          <div className="flex items-end justify-end">
            <button type="button" className="btn btn-secondary" onClick={resetAll}>
              Reset
            </button>
          </div>
        </div>
      </section>

      <section className="card" aria-label="Audit entries">
        {auditQuery.isLoading ? <LoadingState label="Loading audit log…" /> : null}
        {auditQuery.isError ? (
          <div className="p-4">
            <ErrorState error={auditQuery.error} onRetry={() => auditQuery.refetch()} />
          </div>
        ) : null}

        {audit && rows.length === 0 ? (
          <div className="p-4">
            <EmptyState title="No audit entries" message="No entries match the filters." />
          </div>
        ) : null}

        {audit && rows.length > 0 ? (
          <>
            <div className="overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">Time</th>
                    <th scope="col">Actor</th>
                    <th scope="col">Action</th>
                    <th scope="col">Target</th>
                    <th scope="col">Metadata</th>
                    <th scope="col">IP</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((entry) => (
                    <tr key={entry.id}>
                      <td className="whitespace-nowrap">{formatDateTime(entry.created_at)}</td>
                      <td>{entry.actor_username}</td>
                      <td className="font-medium text-slate-700">{auditActionLabel(entry.action)}</td>
                      <td>
                        {entry.target_type ? (
                          <>
                            {entry.target_type}
                            {entry.target_id ? (
                              <span className="text-xs text-slate-500"> · {entry.target_id}</span>
                            ) : null}
                          </>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="max-w-md break-words text-xs text-slate-500">
                        {metadataPreview(entry.log_metadata)}
                      </td>
                      <td className="font-mono text-xs text-slate-500">{entry.ip_address ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {audit.meta ? (
              <Pagination
                meta={audit.meta}
                busy={auditQuery.isFetching}
                onPageChange={setPage}
                onPageSizeChange={(size) => {
                  setPageSize(size);
                  setPage(1);
                }}
              />
            ) : null}
          </>
        ) : null}
      </section>
    </div>
  );
}
