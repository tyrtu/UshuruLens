import { useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { SeverityBadge, StatusBadge } from "./Badges";
import { Pagination } from "./Pagination";
import { EmptyState, ErrorState, LoadingState } from "./States";
import { apiGet, downloadCsv } from "../lib/api";
import { formatDate, formatMoney, humanize } from "../lib/format";
import type { FilterOptions, FlagListItem, Paginated } from "../types";

interface FlagListProps {
  title: string;
  description: string;
  endpoint: string;
  exportPath: string;
  exportName: string;
}

interface Filters {
  search: string;
  status: string;
  severity: string;
  rule_code: string;
  sector: string;
  scope: string;
  date_from: string;
  date_to: string;
}

const EMPTY_FILTERS: Filters = {
  search: "",
  status: "",
  severity: "",
  rule_code: "",
  sector: "",
  scope: "",
  date_from: "",
  date_to: "",
};

export function FlagList({ title, description, endpoint, exportPath, exportName }: FlagListProps) {
  const navigate = useNavigate();
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [searchInput, setSearchInput] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [sort, setSort] = useState("created_at");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [exporting, setExporting] = useState(false);
  const [exportMessage, setExportMessage] = useState<string | null>(null);

  const filtersQuery = useQuery({
    queryKey: ["meta", "filters"],
    queryFn: () => apiGet<FilterOptions>("/meta/filters"),
    staleTime: 5 * 60_000,
  });

  const query = useMemo(
    () => ({
      page,
      page_size: pageSize,
      sort,
      order,
      search: filters.search,
      status: filters.status,
      severity: filters.severity,
      rule_code: filters.rule_code,
      sector: filters.sector,
      scope: filters.scope,
      date_from: filters.date_from,
      date_to: filters.date_to,
    }),
    [page, pageSize, sort, order, filters],
  );

  const flagsQuery = useQuery({
    queryKey: ["flags", endpoint, query],
    queryFn: () => apiGet<Paginated<FlagListItem>>(endpoint, query),
    placeholderData: (previous) => previous,
  });

  function setFilter<K extends keyof Filters>(key: K, value: Filters[K]) {
    setFilters((current) => ({ ...current, [key]: value }));
    setPage(1);
  }

  function toggleSort(field: string) {
    if (sort === field) {
      setOrder((current) => (current === "asc" ? "desc" : "asc"));
    } else {
      setSort(field);
      setOrder("desc");
    }
    setPage(1);
  }

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFilter("search", searchInput.trim());
  }

  function resetAll() {
    setFilters(EMPTY_FILTERS);
    setSearchInput("");
    setSort("created_at");
    setOrder("desc");
    setPage(1);
  }

  async function handleExport() {
    setExporting(true);
    setExportMessage(null);
    try {
      const filename = await downloadCsv(
        exportPath,
        { ...query, page: undefined, page_size: undefined, sort: undefined, order: undefined },
        exportName,
      );
      setExportMessage(`Exported ${filename}`);
    } catch {
      setExportMessage("Export failed. Please try again.");
    } finally {
      setExporting(false);
    }
  }

  const data = flagsQuery.data;
  const rows = data?.items ?? [];

  const headers: { field: string; label: string; numeric?: boolean }[] = [
    { field: "created_at", label: "Raised" },
    { field: "occurred_at", label: "Record date" },
    { field: "severity", label: "Severity" },
    { field: "amount", label: "Amount", numeric: true },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
          <p className="text-sm text-slate-500">{description}</p>
        </div>
        <div className="flex items-center gap-2">
          {exportMessage ? (
            <span role="status" className="text-xs text-slate-500">
              {exportMessage}
            </span>
          ) : null}
          <button type="button" className="btn btn-secondary" onClick={handleExport} disabled={exporting}>
            {exporting ? "Exporting…" : "Export CSV"}
          </button>
        </div>
      </div>

      <section className="card card-pad" aria-label="Flag filters">
        <form onSubmit={handleSearch} className="mb-3 flex flex-wrap gap-2">
          <label className="sr-only" htmlFor="flag-search">
            Search flags
          </label>
          <input
            id="flag-search"
            type="search"
            className="input max-w-sm"
            placeholder="Search by flag, reference or business"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
          />
          <button type="submit" className="btn btn-primary">
            Search
          </button>
        </form>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="label" htmlFor="flag-status">
              Review status
            </label>
            <select
              id="flag-status"
              className="input"
              value={filters.status}
              onChange={(event) => setFilter("status", event.target.value)}
            >
              <option value="">Any</option>
              {(filtersQuery.data?.review_statuses ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="flag-severity">
              Severity
            </label>
            <select
              id="flag-severity"
              className="input"
              value={filters.severity}
              onChange={(event) => setFilter("severity", event.target.value)}
            >
              <option value="">Any</option>
              {(filtersQuery.data?.severities ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="flag-rule">
              Rule
            </label>
            <select
              id="flag-rule"
              className="input"
              value={filters.rule_code}
              onChange={(event) => setFilter("rule_code", event.target.value)}
            >
              <option value="">All rules</option>
              {(filtersQuery.data?.rule_codes ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.value} — {option.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="flag-sector">
              Sector
            </label>
            <select
              id="flag-sector"
              className="input"
              value={filters.sector}
              onChange={(event) => setFilter("sector", event.target.value)}
            >
              <option value="">All sectors</option>
              {(filtersQuery.data?.sectors ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="flag-scope">
              Scope
            </label>
            <select
              id="flag-scope"
              className="input"
              value={filters.scope}
              onChange={(event) => setFilter("scope", event.target.value)}
            >
              <option value="">Any</option>
              <option value="transaction">Transaction</option>
              <option value="business">Business</option>
            </select>
          </div>
          <div>
            <label className="label" htmlFor="flag-date-from">
              From
            </label>
            <input
              id="flag-date-from"
              type="date"
              className="input"
              value={filters.date_from}
              onChange={(event) => setFilter("date_from", event.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="flag-date-to">
              To
            </label>
            <input
              id="flag-date-to"
              type="date"
              className="input"
              value={filters.date_to}
              onChange={(event) => setFilter("date_to", event.target.value)}
            />
          </div>
          <div className="flex items-end justify-end">
            <button type="button" className="btn btn-secondary" onClick={resetAll}>
              Reset
            </button>
          </div>
        </div>
      </section>

      <section className="card" aria-label="Flags table">
        {flagsQuery.isLoading ? <LoadingState label="Loading flags…" /> : null}
        {flagsQuery.isError ? (
          <div className="p-4">
            <ErrorState error={flagsQuery.error} onRetry={() => flagsQuery.refetch()} />
          </div>
        ) : null}

        {data && rows.length === 0 ? (
          <div className="p-4">
            <EmptyState
              title="No flags"
              message="No flags match the current filters."
              action={
                <button type="button" className="btn btn-secondary mt-2" onClick={resetAll}>
                  Clear filters
                </button>
              }
            />
          </div>
        ) : null}

        {data && rows.length > 0 ? (
          <>
            <div className="overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">Record</th>
                    {headers.map((header) => {
                      const active = sort === header.field;
                      const ariaSort = active ? (order === "asc" ? "ascending" : "descending") : "none";
                      return (
                        <th
                          key={header.field}
                          scope="col"
                          aria-sort={ariaSort}
                          className={header.numeric ? "text-right" : undefined}
                        >
                          <button
                            type="button"
                            className="inline-flex items-center gap-1 hover:text-slate-800"
                            onClick={() => toggleSort(header.field)}
                          >
                            {header.label}
                            <span aria-hidden="true" className="text-slate-400">
                              {active ? (order === "asc" ? "▲" : "▼") : "↕"}
                            </span>
                          </button>
                        </th>
                      );
                    })}
                    <th scope="col">Rule</th>
                    <th scope="col">Status</th>
                    <th scope="col">Assigned</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((flag) => (
                    <tr
                      key={flag.public_id}
                      className="cursor-pointer"
                      onClick={() => navigate(`/flags/${flag.public_id}`)}
                    >
                      <td>
                        <Link
                          to={`/flags/${flag.public_id}`}
                          className="font-medium text-brand-700 hover:underline"
                          onClick={(event) => event.stopPropagation()}
                        >
                          {flag.record_ref}
                        </Link>
                        <div className="text-xs text-slate-500">
                          {flag.business_name ?? "—"}
                          {flag.business_ref ? ` · ${flag.business_ref}` : ""}
                        </div>
                      </td>
                      <td className="whitespace-nowrap">{formatDate(flag.created_at)}</td>
                      <td className="whitespace-nowrap">{formatDate(flag.occurred_at)}</td>
                      <td>
                        <SeverityBadge severity={flag.severity} />
                      </td>
                      <td className="text-right tabular-nums">{formatMoney(flag.amount)}</td>
                      <td>
                        <span className="font-medium text-slate-700">{flag.primary_rule_code}</span>
                        <div className="text-xs text-slate-500">{flag.title}</div>
                      </td>
                      <td>
                        <StatusBadge status={flag.status} />
                        {flag.outcome ? (
                          <div className="mt-1 text-xs text-slate-500">
                            {humanize(flag.outcome)}
                          </div>
                        ) : null}
                      </td>
                      <td>{flag.assigned_to_username ?? "Unassigned"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {data.meta ? (
              <Pagination
                meta={data.meta}
                busy={flagsQuery.isFetching}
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
