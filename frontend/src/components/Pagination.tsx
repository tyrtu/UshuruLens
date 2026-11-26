import type { PageMeta } from "../types";
import { formatNumber } from "../lib/format";

const PAGE_SIZE_OPTIONS = [10, 25, 50, 100];

export function Pagination({
  meta,
  onPageChange,
  onPageSizeChange,
  busy = false,
}: {
  meta: PageMeta;
  onPageChange: (page: number) => void;
  onPageSizeChange?: (pageSize: number) => void;
  busy?: boolean;
}) {
  const { page, page_size: pageSize, total, pages } = meta;
  const first = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const last = Math.min(page * pageSize, total);
  const canPrevious = page > 1;
  const canNext = page < Math.max(pages, 1);

  return (
    <nav
      aria-label="Pagination"
      className="flex flex-col items-center justify-between gap-3 border-t border-slate-200 px-4 py-3 text-sm text-slate-600 sm:flex-row"
    >
      <p aria-live="polite">
        {total === 0
          ? "No results"
          : `Showing ${formatNumber(first)}–${formatNumber(last)} of ${formatNumber(total)}`}
      </p>

      <div className="flex items-center gap-2">
        {onPageSizeChange ? (
          <label className="flex items-center gap-1">
            <span className="text-slate-500">Rows</span>
            <select
              className="input py-1"
              value={pageSize}
              onChange={(event) => onPageSizeChange(Number(event.target.value))}
              aria-label="Rows per page"
            >
              {PAGE_SIZE_OPTIONS.map((size) => (
                <option key={size} value={size}>
                  {size}
                </option>
              ))}
            </select>
          </label>
        ) : null}

        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => onPageChange(page - 1)}
          disabled={!canPrevious || busy}
        >
          Previous
        </button>
        <span className="tabular-nums text-slate-500">
          Page {formatNumber(page)} of {formatNumber(Math.max(pages, 1))}
        </span>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => onPageChange(page + 1)}
          disabled={!canNext || busy}
        >
          Next
        </button>
      </div>
    </nav>
  );
}
