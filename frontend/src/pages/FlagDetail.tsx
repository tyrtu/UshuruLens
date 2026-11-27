import { useMemo, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Badge, OutcomeBadge, SeverityBadge, StatusBadge } from "../components/Badges";
import { Modal } from "../components/Modal";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { ApiError, apiGet, apiPost } from "../lib/api";
import { useAuth } from "../lib/auth";
import { formatDate, formatDateTime, formatMoney, humanize } from "../lib/format";
import type { FlagDetail, FlagTransition, ReviewOutcome } from "../types";

const OUTCOMES: { value: ReviewOutcome; label: string }[] = [
  { value: "NEEDS_MORE_INFORMATION", label: "Needs more information" },
  { value: "EXPLANATION_RECORDED", label: "Explanation recorded" },
  { value: "DATA_ISSUE", label: "Data issue" },
  { value: "NO_ACTION", label: "No action" },
];

const ACTION_LABELS: Record<FlagTransition, string> = {
  "start-review": "Start review",
  notes: "Add note",
  outcome: "Record outcome",
  resolve: "Resolve",
  dismiss: "Dismiss",
  reopen: "Reopen",
  assign: "Assign",
};

const ACTION_ENDPOINTS: Record<FlagTransition, string> = {
  "start-review": "start-review",
  notes: "notes",
  outcome: "outcome",
  resolve: "resolve",
  dismiss: "dismiss",
  reopen: "reopen",
  assign: "assign",
};

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-800">{children}</dd>
    </div>
  );
}

function RuleMatchList({ detail }: { detail: FlagDetail }) {
  return (
    <ul className="space-y-3">
      {detail.rule_matches.map((match) => (
        <li key={`${match.rule_code}-${match.rule_version}`} className="rounded-lg border border-slate-200 p-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-slate-800">
              {match.rule_code} — {detail.title}
            </span>
            <SeverityBadge severity={match.severity} />
            <span className="text-xs text-slate-400">v{match.rule_version}</span>
          </div>
          <p className="mt-2 text-sm text-slate-600">{match.explanation}</p>
          {Object.keys(match.matched_values ?? {}).length > 0 ? (
            <dl className="mt-2 grid grid-cols-1 gap-x-4 gap-y-1 text-xs sm:grid-cols-2">
              {Object.entries(match.matched_values).map(([key, value]) => (
                <div key={key} className="flex gap-2">
                  <dt className="text-slate-500">{key}:</dt>
                  <dd className="font-mono text-slate-700">{String(value)}</dd>
                </div>
              ))}
            </dl>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

export function FlagDetailPage() {
  const { publicId } = useParams<{ publicId: string }>();
  const { isAdmin } = useAuth();
  const queryClient = useQueryClient();
  const [action, setAction] = useState<FlagTransition | null>(null);
  const [note, setNote] = useState("");
  const [outcome, setOutcome] = useState<ReviewOutcome>("NEEDS_MORE_INFORMATION");
  const [username, setUsername] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const flagQuery = useQuery({
    queryKey: ["flag", publicId],
    queryFn: () => apiGet<FlagDetail>(`/flags/${publicId}`),
    enabled: Boolean(publicId),
  });

  const mutation = useMutation({
    mutationFn: (input: { action: FlagTransition; payload: Record<string, unknown> }) =>
      apiPost<FlagDetail>(`/flags/${publicId}/${ACTION_ENDPOINTS[input.action]}`, input.payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(["flag", publicId], updated);
      queryClient.invalidateQueries({ queryKey: ["flags"] });
      closeAction();
    },
  });

  const events = useMemo(() => {
    const list = [...(flagQuery.data?.review_events ?? [])];
    return list.sort((a, b) => {
      const byDate = new Date(a.created_at).getTime() - new Date(b.created_at).getTime();
      return byDate !== 0 ? byDate : a.id - b.id;
    });
  }, [flagQuery.data]);

  function openAction(next: FlagTransition) {
    setAction(next);
    setNote("");
    setOutcome("NEEDS_MORE_INFORMATION");
    setUsername("");
    setFormError(null);
  }

  function closeAction() {
    setAction(null);
    setFormError(null);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!action) return;
    setFormError(null);

    const trimmed = note.trim();

    if ((action === "notes" || action === "outcome" || action === "resolve") && !trimmed) {
      setFormError("A note is required for this action.");
      return;
    }
    if ((action === "resolve" || action === "dismiss" || action === "reopen") && trimmed.length < 3) {
      setFormError("A reason of at least 3 characters is required.");
      return;
    }
    if (action === "assign" && !username.trim()) {
      setFormError("Enter the username to assign this flag to.");
      return;
    }

    const payload: Record<string, unknown> = {};
    if (action === "notes" || action === "outcome" || action === "resolve") payload.note = trimmed;
    else if (action === "dismiss" || action === "reopen") payload.note = trimmed;
    else if (action === "start-review" && trimmed) payload.note = trimmed;
    if (action === "outcome" || action === "resolve") payload.outcome = outcome;
    if (action === "assign") payload.username = username.trim();

    mutation.mutate({ action, payload });
  }

  if (flagQuery.isLoading) return <LoadingState label="Loading flag…" />;
  if (flagQuery.isError) {
    return <ErrorState error={flagQuery.error} onRetry={() => flagQuery.refetch()} />;
  }

  const flag = flagQuery.data;
  if (!flag) return <EmptyState title="Flag not found" />;

  const transitions = flag.available_transitions ?? [];
  const mutationMessage =
    mutation.error instanceof ApiError
      ? mutation.error.message
      : mutation.error
        ? "The review action failed because the server could not be reached. Check your connection and try again."
        : null;

  return (
    <div className="space-y-5">
      <div>
        <Link to="/review-queue" className="text-sm text-brand-700 hover:underline">
          ← Back to review queue
        </Link>
        <div className="mt-1 flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-bold text-slate-900">{flag.public_id}</h1>
          <StatusBadge status={flag.status} />
          <SeverityBadge severity={flag.severity} />
          {flag.outcome ? <OutcomeBadge outcome={flag.outcome} /> : null}
          <Badge tone="slate">{humanize(flag.scope)} scope</Badge>
        </div>
        <p className="text-sm text-slate-500">{flag.title}</p>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <section className="card card-pad" aria-label="Flag summary">
            <h2 className="section-title mb-3">Summary</h2>
            <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Field label="Record reference">
                {flag.transaction ? (
                  <Link
                    to={`/transactions/${flag.transaction.id}`}
                    className="text-brand-700 hover:underline"
                  >
                    {flag.record_ref}
                  </Link>
                ) : (
                  flag.record_ref
                )}
              </Field>
              <Field label="Record date">{formatDate(flag.occurred_at)}</Field>
              <Field label="Amount">{formatMoney(flag.amount)}</Field>
              <Field label="Business">
                {flag.business ? (
                  <>
                    {flag.business.name}
                    <span className="text-xs text-slate-500"> · {flag.business.business_ref}</span>
                  </>
                ) : (
                  "—"
                )}
              </Field>
              <Field label="Sector">{flag.sector ?? "—"}</Field>
              <Field label="Assigned to">{flag.assigned_to_username ?? "Unassigned"}</Field>
              <Field label="Raised at">{formatDateTime(flag.created_at)}</Field>
              <Field label="Resolved at">{formatDateTime(flag.resolved_at)}</Field>
              {flag.resolved_by_username ? (
                <Field label="Resolved by">{flag.resolved_by_username}</Field>
              ) : null}
            </dl>
            <div className="mt-4">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Rule explanation
              </p>
              <p className="mt-1 text-sm text-slate-700">{flag.explanation}</p>
            </div>
          </section>

          <section className="card card-pad" aria-label="Rule matches">
            <h2 className="section-title mb-3">Rule matches</h2>
            {flag.rule_matches.length === 0 ? (
              <EmptyState title="No rule matches recorded" />
            ) : (
              <RuleMatchList detail={flag} />
            )}
          </section>

          <section className="card card-pad" aria-label="Review history">
            <h2 className="section-title mb-1">Review history</h2>
            <p className="mb-3 text-xs text-slate-500">
              Append-only timeline. History is never deleted.
            </p>
            {events.length === 0 ? (
              <EmptyState title="No review events yet" message="Start a review to begin the trail." />
            ) : (
              <ol className="relative space-y-4 border-l border-slate-200 pl-5">
                {events.map((event) => (
                  <li key={event.id} className="relative">
                    <span
                      aria-hidden="true"
                      className="absolute -left-[1.6rem] top-1 h-2.5 w-2.5 rounded-full bg-brand-500 ring-4 ring-white"
                    />
                    <div className="flex flex-wrap items-center gap-2 text-sm">
                      <span className="font-semibold text-slate-800">{humanize(event.event_type)}</span>
                      <span className="text-xs text-slate-500">{formatDateTime(event.created_at)}</span>
                      <span className="text-xs text-slate-500">by @{event.actor_username}</span>
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-600">
                      {event.from_status && event.to_status && event.from_status !== event.to_status ? (
                        <span>
                          {humanize(event.from_status)} → {humanize(event.to_status)}
                        </span>
                      ) : null}
                      {event.outcome ? <OutcomeBadge outcome={event.outcome} /> : null}
                    </div>
                    {event.note ? (
                      <p className="mt-1 whitespace-pre-wrap text-sm text-slate-600">{event.note}</p>
                    ) : null}
                  </li>
                ))}
              </ol>
            )}
          </section>
        </div>

        <div className="space-y-5">
          <section className="card card-pad" aria-label="Review actions">
            <h2 className="section-title mb-1">Review actions</h2>
            <p className="mb-3 text-xs text-slate-500">
              Available actions reflect your role and the flag&apos;s current state.
            </p>
            {transitions.length === 0 ? (
              <p className="rounded-md border border-slate-200 bg-slate-50 px-3 py-3 text-sm text-slate-600">
                No actions available for this flag in its current state
                {isAdmin ? "." : ". Administrators can reopen closed flags."}
              </p>
            ) : (
              <div className="flex flex-col gap-2">
                {transitions.map((transition) => (
                  <button
                    key={transition}
                    type="button"
                    className={`btn ${
                      transition === "dismiss" || transition === "reopen"
                        ? "btn-danger"
                        : transition === "resolve"
                          ? "btn-primary"
                          : "btn-secondary"
                    }`}
                    onClick={() => openAction(transition)}
                  >
                    {ACTION_LABELS[transition]}
                  </button>
                ))}
              </div>
            )}

            {mutationMessage && !action ? (
              <p role="alert" className="field-error mt-3">
                {mutationMessage}
              </p>
            ) : null}
          </section>

          <section className="card card-pad" aria-label="Provenance">
            <h2 className="section-title mb-2">Note</h2>
            <p className="text-xs text-slate-500">
              Flags are illustrative indicators produced by deterministic rules on synthetic data.
              They are not evidence of wrongdoing and not a compliance assessment.
            </p>
          </section>
        </div>
      </div>

      <Modal
        open={action !== null}
        title={action ? ACTION_LABELS[action] : ""}
        onClose={closeAction}
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={closeAction}>
              Cancel
            </button>
            <button type="submit" form="review-action-form" className="btn btn-primary" disabled={mutation.isPending}>
              {mutation.isPending ? "Saving…" : "Confirm"}
            </button>
          </>
        }
      >
        <form id="review-action-form" className="space-y-4" onSubmit={handleSubmit}>
          {action === "assign" ? (
            <div>
              <label className="label" htmlFor="assign-user">
                Username
              </label>
              <input
                id="assign-user"
                className="input"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                placeholder="e.g. analyst"
              />
              <p className="field-hint">Assign the flag to an active demo user.</p>
            </div>
          ) : null}

          {action === "outcome" || action === "resolve" ? (
            <div>
              <label className="label" htmlFor="outcome">
                Outcome
              </label>
              <select
                id="outcome"
                className="input"
                value={outcome}
                onChange={(event) => setOutcome(event.target.value as ReviewOutcome)}
              >
                {OUTCOMES.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          ) : null}

          {action !== "assign" ? (
            <div>
              <label className="label" htmlFor="note">
                {action === "start-review" ? "Note (optional)" : "Note / reason"}
              </label>
              <textarea
                id="note"
                className="input min-h-[96px]"
                value={note}
                onChange={(event) => setNote(event.target.value)}
                maxLength={2000}
                aria-required={
                  action === "notes" || action === "outcome" || action === "resolve" || undefined
                }
              />
              {action === "resolve" || action === "dismiss" || action === "reopen" ? (
                <p className="field-hint">A reason of at least 3 characters is required.</p>
              ) : null}
            </div>
          ) : null}

          {formError ? (
            <p role="alert" className="field-error">
              {formError}
            </p>
          ) : null}
          {mutationMessage ? (
            <p role="alert" className="field-error">
              {mutationMessage}
            </p>
          ) : null}
        </form>
      </Modal>
    </div>
  );
}
