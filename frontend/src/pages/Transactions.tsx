import { useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { SeverityBadge, StatusBadge } from "../components/Badges";
import { Pagination } from "../components/Pagination";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { apiGet, downloadCsv } from "../lib/api";
import { channelLabel, formatDate, formatMoney } from "../lib/format";
import type { FilterOptions, Paginated, Transaction } from "../types";

interface Filters {
  search: string;
  date_from: string;
  date_to: string;
  sector: string;
  payment_channel: string;
  amount_min: string;
  amount_max: string;
  flagged: "" | "true" | "false";
  flag_status: string;
  rule_code: string;
}

const EMPTY_FILTERS: Filters = {
  search: "",
  date_from: "",
  date_to: "",
  sector: "",
  payment_channel: "",
  amount_min: "",
  amount_max: "",
  flagged: "",
  flag_status: "",
  rule_code: "",
};

const SORTABLE: { field: string; label: string; numeric?: boolean }[] = [
  { field: "transaction_ref", label: "Reference" },
  { field: "occurred_at", label: "Date" },
  { field: "business_name", label: "Business" },
  { field: "amount", label: "Amount", numeric: true },
  { field: "declared_amount", label: "Declared", numeric: true },
];

function currentFlag(txn: Transaction) {
  return txn.flags.find((flag) => flag.is_current) ?? txn.flags[0];
}

export function TransactionsPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialSearch = searchParams.get("search") ?? "";
  const [filters, setFilters] = useState<Filters>({ ...EMPTY_FILTERS, search: initialSearch });
  const [searchInput, setSearchInput] = useState(initialSearch);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [sort, setSort] = useState("occurred_at");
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
      date_from: filters.date_from,
      date_to: filters.date_to,
      sector: filters.sector,
      payment_channel: filters.payment_channel,
      amount_min: filters.amount_min,
      amount_max: filters.amount_max,
      flagged: filters.flagged === "" ? undefined : filters.flagged,
      flag_status: filters.flag_status,
      rule_code: filters.rule_code,
    }),
    [page, pageSize, sort, order, filters],
  );

  const transactionsQuery = useQuery({
    queryKey: ["transactions", query],
    queryFn: () => apiGet<Paginated<Transaction>>("/transactions", query),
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
    setSort("occurred_at");
    setOrder("desc");
    setPage(1);
  }

  async function handleExport() {
    setExporting(true);
    setExportMessage(null);
    try {
      const filename = await downloadCsv(
        "/reports/transactions.csv",
        { ...query, page: undefined, page_size: undefined, sort: undefined, order: undefined },
        "ushurulens-transactions.csv",
      );
      setExportMessage(`Exported ${filename}`);
    } catch {
      setExportMessage("Export failed. Please try again.");
    } finally {
      setExporting(false);
    }
  }

  const data = transactionsQuery.data;
  const rows = data?.items ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Transactions</h1>
          <p className="text-sm text-slate-500">
            Search, filter and inspect synthetic transaction records.
          </p>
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

      <section className="card card-pad" aria-label="Transaction filters">
        <form onSubmit={handleSearch} className="mb-3 flex flex-wrap gap-2">
          <label className="sr-only" htmlFor="txn-search">
            Search transactions
          </label>
          <input
            id="txn-search"
            type="search"
            className="input max-w-sm"
            placeholder="Search by reference or business"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
          />
          <button type="submit" className="btn btn-primary">
            Search
          </button>
        </form>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="label" htmlFor="txn-date-from">
              From
            </label>
            <input
              id="txn-date-from"
              type="date"
              className="input"
              value={filters.date_from}
              onChange={(event) => setFilter("date_from", event.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="txn-date-to">
              To
            </label>
            <input
              id="txn-date-to"
              type="date"
              className="input"
              value={filters.date_to}
              onChange={(event) => setFilter("date_to", event.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="txn-sector">
              Sector
            </label>
            <select
              id="txn-sector"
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
            <label className="label" htmlFor="txn-channel">
              Channel
            </label>
            <select
              id="txn-channel"
              className="input"
              value={filters.payment_channel}
              onChange={(event) => setFilter("payment_channel", event.target.value)}
            >
              <option value="">All channels</option>
              {(filtersQuery.data?.channels ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="txn-rule">
              Rule
            </label>
            <select
              id="txn-rule"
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
            <label className="label" htmlFor="txn-amount-min">
              Amount min (KES)
            </label>
            <input
              id="txn-amount-min"
              type="number"
              min="0"
              className="input"
              value={filters.amount_min}
              onChange={(event) => setFilter("amount_min", event.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="txn-amount-max">
              Amount max (KES)
            </label>
            <input
              id="txn-amount-max"
              type="number"
              min="0"
              className="input"
              value={filters.amount_max}
              onChange={(event) => setFilter("amount_max", event.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="txn-flag">
              Flag
            </label>
            <select
              id="txn-flag"
              className="input"
              value={filters.flagged}
              onChange={(event) => setFilter("flagged", event.target.value as Filters["flagged"])}
            >
              <option value="">Any</option>
              <option value="true">Flagged only</option>
              <option value="false">Unflagged only</option>
            </select>
          </div>
          <div>
            <label className="label" htmlFor="txn-review">
              Review status
            </label>
            <select
              id="txn-review"
              className="input"
              value={filters.flag_status}
              onChange={(event) => setFilter("flag_status", event.target.value)}
            >
              <option value="">Any</option>
              {(filtersQuery.data?.review_statuses ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="mt-3 flex justify-end">
          <button type="button" className="btn btn-secondary" onClick={resetAll}>
            Reset
          </button>
        </div>
      </section>

      <section className="card" aria-label="Transactions table">
        {transactionsQuery.isLoading ? <LoadingState label="Loading transactions…" /> : null}
        {transactionsQuery.isError ? (
          <div className="p-4">
            <ErrorState error={transactionsQuery.error} onRetry={() => transactionsQuery.refetch()} />
          </div>
        ) : null}

        {data && rows.length === 0 ? (
          <div className="p-4">
            <EmptyState
              title="No transactions"
              message="No transactions match the current filters."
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
                    {SORTABLE.map((column) => {
                      const active = sort === column.field;
                      const ariaSort = active ? (order === "asc" ? "ascending" : "descending") : "none";
                      return (
                        <th
                          key={column.field}
                          scope="col"
                          aria-sort={ariaSort}
                          className={column.numeric ? "text-right" : undefined}
                        >
                          <button
                            type="button"
                            className="inline-flex items-center gap-1 hover:text-slate-800"
                            onClick={() => toggleSort(column.field)}
                          >
                            {column.label}
                            <span aria-hidden="true" className="text-slate-400">
                              {active ? (order === "asc" ? "▲" : "▼") : "↕"}
                            </span>
                          </button>
                        </th>
                      );
                    })}
                    <th scope="col">Sector</th>
                    <th scope="col">Channel</th>
                    <th scope="col">Flag</th>
                    <th scope="col">Review</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((txn) => {
                    const flag = currentFlag(txn);
                    return (
                      <tr
                        key={txn.id}
                        className="cursor-pointer"
                        onClick={() => navigate(`/transactions/${txn.id}`)}
                      >
                        <td>
                          <Link
                            to={`/transactions/${txn.id}`}
                            className="font-medium text-brand-700 hover:underline"
                            onClick={(event) => event.stopPropagation()}
                          >
                            {txn.transaction_ref}
                          </Link>
                        </td>
                        <td className="whitespace-nowrap">{formatDate(txn.occurred_at)}</td>
                        <td>
                          <div className="font-medium text-slate-800">{txn.business.name}</div>
                          <div className="text-xs text-slate-500">{txn.business.business_ref}</div>
                        </td>
                        <td className="text-right tabular-nums">{formatMoney(txn.amount)}</td>
                        <td className="text-right tabular-nums">{formatMoney(txn.declared_amount)}</td>
                        <td>{txn.sector ?? "—"}</td>
                        <td>{channelLabel(txn.payment_channel)}</td>
                        <td>{flag ? <SeverityBadge severity={flag.severity} /> : "—"}</td>
                        <td>
                          <StatusBadge status={flag ? flag.status : "NONE"} />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {data.meta ? (
              <Pagination
                meta={data.meta}
                busy={transactionsQuery.isFetching}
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
