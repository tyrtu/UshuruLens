import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { SeverityBadge, StatusBadge } from "../components/Badges";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { apiGet } from "../lib/api";
import { channelLabel, formatDate, formatDateTime, formatMoney, humanize } from "../lib/format";
import type { TransactionDetail } from "../types";

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-800">{children}</dd>
    </div>
  );
}

/** Render a value, or an explicit "Not provided" so blank optional fields are unmistakable. */
function Optional({ value }: { value: string | null | undefined }) {
  if (value === null || value === undefined || value === "") {
    return <span className="text-slate-400">Not provided</span>;
  }
  return <>{value}</>;
}

export function TransactionDetailPage() {
  const { id } = useParams<{ id: string }>();

  const detailQuery = useQuery({
    queryKey: ["transaction", id],
    queryFn: () => apiGet<TransactionDetail>(`/transactions/${id}`),
    enabled: Boolean(id),
  });

  if (detailQuery.isLoading) return <LoadingState label="Loading transaction…" />;
  if (detailQuery.isError) {
    return <ErrorState error={detailQuery.error} onRetry={() => detailQuery.refetch()} />;
  }

  const detail = detailQuery.data;
  if (!detail) return <EmptyState title="Transaction not found" />;

  const txn = detail.transaction;

  return (
    <div className="space-y-5">
      <div>
        <Link to="/transactions" className="text-sm text-brand-700 hover:underline">
          ← Back to transactions
        </Link>
        <div className="mt-1 flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-bold text-slate-900">{txn.transaction_ref}</h1>
          {txn.flags.length > 0 ? (
            <StatusBadge status={txn.flags[0].status} />
          ) : (
            <StatusBadge status="NONE" />
          )}
        </div>
        <p className="text-sm text-slate-500">Synthetic transaction record.</p>
      </div>

      <section className="card card-pad" aria-label="Transaction fields">
        <h2 className="section-title mb-3">Transaction</h2>
        <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3">
          <Field label="Occurred at">{formatDateTime(txn.occurred_at)}</Field>
          <Field label="Recorded amount">{formatMoney(txn.amount)}</Field>
          <Field label="Declared amount">{formatMoney(txn.declared_amount)}</Field>
          <Field label="Sector">
            <Optional value={txn.sector} />
          </Field>
          <Field label="Payment channel">
            <Optional value={txn.payment_channel ? channelLabel(txn.payment_channel) : null} />
          </Field>
          <Field label="Status">
            <Optional value={txn.status} />
          </Field>
          <Field label="External reference">
            <Optional value={txn.external_ref} />
          </Field>
          <Field label="Dataset">{detail.dataset_label ?? "—"}</Field>
        </dl>
      </section>

      <section className="card card-pad" aria-label="Business">
        <h2 className="section-title mb-3">Business</h2>
        <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
          <Field label="Name">{txn.business.name}</Field>
          <Field label="Reference">{txn.business.business_ref}</Field>
          <Field label="Sector">
            <Optional value={txn.business.sector} />
          </Field>
          <Field label="County">{txn.business.county}</Field>
          <Field label="Size">{humanize(txn.business.size_category)}</Field>
          <Field label="Status">{humanize(txn.business.status)}</Field>
        </dl>
      </section>

      <section className="card card-pad" aria-label="Flags and rule explanations">
        <h2 className="section-title mb-1">Flags & rule explanations</h2>
        <p className="mb-3 text-xs text-slate-500">
          Indicators produced by deterministic rules — not evidence of wrongdoing.
        </p>
        {detail.rule_explanations.length === 0 ? (
          <EmptyState title="Not flagged" message="No rule matched this transaction." />
        ) : (
          <ul className="space-y-3">
            {detail.rule_explanations.map((explanation, index) => (
              <li
                key={`${explanation.flag_public_id}-${explanation.rule_code}-${index}`}
                className="rounded-lg border border-slate-200 p-3"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-slate-800">
                    {explanation.rule_code} — {explanation.title}
                  </span>
                  <SeverityBadge severity={explanation.severity} />
                  <StatusBadge status={explanation.review_status} />
                  <Link
                    to={`/flags/${explanation.flag_public_id}`}
                    className="ml-auto text-sm text-brand-700 hover:underline"
                  >
                    Open flag →
                  </Link>
                </div>
                <p className="mt-2 text-sm text-slate-600">{explanation.explanation}</p>
                {Object.keys(explanation.matched_values).length > 0 ? (
                  <dl className="mt-2 grid grid-cols-1 gap-x-4 gap-y-1 text-xs sm:grid-cols-2">
                    {Object.entries(explanation.matched_values).map(([key, value]) => (
                      <div key={key} className="flex gap-2">
                        <dt className="text-slate-500">{key}:</dt>
                        <dd className="font-mono text-slate-700">{String(value)}</dd>
                      </div>
                    ))}
                  </dl>
                ) : null}
                <p className="mt-1 text-xs text-slate-400">Rule version {explanation.rule_version}</p>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card card-pad" aria-label="Data quality findings">
        <h2 className="section-title mb-3">Data-quality findings</h2>
        {detail.data_quality.length === 0 ? (
          <EmptyState title="No data-quality issues" message="This record passed all checks." />
        ) : (
          <ul className="space-y-2">
            {detail.data_quality.map((finding) => (
              <li key={finding.id} className="rounded-lg border border-slate-200 p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-slate-800">
                    {finding.check_code} — {finding.check_name}
                  </span>
                  <SeverityBadge severity={finding.severity} />
                </div>
                <p className="mt-1 text-sm text-slate-600">{finding.message}</p>
                <p className="mt-1 text-xs text-slate-500">Hint: {finding.remediation_hint}</p>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card card-pad" aria-label="Provenance">
        <h2 className="section-title mb-2">Provenance</h2>
        <p className="text-sm text-slate-600">{detail.provenance}</p>
        <p className="mt-1 text-xs text-slate-400">
          Record generated {formatDate(txn.occurred_at)} in the active synthetic dataset.
        </p>
      </section>
    </div>
  );
}
