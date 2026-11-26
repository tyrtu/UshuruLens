import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  ApiError,
  buildQuery,
  clearToken,
  filenameFromDisposition,
  getToken,
  parseErrorResponse,
  request,
  setToken,
  TOKEN_KEY,
  UNAUTHORIZED_EVENT,
  uploadFile,
} from "./api";

describe("token storage helpers", () => {
  beforeEach(() => window.sessionStorage.clear());
  afterEach(() => window.sessionStorage.clear());

  it("round-trips a token through sessionStorage", () => {
    expect(getToken()).toBeNull();
    setToken("abc.def.ghi");
    expect(getToken()).toBe("abc.def.ghi");
    expect(window.sessionStorage.getItem(TOKEN_KEY)).toBe("abc.def.ghi");
  });

  it("clears the token", () => {
    setToken("abc");
    clearToken();
    expect(getToken()).toBeNull();
  });
});

describe("buildQuery", () => {
  it("returns an empty string when there are no params", () => {
    expect(buildQuery()).toBe("");
    expect(buildQuery({})).toBe("");
  });

  it("drops null, undefined and empty-string values", () => {
    expect(buildQuery({ a: null, b: undefined, c: "", d: 1 })).toBe("?d=1");
  });

  it("keeps falsy-but-meaningful values such as false and zero", () => {
    expect(buildQuery({ page: 0, include_closed: false })).toBe("?page=0&include_closed=false");
  });

  it("expands array values into repeated keys and filters empty entries", () => {
    expect(buildQuery({ sector: ["Retail", "Transport"], status: ["OPEN", ""] })).toBe(
      "?sector=Retail&sector=Transport&status=OPEN",
    );
  });

  it("URL-encodes keys and values", () => {
    expect(buildQuery({ q: "Jane & Co" })).toBe("?q=Jane+%26+Co");
  });
});

describe("parseErrorResponse", () => {
  it("prefers the backend error envelope", () => {
    const error = parseErrorResponse(422, {
      error: { code: "VALIDATION_ERROR", message: "amount must be positive", details: { field: "amount" } },
    });
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(422);
    expect(error.code).toBe("VALIDATION_ERROR");
    expect(error.message).toBe("amount must be positive");
    expect(error.details).toEqual({ field: "amount" });
  });

  it("falls back to a status-derived code and message when no envelope is present", () => {
    const error = parseErrorResponse(401, undefined);
    expect(error.code).toBe("UNAUTHENTICATED");
    expect(error.message).toMatch(/session has expired/i);
  });

  it("handles unknown statuses", () => {
    const error = parseErrorResponse(418, {});
    expect(error.code).toBe("HTTP_ERROR");
    expect(error.message).toBe("Request failed with status 418.");
  });
});

describe("filenameFromDisposition", () => {
  it("parses a plain filename", () => {
    expect(filenameFromDisposition('attachment; filename="flags.csv"')).toBe("flags.csv");
  });

  it("parses an RFC 5987 encoded filename", () => {
    expect(filenameFromDisposition("attachment; filename*=UTF-8''flags%20export.csv")).toBe(
      "flags export.csv",
    );
  });

  it("returns null when the header is absent or has no filename", () => {
    expect(filenameFromDisposition(null)).toBeNull();
    expect(filenameFromDisposition("attachment")).toBeNull();
  });
});

describe("request", () => {
  const originalFetch = globalThis.fetch;

  afterEach(() => {
    globalThis.fetch = originalFetch;
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  function jsonResponse(status: number, body: unknown, headers: Record<string, string> = {}) {
    return new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json", ...headers },
    });
  }

  it("parses a successful JSON body and forwards the bearer token", async () => {
    setToken("token-123");
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { ok: true }));
    globalThis.fetch = fetchMock as unknown as typeof fetch;

    const result = await request<{ ok: boolean }>("/flags", { query: { page: 2 } });

    expect(result).toEqual({ ok: true });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/flags?page=2");
    expect(init.method).toBe("GET");
    expect(init.headers.Authorization).toBe("Bearer token-123");
  });

  it("serialises a JSON body and sets the content type for POST", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(201, { id: 1 }));
    globalThis.fetch = fetchMock as unknown as typeof fetch;

    await request("/notes", { method: "POST", body: { text: "hello" } });

    const [, init] = fetchMock.mock.calls[0];
    expect(init.method).toBe("POST");
    expect(init.headers["Content-Type"]).toBe("application/json");
    expect(init.body).toBe(JSON.stringify({ text: "hello" }));
  });

  it("throws a typed ApiError on a non-2xx response", async () => {
    globalThis.fetch = vi
      .fn()
      .mockResolvedValue(jsonResponse(403, { error: { code: "FORBIDDEN", message: "nope" } })) as unknown as typeof fetch;

    await expect(request("/admin")).rejects.toMatchObject({
      name: "ApiError",
      status: 403,
      code: "FORBIDDEN",
      message: "nope",
    });
  });

  it("clears the token and broadcasts on 401", async () => {
    setToken("expired");
    const listener = vi.fn();
    window.addEventListener(UNAUTHORIZED_EVENT, listener);
    globalThis.fetch = vi.fn().mockResolvedValue(jsonResponse(401, {})) as unknown as typeof fetch;

    await expect(request("/auth/me")).rejects.toBeInstanceOf(ApiError);

    expect(getToken()).toBeNull();
    expect(listener).toHaveBeenCalledTimes(1);
    window.removeEventListener(UNAUTHORIZED_EVENT, listener);
  });

  it("treats 204 No Content as success with an undefined body", async () => {
    globalThis.fetch = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 204 })) as unknown as typeof fetch;

    await expect(request("/auth/logout", { method: "POST" })).resolves.toBeUndefined();
  });
});

describe("uploadFile", () => {
  const originalFetch = globalThis.fetch;

  afterEach(() => {
    globalThis.fetch = originalFetch;
    window.sessionStorage.clear();
    vi.restoreAllMocks();
  });

  it("posts multipart data with the bearer token and no explicit content type", async () => {
    setToken("token-upload");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ message: "ok" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    globalThis.fetch = fetchMock as unknown as typeof fetch;

    const file = new File(["record_type\n"], "data.csv", { type: "text/csv" });
    const result = await uploadFile<{ message: string }>("/admin/import-csv", file, {
      confirm: true,
      run_analysis: false,
    });

    expect(result).toEqual({ message: "ok" });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/admin/import-csv");
    expect(init.method).toBe("POST");
    expect(init.headers.Authorization).toBe("Bearer token-upload");
    // The browser must set the multipart boundary, so we never set Content-Type ourselves.
    expect(init.headers["Content-Type"]).toBeUndefined();
    const body = init.body as FormData;
    expect(body).toBeInstanceOf(FormData);
    expect((body.get("file") as File).name).toBe("data.csv");
    expect(body.get("confirm")).toBe("true");
    expect(body.get("run_analysis")).toBe("false");
  });

  it("throws a typed ApiError when the upload is rejected", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: { code: "BAD_REQUEST", message: "invalid", details: [{ row: 2 }] },
        }),
        { status: 400, headers: { "Content-Type": "application/json" } },
      ),
    ) as unknown as typeof fetch;

    await expect(uploadFile("/admin/import-csv", new File(["x"], "x.csv"))).rejects.toMatchObject({
      name: "ApiError",
      status: 400,
      code: "BAD_REQUEST",
    });
  });
});
