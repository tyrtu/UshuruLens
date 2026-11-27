import { useMemo, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Badge } from "../components/Badges";
import { Modal } from "../components/Modal";
import { Pagination } from "../components/Pagination";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { ApiError, apiGet, apiPatch, apiPost } from "../lib/api";
import { useAuth } from "../lib/auth";
import { formatDateTime, humanize } from "../lib/format";
import type { Paginated, Role, UserListItem } from "../types";

interface Filters {
  search: string;
  role: "" | Role;
  is_active: "" | "true" | "false";
}

const EMPTY_FILTERS: Filters = { search: "", role: "", is_active: "" };

const ROLES: Role[] = ["admin", "analyst"];

export function UsersPage() {
  const { user: currentUser } = useAuth();
  const queryClient = useQueryClient();
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [searchInput, setSearchInput] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [deactivateTarget, setDeactivateTarget] = useState<UserListItem | null>(null);
  const [roleTarget, setRoleTarget] = useState<UserListItem | null>(null);
  const [roleValue, setRoleValue] = useState<Role>("analyst");
  const [message, setMessage] = useState<string | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [createForm, setCreateForm] = useState({
    username: "",
    full_name: "",
    email: "",
    role: "analyst" as Role,
    password: "",
    confirm: "",
  });

  const query = useMemo(
    () => ({
      page,
      page_size: pageSize,
      search: filters.search,
      role: filters.role,
      is_active: filters.is_active === "" ? undefined : filters.is_active,
    }),
    [page, pageSize, filters],
  );

  const usersQuery = useQuery({
    queryKey: ["users", query],
    queryFn: () => apiGet<Paginated<UserListItem>>("/users", query),
    placeholderData: (previous) => previous,
  });

  function refresh() {
    queryClient.invalidateQueries({ queryKey: ["users"] });
  }

  const activateMutation = useMutation({
    mutationFn: (id: number) => apiPost<UserListItem>(`/users/${id}/activate`),
    onSuccess: (user) => {
      setMessage(`Reactivated @${user.username}.`);
      refresh();
    },
  });

  const deactivateMutation = useMutation({
    mutationFn: (id: number) => apiPost<UserListItem>(`/users/${id}/deactivate`),
    onSuccess: (user) => {
      setMessage(`Deactivated @${user.username}.`);
      setDeactivateTarget(null);
      refresh();
    },
  });

  const roleMutation = useMutation({
    mutationFn: (input: { id: number; role: Role }) =>
      apiPatch<UserListItem>(`/users/${input.id}/role`, { role: input.role }),
    onSuccess: (user) => {
      setMessage(`Changed @${user.username}'s role to ${user.role}.`);
      setRoleTarget(null);
      refresh();
    },
  });

  const createMutation = useMutation({
    mutationFn: (body: {
      username: string;
      full_name: string;
      email?: string;
      role: Role;
      password: string;
    }) => apiPost<UserListItem>("/users", body),
    onSuccess: (user) => {
      setMessage(`Created @${user.username}.`);
      closeCreate();
      refresh();
    },
  });

  function setFilter<K extends keyof Filters>(key: K, value: Filters[K]) {
    setFilters((current) => ({ ...current, [key]: value }));
    setPage(1);
  }

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFilter("search", searchInput.trim());
  }

  function resetAll() {
    setFilters(EMPTY_FILTERS);
    setSearchInput("");
    setPage(1);
  }

  function openRole(user: UserListItem) {
    setRoleTarget(user);
    setRoleValue(user.role);
    setMessage(null);
  }

  function openCreate() {
    setCreateForm({ username: "", full_name: "", email: "", role: "analyst", password: "", confirm: "" });
    setCreateError(null);
    setMessage(null);
    setCreateOpen(true);
  }

  function closeCreate() {
    setCreateOpen(false);
    setCreateError(null);
  }

  function handleCreateSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (createForm.password.length < 8) {
      setCreateError("Password must be at least 8 characters.");
      return;
    }
    if (createForm.password !== createForm.confirm) {
      setCreateError("Passwords do not match.");
      return;
    }
    setCreateError(null);
    createMutation.mutate({
      username: createForm.username.trim(),
      full_name: createForm.full_name.trim(),
      email: createForm.email.trim() || undefined,
      role: createForm.role,
      password: createForm.password,
    });
  }

  const mutationError = [activateMutation, deactivateMutation, roleMutation].find(
    (mutation) => mutation.error,
  )?.error;
  const mutationMessage =
    mutationError instanceof ApiError
      ? mutationError.message
      : mutationError
        ? "The action failed because the server could not be reached. Check your connection and try again."
        : null;
  const createMutationMessage =
    createMutation.error instanceof ApiError
      ? createMutation.error.message
      : createMutation.error
        ? "Could not create the account."
        : null;

  const data = usersQuery.data;
  const rows = data?.items ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Users</h1>
          <p className="text-sm text-slate-500">
            Provision demo accounts: create accounts, change roles and enable or disable access.
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={openCreate}>
          New user
        </button>
      </div>

      <section className="card card-pad" aria-label="User filters">
        <form onSubmit={handleSearch} className="mb-3 flex flex-wrap gap-2">
          <label className="sr-only" htmlFor="user-search">
            Search users
          </label>
          <input
            id="user-search"
            type="search"
            className="input max-w-sm"
            placeholder="Search by username, name or email"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
          />
          <button type="submit" className="btn btn-primary">
            Search
          </button>
        </form>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className="label" htmlFor="user-role">
              Role
            </label>
            <select
              id="user-role"
              className="input"
              value={filters.role}
              onChange={(event) => setFilter("role", event.target.value as Filters["role"])}
            >
              <option value="">All roles</option>
              {ROLES.map((role) => (
                <option key={role} value={role}>
                  {humanize(role)}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="user-status">
              Status
            </label>
            <select
              id="user-status"
              className="input"
              value={filters.is_active}
              onChange={(event) => setFilter("is_active", event.target.value as Filters["is_active"])}
            >
              <option value="">All statuses</option>
              <option value="true">Active</option>
              <option value="false">Inactive</option>
            </select>
          </div>
          <div className="flex items-end">
            <button type="button" className="btn btn-secondary w-full" onClick={resetAll}>
              Reset
            </button>
          </div>
        </div>
      </section>

      {message ? (
        <p role="status" className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
          {message}
        </p>
      ) : null}
      {mutationMessage ? (
        <p role="alert" className="field-error">
          {mutationMessage}
        </p>
      ) : null}

      <section className="card" aria-label="Users table">
        {usersQuery.isLoading ? <LoadingState label="Loading users…" /> : null}
        {usersQuery.isError ? (
          <div className="p-4">
            <ErrorState error={usersQuery.error} onRetry={() => usersQuery.refetch()} />
          </div>
        ) : null}

        {data && rows.length === 0 ? (
          <div className="p-4">
            <EmptyState title="No users" message="No accounts match the current filters." />
          </div>
        ) : null}

        {data && rows.length > 0 ? (
          <>
            <div className="overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">Username</th>
                    <th scope="col">Name</th>
                    <th scope="col">Email</th>
                    <th scope="col">Role</th>
                    <th scope="col">Status</th>
                    <th scope="col">Last login</th>
                    <th scope="col" className="text-right">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((user) => {
                    const isSelf = currentUser?.id === user.id;
                    const busy =
                      (activateMutation.isPending && activateMutation.variables === user.id) ||
                      (deactivateMutation.isPending && deactivateMutation.variables === user.id);
                    return (
                      <tr key={user.id}>
                        <td className="font-medium text-slate-800">
                          @{user.username}
                          {isSelf ? <span className="ml-2 text-xs text-slate-400">(you)</span> : null}
                        </td>
                        <td>{user.full_name}</td>
                        <td className="text-slate-500">{user.email ?? "—"}</td>
                        <td>
                          <Badge tone={user.role === "admin" ? "violet" : "slate"}>
                            {humanize(user.role)}
                          </Badge>
                        </td>
                        <td>
                          <Badge tone={user.is_active ? "green" : "red"}>
                            {user.is_active ? "Active" : "Inactive"}
                          </Badge>
                        </td>
                        <td className="whitespace-nowrap text-slate-500">
                          {formatDateTime(user.last_login_at)}
                        </td>
                        <td>
                          <div className="flex flex-wrap justify-end gap-2">
                            <button
                              type="button"
                              className="btn btn-secondary"
                              onClick={() => openRole(user)}
                            >
                              Change role
                            </button>
                            {user.is_active ? (
                              <button
                                type="button"
                                className="btn btn-danger"
                                disabled={isSelf || busy}
                                title={isSelf ? "You cannot deactivate your own account" : undefined}
                                onClick={() => {
                                  setMessage(null);
                                  setDeactivateTarget(user);
                                }}
                              >
                                Deactivate
                              </button>
                            ) : (
                              <button
                                type="button"
                                className="btn btn-primary"
                                disabled={busy}
                                onClick={() => {
                                  setMessage(null);
                                  activateMutation.mutate(user.id);
                                }}
                              >
                                Activate
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {data.meta ? (
              <Pagination
                meta={data.meta}
                busy={usersQuery.isFetching}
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

      <Modal
        open={deactivateTarget !== null}
        title="Deactivate account"
        onClose={() => setDeactivateTarget(null)}
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setDeactivateTarget(null)}>
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-danger"
              disabled={deactivateMutation.isPending}
              onClick={() => deactivateTarget && deactivateMutation.mutate(deactivateTarget.id)}
            >
              {deactivateMutation.isPending ? "Deactivating…" : "Deactivate"}
            </button>
          </>
        }
      >
        <p className="text-sm text-slate-700">
          Deactivate <span className="font-semibold">@{deactivateTarget?.username}</span>? They will no
          longer be able to sign in. Existing records are kept, and the account can be reactivated.
        </p>
      </Modal>

      <Modal
        open={roleTarget !== null}
        title="Change role"
        onClose={() => setRoleTarget(null)}
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setRoleTarget(null)}>
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={roleMutation.isPending}
              onClick={() =>
                roleTarget && roleMutation.mutate({ id: roleTarget.id, role: roleValue })
              }
            >
              {roleMutation.isPending ? "Saving…" : "Save role"}
            </button>
          </>
        }
      >
        <div className="space-y-3">
          <p className="text-sm text-slate-700">
            Set the role for <span className="font-semibold">@{roleTarget?.username}</span>.
          </p>
          <div>
            <label className="label" htmlFor="role-select">
              Role
            </label>
            <select
              id="role-select"
              className="input"
              value={roleValue}
              onChange={(event) => setRoleValue(event.target.value as Role)}
            >
              {ROLES.map((role) => (
                <option key={role} value={role}>
                  {humanize(role)}
                </option>
              ))}
            </select>
            <p className="field-hint">
              Administrators can manage users and datasets; analysts can review flags.
            </p>
          </div>
        </div>
      </Modal>

      <Modal
        open={createOpen}
        title="New user"
        onClose={closeCreate}
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={closeCreate}>
              Cancel
            </button>
            <button
              type="submit"
              form="create-user-form"
              className="btn btn-primary"
              disabled={createMutation.isPending}
            >
              {createMutation.isPending ? "Creating…" : "Create user"}
            </button>
          </>
        }
      >
        <form id="create-user-form" className="space-y-3" onSubmit={handleCreateSubmit}>
          <div>
            <label className="label" htmlFor="new-username">
              Username
            </label>
            <input
              id="new-username"
              className="input"
              required
              minLength={3}
              maxLength={60}
              pattern="[A-Za-z0-9._-]+"
              autoComplete="off"
              value={createForm.username}
              onChange={(event) =>
                setCreateForm((form) => ({ ...form, username: event.target.value }))
              }
            />
            <p className="field-hint">Letters, numbers, dot, underscore or hyphen (3–60).</p>
          </div>
          <div>
            <label className="label" htmlFor="new-name">
              Full name
            </label>
            <input
              id="new-name"
              className="input"
              required
              maxLength={120}
              value={createForm.full_name}
              onChange={(event) =>
                setCreateForm((form) => ({ ...form, full_name: event.target.value }))
              }
            />
          </div>
          <div>
            <label className="label" htmlFor="new-email">
              Email <span className="text-slate-400">(optional)</span>
            </label>
            <input
              id="new-email"
              type="email"
              className="input"
              autoComplete="off"
              value={createForm.email}
              onChange={(event) =>
                setCreateForm((form) => ({ ...form, email: event.target.value }))
              }
            />
          </div>
          <div>
            <label className="label" htmlFor="new-role">
              Role
            </label>
            <select
              id="new-role"
              className="input"
              value={createForm.role}
              onChange={(event) =>
                setCreateForm((form) => ({ ...form, role: event.target.value as Role }))
              }
            >
              {ROLES.map((role) => (
                <option key={role} value={role}>
                  {humanize(role)}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="new-password">
                Password
              </label>
              <input
                id="new-password"
                type="password"
                className="input"
                required
                minLength={8}
                maxLength={200}
                autoComplete="new-password"
                value={createForm.password}
                onChange={(event) =>
                  setCreateForm((form) => ({ ...form, password: event.target.value }))
                }
              />
            </div>
            <div>
              <label className="label" htmlFor="new-confirm">
                Confirm password
              </label>
              <input
                id="new-confirm"
                type="password"
                className="input"
                required
                minLength={8}
                maxLength={200}
                autoComplete="new-password"
                value={createForm.confirm}
                onChange={(event) =>
                  setCreateForm((form) => ({ ...form, confirm: event.target.value }))
                }
              />
            </div>
          </div>
          <p className="field-hint">Minimum 8 characters.</p>
          {createError ? (
            <p role="alert" className="field-error">
              {createError}
            </p>
          ) : null}
          {!createError && createMutationMessage ? (
            <p role="alert" className="field-error">
              {createMutationMessage}
            </p>
          ) : null}
        </form>
      </Modal>
    </div>
  );
}
