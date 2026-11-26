import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { OutcomeBadge, SeverityBadge, StatusBadge } from "./Badges";

describe("SeverityBadge", () => {
  it("labels each rule-defined severity", () => {
    render(
      <>
        <SeverityBadge severity="low" />
        <SeverityBadge severity="medium" />
        <SeverityBadge severity="high" />
      </>,
    );
    expect(screen.getByText("Low")).toBeInTheDocument();
    expect(screen.getByText("Medium")).toBeInTheDocument();
    expect(screen.getByText("High")).toBeInTheDocument();
  });

  it("renders an em dash for a missing severity", () => {
    const { container } = render(<SeverityBadge severity={null} />);
    expect(container.textContent).toBe("—");
  });

  it("humanises an unknown severity value", () => {
    render(<SeverityBadge severity="CRITICAL" />);
    expect(screen.getByText("Critical")).toBeInTheDocument();
  });
});

describe("StatusBadge", () => {
  it("maps review statuses to readable labels", () => {
    render(<StatusBadge status="IN_REVIEW" />);
    expect(screen.getByText("In review")).toBeInTheDocument();
  });

  it("treats a missing status as NONE / No flag", () => {
    render(<StatusBadge status={null} />);
    expect(screen.getByText("No flag")).toBeInTheDocument();
  });
});

describe("OutcomeBadge", () => {
  it("maps outcomes to readable labels", () => {
    render(<OutcomeBadge outcome="NEEDS_MORE_INFORMATION" />);
    expect(screen.getByText("Needs more information")).toBeInTheDocument();
  });

  it("renders an em dash when there is no outcome", () => {
    const { container } = render(<OutcomeBadge outcome={null} />);
    expect(container.textContent).toBe("—");
  });
});
