import { useMemo, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { SeverityBadge } from "../components/Badges";
import { Pagination } from "../components/Pagination";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { apiGet, downloadCsv } from "../lib/api";
import { formatNumber } from "../lib/format";
import type { DQFinding, DQSummary, FilterOptions, Paginated } from "../types";

export function DataQualityPage() {
  const [checkCode, setCheckCode] = useState("");
  const [severity, setSeverity] = useState("");
  const [search, setSearch] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [exporting, setExporting] = useState(false);
  const [exportMessage, setExportMessage] = useState<string | null>(null);

  const filtersQuery = useQuery({
    queryKey: ["meta", "filters"],
    queryFn: () => apiGet<FilterOptions>("/meta/filters"),
    staleTime: 5 * 60_000,
  });

  const summaryQuery = useQuery({
    queryKey: ["data-quality", "summary"],
    queryFn: () => apiGet<DQSummary>("/data-quality/summary"),
  });

  const query = useMemo(
    () => ({ page, page_size: pageSize, check_code: checkCode, severity, search, sort: "check_code", order: "asc" as const }),
    [page, pageSize, checkCode, severity, search],
  );

  const findingsQuery = useQuery({
    queryKey: ["data-quality", "findings", query],
    queryFn: () => apiGet<Paginated<DQFinding>>("/data-quality/findings", query),
    placeholderData: (previous) => previous,
  });

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSearch(searchInput.trim());
    setPage(1);
  }

  function resetAll() {
    setCheckCode("");
    setSeverity("");
    setSearch("");
    setSearchInput("");
    setPage(1);
  }

  async function handleExport() {
    setExporting(true);
    setExportMessage(null);
    try {
      const filename = await downloadCsv(
        "/reports/data-quality.csv",
        { check_code: checkCode, severity },
        "ushurulens-data-quality.csv",
      );
      setExportMessage(`Exported ${filename}`);
    } catch (error) {
      const detail = error instanceof Error && error.message ? ` (${error.message})` : "";
      setExportMessage(`Export failed${detail}. Please try again.`);
    } finally {
      setExporting(false);
    }
  }

  const summary = summaryQuery.data;
  const findings = findingsQuery.data;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Data Quality</h1>
          <p className="text-sm text-slate-500">
            Deterministic checks over the synthetic dataset. Findings are reported, not auto-corrected.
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

      {summaryQuery.isLoading ? <LoadingState label="Loading summary…" /> : null}
      {summaryQuery.isError ? (
        <ErrorState error={summaryQuery.error} onRetry={() => summaryQuery.refetch()} />
      ) : null}

      {summary ? (
        <>
          <section className="grid grid-cols-1 gap-3 sm:grid-cols-3" aria-label="Data-quality metrics">
            <div className="card card-pad">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Records checked
              </p>
              <p className="kpi-value mt-2">{formatNumber(summary.records_checked)}</p>
            </div>
            <div className="card card-pad">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Records with issues
              </p>
              <p className="kpi-value mt-2">{formatNumber(summary.records_with_issues)}</p>
            </div>
            <div className="card card-pad">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Total findings
              </p>
              <p className="kpi-value mt-2">{formatNumber(summary.total_findings)}</p>
            </div>
          </section>

          <section className="card" aria-label="Checks">
            <div className="card-pad pb-0">
              <h2 className="section-title">Checks</h2>
              <p className="mb-3 text-xs text-slate-500">
                What each check detects. <span className="font-medium">Findings</span> counts the
                issues raised; <span className="font-medium">Records affected</span> counts the
                distinct records they came from (one record can raise several findings).
              </p>
            </div>
            <div className="overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">Code</th>
                    <th scope="col">Check</th>
                    <th scope="col">Severity</th>
                    <th scope="col" className="text-right" title="Issues raised by this check">
                      Findings
                    </th>
                    <th
                      scope="col"
                      className="text-right"
                      title="Distinct records with at least one finding"
                    >
                      Records affected
                    </th>
                    <th scope="col">Remediation</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.checks.map((check) => (
                    <tr key={check.code}>
                      <td className="font-medium text-slate-700">{check.code}</td>
                      <td>
                        <div className="font-medium text-slate-800">{check.name}</div>
                        <div className="text-xs text-slate-500">{check.description}</div>
                      </td>
                      <td>
                        <SeverityBadge severity={check.severity} />
                      </td>
                      <td className="text-right tabular-nums">{formatNumber(check.finding_count)}</td>
                      <td className="text-right tabular-nums">
                        {formatNumber(check.affected_records)}
                      </td>
                      <td className="text-xs text-slate-500">{check.remediation_hint}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : null}

      <section className="card" aria-label="Findings">
        <div className="card-pad pb-0">
          <h2 className="section-title">Findings</h2>
          <p className="mb-3 text-xs text-slate-500">Individual records flagged by the checks.</p>
          <form onSubmit={handleSearch} className="mb-3 flex flex-wrap gap-2">
            <label className="sr-only" htmlFor="dq-search">
              Search findings
            </label>
            <input
              id="dq-search"
              type="search"
              className="input max-w-sm"
              placeholder="Search by record reference"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
            <select
              className="input max-w-[12rem]"
              aria-label="Check code"
              value={checkCode}
              onChange={(event) => {
                setCheckCode(event.target.value);
                setPage(1);
              }}
            >
              <option value="">All checks</option>
              {(filtersQuery.data?.dq_codes ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.value}
                </option>
              ))}
            </select>
            <select
              className="input max-w-[10rem]"
              aria-label="Severity"
              value={severity}
              onChange={(event) => {
                setSeverity(event.target.value);
                setPage(1);
              }}
            >
              <option value="">All severities</option>
              {(filtersQuery.data?.severities ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            <button type="submit" className="btn btn-primary">
              Search
            </button>
            <button type="button" className="btn btn-secondary" onClick={resetAll}>
              Reset
            </button>
          </form>
        </div>

        {findingsQuery.isLoading ? <LoadingState label="Loading findings…" /> : null}
        {findingsQuery.isError ? (
          <div className="p-4">
            <ErrorState error={findingsQuery.error} onRetry={() => findingsQuery.refetch()} />
          </div>
        ) : null}

        {findings && findings.items.length === 0 ? (
          <div className="p-4">
            <EmptyState title="No findings" message="No data-quality findings match the filters." />
          </div>
        ) : null}

        {findings && findings.items.length > 0 ? (
          <>
            <div className="overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">Check</th>
                    <th scope="col">Severity</th>
                    <th scope="col">Record</th>
                    <th scope="col">Message</th>
                    <th scope="col">Remediation</th>
                  </tr>
                </thead>
                <tbody>
                  {findings.items.map((finding) => (
                    <tr key={finding.id}>
                      <td>
                        <span className="font-medium text-slate-700">{finding.check_code}</span>
                        <div className="text-xs text-slate-500">{finding.check_name}</div>
                      </td>
                      <td>
                        <SeverityBadge severity={finding.severity} />
                      </td>
                      <td>
                        {finding.transaction_id ? (
                          <Link
                            to={`/transactions/${finding.transaction_id}`}
                            className="text-brand-700 hover:underline"
                          >
                            {finding.record_ref}
                          </Link>
                        ) : (
                          finding.record_ref
                        )}
                      </td>
                      <td className="text-slate-600">{finding.message}</td>
                      <td className="text-xs text-slate-500">{finding.remediation_hint}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {findings.meta ? (
              <Pagination
                meta={findings.meta}
                busy={findingsQuery.isFetching}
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
