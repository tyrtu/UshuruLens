import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "../lib/api";
import { EmptyState, ErrorState, LoadingState, Spinner } from "./States";

describe("Spinner / LoadingState", () => {
  it("exposes an accessible loading status", () => {
    render(<LoadingState label="Loading flags…" />);
    expect(screen.getAllByRole("status").length).toBeGreaterThan(0);
    expect(screen.getByText("Loading flags…")).toBeInTheDocument();
  });

  it("gives the bare spinner an aria label", () => {
    render(<Spinner />);
    expect(screen.getByLabelText("Loading")).toBeInTheDocument();
  });
});

describe("EmptyState", () => {
  it("renders the title and optional message", () => {
    render(<EmptyState title="No flags" message="Adjust your filters." />);
    expect(screen.getByText("No flags")).toBeInTheDocument();
    expect(screen.getByText("Adjust your filters.")).toBeInTheDocument();
  });
});

describe("ErrorState", () => {
  it("surfaces the API error message and offers a retry", async () => {
    const onRetry = vi.fn();
    render(<ErrorState error={new ApiError(500, "INTERNAL_ERROR", "Boom")} onRetry={onRetry} />);

    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByText("Boom")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("shows an access-denied state without a retry for 403 responses", () => {
    render(<ErrorState error={new ApiError(403, "FORBIDDEN", "nope")} onRetry={vi.fn()} />);

    expect(screen.getByText("Access denied")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
  });

  it("falls back to a generic message for unknown errors", () => {
    render(<ErrorState error={undefined} />);
    expect(screen.getByText("Something went wrong.")).toBeInTheDocument();
  });
});
