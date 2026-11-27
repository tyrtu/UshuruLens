import { useState } from "react";

import { Icon } from "../components/Icon";
import { downloadCsv } from "../lib/api";
import { assetIcon } from "../lib/assets";

interface ExportDefinition {
  title: string;
  description: string;
  path: string;
  filename: string;
}

const EXPORTS: ExportDefinition[] = [
  {
    title: "Transactions",
    description:
      "Filtered transaction records with amounts, sector, channel and flag/review status.",
    path: "/reports/transactions.csv",
    filename: "ushurulens-transactions.csv",
  },
  {
    title: "Flags",
    description: "Flagged records with severity, rule, status, assignee and record reference.",
    path: "/reports/flags.csv",
    filename: "ushurulens-flags.csv",
  },
  {
    title: "Reviews",
    description: "Review status and outcome per flag, including resolution details.",
    path: "/reports/reviews.csv",
    filename: "ushurulens-reviews.csv",
  },
  {
    title: "Data quality",
    description: "Data-quality findings with check code, severity and remediation hints.",
    path: "/reports/data-quality.csv",
    filename: "ushurulens-data-quality.csv",
  },
];

export function ReportsPage() {
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function handleDownload(definition: ExportDefinition) {
    setBusy(definition.path);
    setMessage(null);
    try {
      const filename = await downloadCsv(definition.path, undefined, definition.filename);
      setMessage(`Exported ${filename}`);
    } catch (error) {
      const detail = error instanceof Error && error.message ? ` (${error.message})` : "";
      setMessage(`Export failed${detail}. Please try again.`);
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Reports</h1>
        <p className="text-sm text-slate-500">
          Server-side, formula-injection-safe CSV exports. Each export is recorded in the audit log
          and includes a metadata header with the generation time and applied filters.
        </p>
      </div>

      {message ? (
        <div role="status" className="rounded-md border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700">
          {message}
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {EXPORTS.map((definition) => (
          <section key={definition.path} className="card card-pad">
            <h2 className="section-title">{definition.title}</h2>
            <p className="mt-1 text-sm text-slate-600">{definition.description}</p>
            <button
              type="button"
              className="btn btn-secondary mt-3"
              disabled={busy === definition.path}
              onClick={() => handleDownload(definition)}
            >
              <Icon src={assetIcon("icon-download")} className="h-4 w-4" />
              {busy === definition.path ? "Exporting…" : "Download CSV"}
            </button>
          </section>
        ))}
      </div>

      <p className="text-xs text-slate-500">
        Tip: to export exactly what you were looking at, apply filters on the Transactions, Flags,
        Review Queue or Data Quality pages first.
      </p>
    </div>
  );
}
