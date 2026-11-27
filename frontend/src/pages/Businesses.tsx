import { useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { Badge } from "../components/Badges";
import { Icon } from "../components/Icon";
import { Pagination } from "../components/Pagination";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { apiGet } from "../lib/api";
import { assetIcon } from "../lib/assets";
import { formatMoney, formatNumber, humanize } from "../lib/format";
import type { BusinessListItem, FilterOptions, Paginated } from "../types";

interface Filters {
  search: string;
  sector: string;
  county: string;
  size_category: string;
  status: string;
}

const EMPTY_FILTERS: Filters = {
  search: "",
  sector: "",
  county: "",
  size_category: "",
  status: "",
};

const SORTABLE: { field: string; label: string; numeric?: boolean }[] = [
  { field: "name", label: "Business" },
  { field: "business_ref", label: "Reference" },
  { field: "county", label: "County" },
  { field: "sector", label: "Sector" },
  { field: "registered_on", label: "Registered" },
];

export function BusinessesPage() {
  const navigate = useNavigate();
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [searchInput, setSearchInput] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [sort, setSort] = useState("name");
  const [order, setOrder] = useState<"asc" | "desc">("asc");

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
      sector: filters.sector,
      county: filters.county,
      size_category: filters.size_category,
      status: filters.status,
    }),
    [page, pageSize, sort, order, filters],
  );

  const businessesQuery = useQuery({
    queryKey: ["businesses", query],
    queryFn: () => apiGet<Paginated<BusinessListItem>>("/businesses", query),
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
      setOrder("asc");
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
    setSort("name");
    setOrder("asc");
    setPage(1);
  }

  const data = businessesQuery.data;
  const rows = data?.items ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Businesses</h1>
          <p className="text-sm text-slate-500">
            Browse, search and filter the synthetic business directory.
          </p>
        </div>
      </div>

      <section className="card card-pad" aria-label="Business filters">
        <form onSubmit={handleSearch} className="mb-3 flex flex-wrap gap-2">
          <label className="sr-only" htmlFor="biz-search">
            Search businesses
          </label>
          <input
            id="biz-search"
            type="search"
            className="input max-w-sm"
            placeholder="Search by name, reference or county"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
          />
          <button type="submit" className="btn btn-primary">
            <Icon src={assetIcon("icon-search")} className="h-4 w-4 brightness-0 invert" />
            Search
          </button>
        </form>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="label" htmlFor="biz-sector">
              Sector
            </label>
            <select
              id="biz-sector"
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
            <label className="label" htmlFor="biz-county">
              County
            </label>
            <select
              id="biz-county"
              className="input"
              value={filters.county}
              onChange={(event) => setFilter("county", event.target.value)}
            >
              <option value="">All counties</option>
              {(filtersQuery.data?.counties ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="biz-size">
              Size
            </label>
            <select
              id="biz-size"
              className="input"
              value={filters.size_category}
              onChange={(event) => setFilter("size_category", event.target.value)}
            >
              <option value="">All sizes</option>
              {(filtersQuery.data?.size_categories ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {humanize(option.label)}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="biz-status">
              Status
            </label>
            <select
              id="biz-status"
              className="input"
              value={filters.status}
              onChange={(event) => setFilter("status", event.target.value)}
            >
              <option value="">All statuses</option>
              {(filtersQuery.data?.business_statuses ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {humanize(option.label)}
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

      <section className="card" aria-label="Businesses table">
        {businessesQuery.isLoading ? <LoadingState label="Loading businesses…" /> : null}
        {businessesQuery.isError ? (
          <div className="p-4">
            <ErrorState error={businessesQuery.error} onRetry={() => businessesQuery.refetch()} />
          </div>
        ) : null}

        {data && rows.length === 0 ? (
          <div className="p-4">
            <EmptyState
              title="No businesses"
              message="No businesses match the current filters."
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
                        <th key={column.field} scope="col" aria-sort={ariaSort}>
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
                    <th scope="col">Size</th>
                    <th scope="col">Status</th>
                    <th scope="col" className="text-right">
                      Transactions
                    </th>
                    <th scope="col" className="text-right">
                      Total value
                    </th>
                    <th scope="col" className="text-right">
                      Indicators
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((business) => (
                    <tr
                      key={business.id}
                      className="cursor-pointer"
                      onClick={() => navigate(`/businesses/${business.id}`)}
                    >
                      <td>
                        <Link
                          to={`/businesses/${business.id}`}
                          className="font-medium text-brand-700 hover:underline"
                          onClick={(event) => event.stopPropagation()}
                        >
                          {business.name}
                        </Link>
                        <div className="text-xs text-slate-500">{business.simulated_identifier}</div>
                      </td>
                      <td className="font-mono text-xs">{business.business_ref}</td>
                      <td>{business.county}</td>
                      <td>{business.sector ?? "—"}</td>
                      <td className="whitespace-nowrap">{business.registered_on}</td>
                      <td>{humanize(business.size_category)}</td>
                      <td>
                        <Badge tone={business.status === "active" ? "green" : "slate"}>
                          {humanize(business.status)}
                        </Badge>
                      </td>
                      <td className="text-right tabular-nums">{formatNumber(business.transaction_count)}</td>
                      <td className="text-right tabular-nums">{formatMoney(business.total_value)}</td>
                      <td className="text-right tabular-nums">
                        {business.indicator_count > 0 ? (
                          <Badge tone="amber">{formatNumber(business.indicator_count)}</Badge>
                        ) : (
                          <span className="text-slate-400">0</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {data.meta ? (
              <Pagination
                meta={data.meta}
                busy={businessesQuery.isFetching}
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
