import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { apiGet } from "../lib/api";
import { formatDate, formatMoney, formatNumber, formatPercent, humanize } from "../lib/format";
import type { DashboardSummary, DashboardTrends, FilterOptions } from "../types";

type Granularity = "day" | "week" | "month";

const CHART_COLOR = "#2563eb";

interface Filters {
  date_from: string;
  date_to: string;
  sector: string;
  flag_status: string;
}

const EMPTY_FILTERS: Filters = { date_from: "", date_to: "", sector: "", flag_status: "" };

function MetricCard({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint?: string;
}) {
  return (
    <div className="card card-pad">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500" title={hint}>
        {label}
      </p>
      <p className="kpi-value mt-2">{value}</p>
    </div>
  );
}

export function DashboardPage() {
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [granularity, setGranularity] = useState<Granularity>("month");

  const query = {
    date_from: filters.date_from,
    date_to: filters.date_to,
    sector: filters.sector,
    flag_status: filters.flag_status,
  };

  const filtersQuery = useQuery({
    queryKey: ["meta", "filters"],
    queryFn: () => apiGet<FilterOptions>("/meta/filters"),
    staleTime: 5 * 60_000,
  });

  const summaryQuery = useQuery({
    queryKey: ["dashboard", "summary", query],
    queryFn: () => apiGet<DashboardSummary>("/dashboard/summary", query),
  });

  const trendsQuery = useQuery({
    queryKey: ["dashboard", "trends", { ...query, granularity }],
    queryFn: () => apiGet<DashboardTrends>("/dashboard/trends", { ...query, granularity }),
  });

  const summary = summaryQuery.data;
  const trends = trendsQuery.data;

  function updateFilter<K extends keyof Filters>(key: K, value: Filters[K]) {
    setFilters((current) => ({ ...current, [key]: value }));
  }

  const trendData = (trends?.points ?? []).map((point) => ({
    period: point.period,
    value: Number(point.transaction_value),
    flagged: point.flagged_transactions,
    count: point.transaction_count,
  }));

  const ruleData = (summary?.flags_by_rule ?? []).map((item) => ({
    rule: item.key,
    label: item.label,
    count: item.count,
  }));

  const maxReview = Math.max(1, ...(summary?.review_status ?? []).map((item) => item.count));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-500">
            Overview of synthetic transactions, flags and review activity.
          </p>
        </div>
        {summary?.dataset ? (
          <p className="text-xs text-slate-500">
            Dataset <span className="font-semibold text-slate-700">{summary.dataset.label}</span>{" "}
            (seed {summary.dataset.seed}) · generated {formatDate(summary.generated_at)}
          </p>
        ) : null}
      </div>

      <section className="card card-pad" aria-label="Filters">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="label" htmlFor="date_from">
              From
            </label>
            <input
              id="date_from"
              type="date"
              className="input"
              value={filters.date_from}
              onChange={(event) => updateFilter("date_from", event.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="date_to">
              To
            </label>
            <input
              id="date_to"
              type="date"
              className="input"
              value={filters.date_to}
              onChange={(event) => updateFilter("date_to", event.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="sector">
              Sector
            </label>
            <select
              id="sector"
              className="input"
              value={filters.sector}
              onChange={(event) => updateFilter("sector", event.target.value)}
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
            <label className="label" htmlFor="flag_status">
              Flag status
            </label>
            <select
              id="flag_status"
              className="input"
              value={filters.flag_status}
              onChange={(event) => updateFilter("flag_status", event.target.value)}
            >
              <option value="">All</option>
              {(filtersQuery.data?.review_statuses ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div className="flex items-end">
            <button
              type="button"
              className="btn btn-secondary w-full"
              onClick={() => setFilters(EMPTY_FILTERS)}
            >
              Reset filters
            </button>
          </div>
        </div>
      </section>

      {summaryQuery.isLoading ? <LoadingState label="Loading dashboard…" /> : null}
      {summaryQuery.isError ? (
        <ErrorState error={summaryQuery.error} onRetry={() => summaryQuery.refetch()} />
      ) : null}

      {summary ? (
        <>
          <section
            aria-label="Key metrics"
            className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3"
          >
            <MetricCard
              label="Transactions"
              value={formatNumber(summary.kpis.total_transactions)}
              hint="Total synthetic transactions in scope"
            />
            <MetricCard
              label="Total value"
              value={formatMoney(summary.kpis.total_value)}
              hint="Sum of recorded transaction amounts (KES)"
            />
            <MetricCard
              label="Flagged transactions"
              value={formatNumber(summary.kpis.flagged_transactions)}
              hint="Distinct transactions with a current flag"
            />
            <MetricCard
              label="Flag rate"
              value={formatPercent(summary.kpis.flag_rate, 2)}
              hint="Flagged transactions as a share of all transactions"
            />
            <MetricCard
              label="Open review items"
              value={formatNumber(summary.kpis.open_review_items)}
              hint="Current flags still in OPEN status"
            />
            <MetricCard
              label="Records with DQ issues"
              value={formatNumber(summary.kpis.records_with_dq_issues)}
              hint="Distinct records with at least one data-quality finding"
            />
          </section>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="card card-pad" aria-label="Flags by rule">
              <h2 className="section-title">Flags by rule</h2>
              <p className="mb-3 text-xs text-slate-500">Current flags grouped by analytical rule.</p>
              {ruleData.length === 0 ? (
                <EmptyState title="No flags" message="No current flags match the filters." />
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={ruleData} margin={{ top: 8, right: 8, bottom: 8, left: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="rule" tick={{ fontSize: 12 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 12 }} width={40} />
                      <Tooltip
                        formatter={(value: number) => [formatNumber(value), "Flags"]}
                        labelFormatter={(label: string) => {
                          const match = ruleData.find((item) => item.rule === label);
                          return match ? `${label} — ${match.label}` : label;
                        }}
                      />
                      <Bar dataKey="count" fill={CHART_COLOR} radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </section>

            <section className="card card-pad" aria-label="Review status breakdown">
              <h2 className="section-title">Review status</h2>
              <p className="mb-3 text-xs text-slate-500">
                Workflow state of current flags (a state, not a finding of wrongdoing).
              </p>
              {(summary.review_status ?? []).length === 0 ? (
                <EmptyState title="No review items" message="No flags match the filters." />
              ) : (
                <ul className="space-y-3">
                  {summary.review_status.map((item) => (
                    <li key={item.key}>
                      <div className="mb-1 flex items-center justify-between text-sm">
                        <span className="font-medium text-slate-700">
                          {humanize(item.key)}
                        </span>
                        <span className="tabular-nums text-slate-500">
                          {formatNumber(item.count)}
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-brand-600"
                          style={{ width: `${(item.count / maxReview) * 100}%` }}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>

          <section className="card card-pad" aria-label="Sector breakdown">
            <h2 className="section-title">Sector breakdown</h2>
            <p className="mb-3 text-xs text-slate-500">
              Transactions and value by synthetic business sector.
            </p>
            {summary.sectors.length === 0 ? (
              <EmptyState title="No sectors" message="No transactions match the filters." />
            ) : (
              <div className="overflow-x-auto">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">Sector</th>
                      <th scope="col" className="text-right">
                        Transactions
                      </th>
                      <th scope="col" className="text-right">
                        Total value
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {summary.sectors.map((sector) => (
                      <tr key={sector.key}>
                        <td>{sector.label}</td>
                        <td className="text-right tabular-nums">{formatNumber(sector.count)}</td>
                        <td className="text-right tabular-nums">{formatMoney(sector.value)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      ) : null}

      <section className="card card-pad" aria-label="Trends">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="section-title">Trends</h2>
            <p className="text-xs text-slate-500">Transaction value and flagged count over time.</p>
          </div>
          <div role="group" aria-label="Trend granularity" className="flex gap-1">
            {(["day", "week", "month"] as Granularity[]).map((option) => (
              <button
                key={option}
                type="button"
                className={`btn ${granularity === option ? "btn-primary" : "btn-secondary"} capitalize`}
                aria-pressed={granularity === option}
                onClick={() => setGranularity(option)}
              >
                {option}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4">
          {trendsQuery.isLoading ? <LoadingState label="Loading trends…" /> : null}
          {trendsQuery.isError ? (
            <ErrorState error={trendsQuery.error} onRetry={() => trendsQuery.refetch()} />
          ) : null}
          {trends && trendData.length === 0 ? (
            <EmptyState title="No trend data" message="No transactions match the filters." />
          ) : null}
          {trends && trendData.length > 0 ? (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trendData} margin={{ top: 8, right: 8, bottom: 8, left: 0 }}>
                  <defs>
                    <linearGradient id="trendValue" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={CHART_COLOR} stopOpacity={0.35} />
                      <stop offset="100%" stopColor={CHART_COLOR} stopOpacity={0.03} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="period" tick={{ fontSize: 12 }} minTickGap={16} />
                  <YAxis
                    tick={{ fontSize: 12 }}
                    width={70}
                    tickFormatter={(value: number) => formatNumber(value)}
                  />
                  <Tooltip
                    formatter={(value: number, name: string) =>
                      name === "Transaction value"
                        ? [formatMoney(value), name]
                        : [formatNumber(value), name]
                    }
                  />
                  <Area
                    type="monotone"
                    dataKey="value"
                    name="Transaction value"
                    stroke={CHART_COLOR}
                    strokeWidth={2}
                    fill="url(#trendValue)"
                  />
                  <Area
                    type="monotone"
                    dataKey="flagged"
                    name="Flagged"
                    stroke="#f59e0b"
                    strokeWidth={2}
                    fill="transparent"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : null}
        </div>

        {trends && trendData.length > 0 ? (
          <ul className="mt-3 flex flex-wrap gap-4 text-xs text-slate-600">
            <li className="flex items-center gap-1">
              <span aria-hidden="true" className="inline-block h-2 w-3 rounded bg-brand-600" />
              Transaction value (KES)
            </li>
            <li className="flex items-center gap-1">
              <span aria-hidden="true" className="inline-block h-2 w-3 rounded bg-amber-500" />
              Flagged transactions
            </li>
          </ul>
        ) : null}
      </section>
    </div>
  );
}
