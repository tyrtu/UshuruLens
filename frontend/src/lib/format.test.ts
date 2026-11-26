import { describe, expect, it } from "vitest";

import {
  formatDate,
  formatDateTime,
  formatMoney,
  formatNumber,
  formatPercent,
  humanize,
} from "./format";

describe("formatMoney", () => {
  it("formats decimal strings with thousands separators and a KES prefix", () => {
    expect(formatMoney("125000.00")).toBe("KES 125,000.00");
    expect(formatMoney("1843200000.00")).toBe("KES 1,843,200,000.00");
    expect(formatMoney("0")).toBe("KES 0.00");
    expect(formatMoney(1234.5)).toBe("KES 1,234.50");
  });

  it("keeps the sign for negative amounts", () => {
    expect(formatMoney("-500.50")).toBe("-KES 500.50");
  });

  it("returns an em dash for missing or non-numeric values", () => {
    expect(formatMoney(null)).toBe("—");
    expect(formatMoney(undefined)).toBe("—");
    expect(formatMoney("")).toBe("—");
    expect(formatMoney("not-a-number")).toBe("—");
  });
});

describe("formatPercent", () => {
  it("formats numbers with the requested precision", () => {
    expect(formatPercent(4.8)).toBe("4.8%");
    expect(formatPercent(4.8, 2)).toBe("4.80%");
    expect(formatPercent(0)).toBe("0.0%");
  });

  it("returns an em dash for missing values", () => {
    expect(formatPercent(null)).toBe("—");
    expect(formatPercent(undefined)).toBe("—");
  });
});

describe("formatNumber", () => {
  it("groups thousands", () => {
    expect(formatNumber(10120)).toBe("10,120");
    expect(formatNumber(0)).toBe("0");
  });

  it("returns an em dash for missing values", () => {
    expect(formatNumber(null)).toBe("—");
    expect(formatNumber(undefined)).toBe("—");
  });
});

describe("date formatting", () => {
  it("formats ISO timestamps deterministically in UTC", () => {
    expect(formatDate("2026-04-01T09:15:00Z")).toBe("01 Apr 2026");
    expect(formatDateTime("2026-04-01T09:15:00Z")).toBe("01 Apr 2026, 09:15");
  });

  it("returns an em dash for missing or invalid dates", () => {
    expect(formatDate(null)).toBe("—");
    expect(formatDate(undefined)).toBe("—");
    expect(formatDate("not-a-date")).toBe("—");
    expect(formatDateTime(null)).toBe("—");
  });
});

describe("humanize", () => {
  it("turns enum values into sentence-case labels", () => {
    expect(humanize("IN_REVIEW")).toBe("In review");
    expect(humanize("NEEDS_MORE_INFORMATION")).toBe("Needs more information");
  });

  it("returns an em dash for empty values", () => {
    expect(humanize(null)).toBe("—");
    expect(humanize("")).toBe("—");
  });
});
