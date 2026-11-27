import type { ReactNode } from "react";

import { Icon } from "./Icon";
import { assetStatus } from "../lib/assets";
import type { ReviewStatus, Severity } from "../types";
import { humanize } from "../lib/format";

type Tone = "slate" | "brand" | "amber" | "green" | "red" | "violet";

const TONES: Record<Tone, string> = {
  slate: "bg-slate-100 text-slate-700 ring-slate-200",
  brand: "bg-brand-50 text-brand-700 ring-brand-200",
  amber: "bg-amber-50 text-amber-800 ring-amber-200",
  green: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  red: "bg-red-50 text-red-700 ring-red-200",
  violet: "bg-violet-50 text-violet-700 ring-violet-200",
};

export function Badge({
  tone = "slate",
  children,
  title,
  icon,
}: {
  tone?: Tone;
  children: ReactNode;
  title?: string;
  icon?: string;
}) {
  return (
    <span
      title={title}
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${TONES[tone]}`}
    >
      {icon ? <Icon src={icon} className="h-3.5 w-3.5" /> : null}
      {children}
    </span>
  );
}

const SEVERITY_TONES: Record<string, Tone> = {
  low: "green",
  medium: "amber",
  high: "red",
};

const SEVERITY_LABELS: Record<string, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
};

const SEVERITY_ICONS: Record<string, string> = {
  low: assetStatus("status-icon-success"),
  medium: assetStatus("status-icon-warning"),
  high: assetStatus("status-icon-error"),
};

/** Rule-defined severity (an indicator, not a measure of wrongdoing). */
export function SeverityBadge({ severity }: { severity: Severity | string | null | undefined }) {
  if (!severity) return <span className="text-slate-400">—</span>;
  const key = String(severity).toLowerCase();
  return (
    <Badge
      tone={SEVERITY_TONES[key] ?? "slate"}
      title={`Rule-defined severity: ${key}`}
      icon={SEVERITY_ICONS[key]}
    >
      {SEVERITY_LABELS[key] ?? humanize(String(severity))}
    </Badge>
  );
}

const STATUS_TONES: Record<string, Tone> = {
  OPEN: "brand",
  IN_REVIEW: "amber",
  RESOLVED: "green",
  DISMISSED: "slate",
  NONE: "slate",
};

const STATUS_LABELS: Record<string, string> = {
  OPEN: "Open",
  IN_REVIEW: "In review",
  RESOLVED: "Resolved",
  DISMISSED: "Dismissed",
  NONE: "No flag",
};

const STATUS_ICONS: Record<string, string> = {
  OPEN: assetStatus("status-icon-info"),
  IN_REVIEW: assetStatus("status-icon-help"),
  RESOLVED: assetStatus("status-icon-success"),
};

export function StatusBadge({ status }: { status: ReviewStatus | string | null | undefined }) {
  const key = status ? String(status) : "NONE";
  return (
    <Badge tone={STATUS_TONES[key] ?? "slate"} icon={STATUS_ICONS[key]}>
      {STATUS_LABELS[key] ?? humanize(key)}
    </Badge>
  );
}

const OUTCOME_LABELS: Record<string, string> = {
  NEEDS_MORE_INFORMATION: "Needs more information",
  EXPLANATION_RECORDED: "Explanation recorded",
  DATA_ISSUE: "Data issue",
  NO_ACTION: "No action",
};

export function OutcomeBadge({ outcome }: { outcome: string | null | undefined }) {
  if (!outcome) return <span className="text-slate-400">—</span>;
  return <Badge tone="violet">{OUTCOME_LABELS[outcome] ?? humanize(outcome)}</Badge>;
}
