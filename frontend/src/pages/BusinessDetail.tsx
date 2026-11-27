import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Badge, SeverityBadge, StatusBadge } from "../components/Badges";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { apiGet } from "../lib/api";
import { formatDate, formatMoney, formatNumber, humanize } from "../lib/format";
import type { BusinessDetail } from "../types";

const CHART_COLOR = "#2a4c7d";

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-lg border border-slate-200 p-3">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500" title={hint}>
        {label}
      </p>
      <p className="mt-1 text-lg font-semibold text-slate-900">{value}</p>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-800">{children}</dd>
    </div>
  );
}

export function BusinessDetailPage() {
  const { id } = useParams<{ id: string }>();

  const businessQuery = useQuery({
    queryKey: ["business", id],
    queryFn: () => apiGet<BusinessDetail>(`/businesses/${id}`),
    enabled: Boolean(id),
  });

  if (businessQuery.isLoading) return <LoadingState label="Loading business…" />;
  if (businessQuery.isError) {
    return <ErrorState error={businessQuery.error} onRetry={() => businessQuery.refetch()} />;
  }

  const detail = businessQuery.data;
  if (!detail) return <EmptyState title="Business not found" />;

  const { business, stats } = detail;
  const activity = detail.activity.map((point) => ({
    period: point.period,
    value: Number(point.total_value),
    count: point.transaction_count,
  }));

  return (
    <div className="space-y-5">
      <div>
        <Link to="/businesses" className="text-sm text-brand-700 hover:underline">
          ← Back to businesses
        </Link>
        <div className="mt-1 flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-bold text-slate-900">{business.name}</h1>
          <Badge tone={business.status === "active" ? "green" : "slate"}>
            {humanize(business.status)}
          </Badge>
          {stats.indicator_count > 0 ? (
            <Badge tone="amber">{formatNumber(stats.indicator_count)} indicators</Badge>
          ) : null}
        </div>
        <p className="text-sm text-slate-500">
          {business.simulated_identifier} · {business.sector ?? "—"} · {business.county}
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <section className="card card-pad" aria-label="Activity summary">
            <h2 className="section-title mb-3">Activity summary</h2>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Stat label="Transactions" value={formatNumber(stats.transaction_count)} />
              <Stat label="Total value" value={formatMoney(stats.total_value)} />
              <Stat label="Average" value={formatMoney(stats.average_transaction)} />
              <Stat
                label="Flagged"
                value={formatNumber(stats.flagged_transaction_count)}
                hint="Transactions with at least one current indicator"
              />
              <Stat label="Indicators" value={formatNumber(stats.indicator_count)} />
              <Stat label="Open" value={formatNumber(stats.open_indicator_count)} />
              <Stat label="Resolved" value={formatNumber(stats.resolved_indicator_count)} />
              <Stat
                label="DQ issues"
                value={formatNumber(stats.data_quality_issue_count)}
                hint="Data-quality findings linked to this business"
              />
            </div>
          </section>

          <section className="card card-pad" aria-label="Activity trend">
            <h2 className="section-title mb-1">Activity trend</h2>
            <p className="mb-3 text-xs text-slate-500">
              Monthly transaction value and count for this business.
            </p>
            {activity.length === 0 ? (
              <EmptyState title="No activity" message="This business has no recorded transactions." />
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={activity} margin={{ top: 8, right: 8, bottom: 8, left: 0 }}>
                    <defs>
                      <linearGradient id="bizValue" x1="0" y1="0" x2="0" y2="1">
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
                      fill="url(#bizValue)"
                    />
                    <Area
                      type="monotone"
                      dataKey="count"
                      name="Transactions"
                      stroke="#f59e0b"
                      strokeWidth={2}
                      fill="transparent"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </section>

          <section className="card card-pad" aria-label="Recent transactions">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="section-title">Recent transactions</h2>
              <Link
                to={`/transactions?search=${encodeURIComponent(business.business_ref)}`}
                className="text-sm text-brand-700 hover:underline"
              >
                View all
              </Link>
            </div>
            {detail.recent_transactions.length === 0 ? (
              <EmptyState title="No transactions" message="No transactions recorded for this business." />
            ) : (
              <div className="overflow-x-auto">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">Reference</th>
                      <th scope="col">Date</th>
                      <th scope="col" className="text-right">
                        Amount
                      </th>
                      <th scope="col">Flag</th>
                      <th scope="col">Review</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.recent_transactions.map((txn) => {
                      const flag = txn.flags.find((item) => item.is_current) ?? txn.flags[0];
                      return (
                        <tr key={txn.id}>
                          <td>
                            <Link
                              to={`/transactions/${txn.id}`}
                              className="font-medium text-brand-700 hover:underline"
                            >
                              {txn.transaction_ref}
                            </Link>
                          </td>
                          <td className="whitespace-nowrap">{formatDate(txn.occurred_at)}</td>
                          <td className="text-right tabular-nums">{formatMoney(txn.amount)}</td>
                          <td>{flag ? <SeverityBadge severity={flag.severity} /> : "—"}</td>
                          <td>{flag ? <StatusBadge status={flag.status} /> : <span className="text-slate-400">—</span>}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>

        <div className="space-y-5">
          <section className="card card-pad" aria-label="Business profile">
            <h2 className="section-title mb-3">Profile</h2>
            <dl className="grid grid-cols-1 gap-3">
              <Field label="Reference">
                <span className="font-mono text-xs">{business.business_ref}</span>
              </Field>
              <Field label="Synthetic identifier">{business.simulated_identifier}</Field>
              <Field label="Sector">{business.sector ?? "—"}</Field>
              <Field label="County">{business.county}</Field>
              <Field label="Size">{humanize(business.size_category)}</Field>
              <Field label="Registered">{formatDate(business.registered_on)}</Field>
              <Field label="Age">{business.registration_age_months} months</Field>
              <Field label="First transaction">{formatDate(stats.first_transaction_at)}</Field>
              <Field label="Last transaction">{formatDate(stats.last_transaction_at)}</Field>
            </dl>
          </section>

          <section className="card card-pad" aria-label="Indicators">
            <h2 className="section-title mb-1">Indicators</h2>
            <p className="mb-3 text-xs text-slate-500">
              Current rule-based indicators for this business.
            </p>
            {detail.indicators.length === 0 ? (
              <EmptyState title="No indicators" message="No current indicators for this business." />
            ) : (
              <ul className="space-y-2">
                {detail.indicators.map((flag) => (
                  <li key={flag.public_id} className="rounded-lg border border-slate-200 p-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/flags/${flag.public_id}`}
                        className="font-mono text-xs text-brand-700 hover:underline"
                      >
                        {flag.public_id}
                      </Link>
                      <SeverityBadge severity={flag.severity} />
                      <StatusBadge status={flag.status} />
                    </div>
                    <p className="mt-1 text-sm text-slate-700">{flag.title}</p>
                    <p className="text-xs text-slate-500">
                      {flag.primary_rule_code} · {humanize(flag.scope)} scope
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="card card-pad" aria-label="Data quality">
            <h2 className="section-title mb-1">Data quality</h2>
            <p className="mb-3 text-xs text-slate-500">Findings linked to this business&apos;s records.</p>
            {detail.data_quality.length === 0 ? (
              <EmptyState title="No findings" message="No data-quality findings for this business." />
            ) : (
              <ul className="space-y-2">
                {detail.data_quality.map((finding) => (
                  <li key={finding.id} className="rounded-lg border border-slate-200 p-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="slate">{finding.check_code}</Badge>
                      <SeverityBadge severity={finding.severity} />
                    </div>
                    <p className="mt-1 text-sm text-slate-700">{finding.message}</p>
                    <p className="text-xs text-slate-500">{finding.remediation_hint}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="card card-pad" aria-label="Provenance">
            <h2 className="section-title mb-2">Provenance</h2>
            <p className="text-xs text-slate-500">{detail.provenance}</p>
          </section>
        </div>
      </div>
    </div>
  );
}
