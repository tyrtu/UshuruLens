import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Badge } from "../components/Badges";
import { Icon } from "../components/Icon";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { ApiError, apiGet, apiPost, uploadFile } from "../lib/api";
import { assetIcon } from "../lib/assets";
import { useAuth } from "../lib/auth";
import { formatDateTime, formatNumber } from "../lib/format";
import type {
  AnalysisRun,
  DatasetInfo,
  ImportResponse,
  ResetResponse,
  SeedResponse,
} from "../types";

function countsSummary(counts: Record<string, unknown>): string {
  const entries = Object.entries(counts ?? {});
  if (entries.length === 0) return "—";
  return entries.map(([key, value]) => `${key}: ${String(value)}`).join(" · ");
}

/** Render the per-row/conflict details attached to a failed import (best-effort). */
function importErrorDetails(error: unknown): string[] {
  if (!(error instanceof ApiError) || !Array.isArray(error.details)) return [];
  return error.details
    .slice(0, 20)
    .map((entry) => {
      if (typeof entry === "string") return entry;
      if (entry && typeof entry === "object") {
        const record = entry as Record<string, unknown>;
        const line = record.line ?? record.row ?? record.business_ref ?? record.transaction_ref;
        const detail = record.message ?? record.detail ?? JSON.stringify(record);
        return line !== undefined ? `Line ${String(line)}: ${String(detail)}` : String(detail);
      }
      return String(entry);
    });
}

export function DatasetsPage() {
  const { isAdmin } = useAuth();
  const queryClient = useQueryClient();

  const [seed, setSeed] = useState("42");
  const [businesses, setBusinesses] = useState("300");
  const [transactions, setTransactions] = useState("10000");
  const [months, setMonths] = useState("9");
  const [confirmSeed, setConfirmSeed] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);
  const [confirmImport, setConfirmImport] = useState(false);
  const [importRunAnalysis, setImportRunAnalysis] = useState(true);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [importErrors, setImportErrors] = useState<string[]>([]);

  const datasetQuery = useQuery({
    queryKey: ["dataset"],
    queryFn: () => apiGet<DatasetInfo | null>("/dataset"),
  });

  const batchesQuery = useQuery({
    queryKey: ["dataset", "batches"],
    queryFn: () => apiGet<DatasetInfo[]>("/dataset/batches"),
  });

  const runsQuery = useQuery({
    queryKey: ["dataset", "analysis-runs"],
    queryFn: () => apiGet<AnalysisRun[]>("/dataset/analysis-runs"),
  });

  function invalidateAll() {
    queryClient.invalidateQueries({ queryKey: ["dataset"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard"] });
  }

  const seedMutation = useMutation({
    mutationFn: () =>
      apiPost<SeedResponse>("/admin/seed", {
        confirm: true,
        seed: seed === "" ? undefined : Number(seed),
        business_count: Number(businesses),
        transaction_count: Number(transactions),
        window_months: Number(months),
        run_analysis: true,
      }),
    onSuccess: (result) => {
      setMessage(result.message);
      invalidateAll();
    },
    onError: (error) =>
      setMessage(error instanceof ApiError ? error.message : "Seeding failed."),
  });

  const analyzeMutation = useMutation({
    mutationFn: () => apiPost<AnalysisRun>("/admin/analyze"),
    onSuccess: (run) => {
      setMessage(`Analysis complete: ${formatNumber(run.records_scanned)} records scanned.`);
      invalidateAll();
    },
    onError: (error) => setMessage(error instanceof ApiError ? error.message : "Analysis failed."),
  });

  const activateMutation = useMutation({
    mutationFn: (batchId: number) => apiPost<DatasetInfo>(`/admin/batches/${batchId}/activate`),
    onSuccess: (dataset) => {
      setMessage(`Activated dataset ${dataset.label}.`);
      invalidateAll();
    },
    onError: (error) =>
      setMessage(error instanceof ApiError ? error.message : "Activation failed."),
  });

  const resetMutation = useMutation({
    mutationFn: () => apiPost<ResetResponse>("/admin/reset-demo-data", { confirm: true }),
    onSuccess: (result) => {
      setMessage(result.message);
      setConfirmReset(false);
      invalidateAll();
    },
    onError: (error) =>
      setMessage(
        error instanceof ApiError && error.status === 403
          ? "Demo reset is disabled in this environment."
          : error instanceof ApiError
            ? error.message
            : "Reset failed.",
      ),
  });

  const importMutation = useMutation({
    mutationFn: (file: File) =>
      uploadFile<ImportResponse>("/admin/import-csv", file, {
        confirm: true,
        run_analysis: importRunAnalysis,
      }),
    onSuccess: (result) => {
      setImportErrors([]);
      setMessage(result.message);
      setImportFile(null);
      setConfirmImport(false);
      invalidateAll();
    },
    onError: (error) => {
      setImportErrors(importErrorDetails(error));
      setMessage(error instanceof ApiError ? error.message : "Import failed.");
    },
  });

  const dataset = datasetQuery.data;
  const batches = batchesQuery.data ?? [];
  const runs = runsQuery.data ?? [];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Dataset</h1>
        <p className="text-sm text-slate-500">
          Synthetic dataset information and administrative actions.
          {isAdmin ? "" : " Read-only for analysts."}
        </p>
      </div>

      {message ? (
        <div role="status" className="rounded-md border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700">
          {message}
        </div>
      ) : null}

      {datasetQuery.isLoading ? <LoadingState label="Loading dataset…" /> : null}
      {datasetQuery.isError ? (
        <ErrorState error={datasetQuery.error} onRetry={() => datasetQuery.refetch()} />
      ) : null}

      {!datasetQuery.isLoading && !datasetQuery.isError && !dataset ? (
        <EmptyState
          title="No dataset seeded"
          message="No active dataset. An administrator can seed synthetic data below."
          icon={assetIcon("icon-database")}
        />
      ) : null}

      {dataset ? (
        <section className="card card-pad" aria-label="Active dataset">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="section-title">{dataset.label}</h2>
            {dataset.is_active ? <Badge tone="green">Active</Badge> : null}
          </div>
          <dl className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">Seed</dt>
              <dd className="text-sm text-slate-800">{dataset.seed}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Created
              </dt>
              <dd className="text-sm text-slate-800">{formatDateTime(dataset.created_at)}</dd>
            </div>
            <div className="sm:col-span-3">
              <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Counts
              </dt>
              <dd className="text-sm text-slate-800">{countsSummary(dataset.counts)}</dd>
            </div>
          </dl>
        </section>
      ) : null}

      {isAdmin ? (
        <section className="card card-pad" aria-label="Administrative actions">
          <h2 className="section-title mb-1">Administrative actions</h2>
          <p className="mb-4 text-xs text-slate-500">
            These actions are audited. They operate on synthetic demo data only.
          </p>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-lg border border-slate-200 p-4">
              <h3 className="font-semibold text-slate-800">Seed a new dataset</h3>
              <div className="mt-3 grid grid-cols-2 gap-3">
                <div>
                  <label className="label" htmlFor="seed-seed">
                    Seed
                  </label>
                  <input
                    id="seed-seed"
                    type="number"
                    className="input"
                    value={seed}
                    onChange={(event) => setSeed(event.target.value)}
                  />
                </div>
                <div>
                  <label className="label" htmlFor="seed-businesses">
                    Businesses
                  </label>
                  <input
                    id="seed-businesses"
                    type="number"
                    className="input"
                    value={businesses}
                    onChange={(event) => setBusinesses(event.target.value)}
                  />
                </div>
                <div>
                  <label className="label" htmlFor="seed-transactions">
                    Transactions
                  </label>
                  <input
                    id="seed-transactions"
                    type="number"
                    className="input"
                    value={transactions}
                    onChange={(event) => setTransactions(event.target.value)}
                  />
                </div>
                <div>
                  <label className="label" htmlFor="seed-months">
                    Months
                  </label>
                  <input
                    id="seed-months"
                    type="number"
                    className="input"
                    value={months}
                    onChange={(event) => setMonths(event.target.value)}
                  />
                </div>
              </div>
              <label className="mt-3 flex items-center gap-2 text-sm text-slate-600">
                <input
                  type="checkbox"
                  checked={confirmSeed}
                  onChange={(event) => setConfirmSeed(event.target.checked)}
                />
                Confirm: seeding replaces the active dataset
              </label>
              <button
                type="button"
                className="btn btn-primary mt-3"
                disabled={!confirmSeed || seedMutation.isPending}
                onClick={() => seedMutation.mutate()}
              >
                <Icon src={assetIcon("icon-database")} className="h-4 w-4 brightness-0 invert" />
                {seedMutation.isPending ? "Seeding…" : "Seed dataset"}
              </button>
            </div>

            <div className="space-y-4">
              <div className="rounded-lg border border-slate-200 p-4">
                <h3 className="font-semibold text-slate-800">Re-run analysis</h3>
                <p className="mt-1 text-xs text-slate-500">
                  Re-evaluate rules and data-quality checks on the active dataset.
                </p>
                <button
                  type="button"
                  className="btn btn-secondary mt-3"
                  disabled={analyzeMutation.isPending}
                  onClick={() => analyzeMutation.mutate()}
                >
                  <Icon src={assetIcon("icon-trend-chart")} className="h-4 w-4" />
                  {analyzeMutation.isPending ? "Analysing…" : "Run analysis"}
                </button>
              </div>

              <div className="rounded-lg border border-red-200 p-4">
                <h3 className="font-semibold text-red-700">Reset demo data</h3>
                <p className="mt-1 text-xs text-slate-500">
                  Removes all synthetic data and re-seeds with defaults. Disabled unless enabled by
                  the server.
                </p>
                <label className="mt-2 flex items-center gap-2 text-sm text-slate-600">
                  <input
                    type="checkbox"
                    checked={confirmReset}
                    onChange={(event) => setConfirmReset(event.target.checked)}
                  />
                  Confirm destructive reset
                </label>
                <button
                  type="button"
                  className="btn btn-danger mt-3"
                  disabled={!confirmReset || resetMutation.isPending}
                  onClick={() => resetMutation.mutate()}
                >
                  <Icon src={assetIcon("icon-warning")} className="h-4 w-4" />
                  {resetMutation.isPending ? "Resetting…" : "Reset demo data"}
                </button>
              </div>
            </div>
          </div>

          <div className="mt-6 rounded-lg border border-slate-200 p-4">
            <h3 className="font-semibold text-slate-800">Import CSV</h3>
            <p className="mt-1 text-xs text-slate-500">
              Upload synthetic data as a UTF-8 CSV with a <code>record_type</code> column holding
              <code>business</code> and <code>transaction</code> rows. The file is validated and
              replaces the active dataset; bad rows reject the whole import. Do not upload real
              taxpayer data.
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <input
                type="file"
                accept=".csv,text/csv"
                className="text-sm text-slate-700"
                onChange={(event) => {
                  setImportFile(event.target.files?.[0] ?? null);
                  setImportErrors([]);
                }}
              />
              <label className="flex items-center gap-2 text-sm text-slate-600">
                <input
                  type="checkbox"
                  checked={importRunAnalysis}
                  onChange={(event) => setImportRunAnalysis(event.target.checked)}
                />
                Run analysis after import
              </label>
            </div>
            <label className="mt-3 flex items-center gap-2 text-sm text-slate-600">
              <input
                type="checkbox"
                checked={confirmImport}
                onChange={(event) => setConfirmImport(event.target.checked)}
              />
              Confirm: importing replaces the active dataset
            </label>
            <button
              type="button"
              className="btn btn-primary mt-3"
              disabled={!confirmImport || !importFile || importMutation.isPending}
              onClick={() => importFile && importMutation.mutate(importFile)}
            >
              <Icon src={assetIcon("icon-cloud-upload")} className="h-4 w-4 brightness-0 invert" />
              {importMutation.isPending ? "Importing…" : "Import CSV"}
            </button>

            {importErrors.length > 0 ? (
              <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-red-700">
                {importErrors.map((entry) => (
                  <li key={entry}>{entry}</li>
                ))}
              </ul>
            ) : null}
          </div>
        </section>
      ) : null}

      <section className="card" aria-label="Dataset batches">
        <div className="card-pad pb-0">
          <h2 className="section-title mb-3">Batches</h2>
        </div>
        {batchesQuery.isLoading ? <LoadingState label="Loading batches…" /> : null}
        {batchesQuery.isError ? (
          <div className="p-4">
            <ErrorState error={batchesQuery.error} onRetry={() => batchesQuery.refetch()} />
          </div>
        ) : null}
        {batches.length === 0 && !batchesQuery.isLoading ? (
          <div className="p-4">
            <EmptyState title="No batches" message="No dataset batches have been created yet." />
          </div>
        ) : null}
        {batches.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Label</th>
                  <th scope="col">Seed</th>
                  <th scope="col">Created</th>
                  <th scope="col">Status</th>
                  <th scope="col">Counts</th>
                  {isAdmin ? <th scope="col" className="text-right">Action</th> : null}
                </tr>
              </thead>
              <tbody>
                {batches.map((batch) => (
                  <tr key={batch.id}>
                    <td className="font-medium text-slate-700">{batch.label}</td>
                    <td>{batch.seed}</td>
                    <td className="whitespace-nowrap">{formatDateTime(batch.created_at)}</td>
                    <td>{batch.is_active ? <Badge tone="green">Active</Badge> : <Badge>Inactive</Badge>}</td>
                    <td className="text-xs text-slate-500">{countsSummary(batch.counts)}</td>
                    {isAdmin ? (
                      <td className="text-right">
                        <button
                          type="button"
                          className="btn btn-secondary"
                          disabled={batch.is_active || activateMutation.isPending}
                          onClick={() => activateMutation.mutate(batch.id)}
                        >
                          <Icon src={assetIcon("icon-checklist")} className="h-4 w-4" />
                          Activate
                        </button>
                      </td>
                    ) : null}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>

      <section className="card" aria-label="Analysis runs">
        <div className="card-pad pb-0">
          <h2 className="section-title mb-3">Analysis runs</h2>
        </div>
        {runsQuery.isLoading ? <LoadingState label="Loading analysis runs…" /> : null}
        {runsQuery.isError ? (
          <div className="p-4">
            <ErrorState error={runsQuery.error} onRetry={() => runsQuery.refetch()} />
          </div>
        ) : null}
        {runs.length === 0 && !runsQuery.isLoading ? (
          <div className="p-4">
            <EmptyState
              title="No analysis runs"
              message="No analysis has been run yet."
              icon={assetIcon("icon-trend-chart")}
            />
          </div>
        ) : null}
        {runs.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Status</th>
                  <th scope="col">Rule version</th>
                  <th scope="col">Records scanned</th>
                  <th scope="col">Flags created</th>
                  <th scope="col">DQ findings</th>
                  <th scope="col">Finished</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <tr key={run.id}>
                    <td>
                      <Badge tone={run.status === "completed" ? "green" : "amber"}>
                        {run.status}
                      </Badge>
                    </td>
                    <td>{run.rule_version}</td>
                    <td className="tabular-nums">{formatNumber(run.records_scanned)}</td>
                    <td className="tabular-nums">{formatNumber(run.flags_created)}</td>
                    <td className="tabular-nums">{formatNumber(run.dq_findings_created)}</td>
                    <td className="whitespace-nowrap">{formatDateTime(run.finished_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>
    </div>
  );
}
