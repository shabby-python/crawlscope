import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { apiFetch, ApiError, setToken } from "./api-client";

describe("apiFetch", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("attaches the Authorization header when a token is set", async () => {
    setToken("test-token-123");
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ email: "a@b.com" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    await apiFetch("/auth/me");

    const [, options] = fetchMock.mock.calls[0]!;
    expect(options.headers.Authorization).toBe("Bearer test-token-123");
  });

  it("omits the Authorization header when no token is set", async () => {
    setToken(null);
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({}) });
    vi.stubGlobal("fetch", fetchMock);

    await apiFetch("/health");

    const [, options] = fetchMock.mock.calls[0]!;
    expect(options.headers.Authorization).toBeUndefined();
  });

  it("throws an ApiError with the backend's error envelope on failure", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ error: { code: "DUPLICATE_FILE", message: "Already uploaded." } }),
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiFetch("/uploads/1/files", { method: "POST" })).rejects.toMatchObject({
      code: "DUPLICATE_FILE",
      message: "Already uploaded.",
      status: 409,
    });
  });

  it("ApiError is an instance of Error", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
      json: async () => ({ error: { code: "INTERNAL", message: "Boom" } }),
    });
    vi.stubGlobal("fetch", fetchMock);

    try {
      await apiFetch("/x");
      expect.fail("should have thrown");
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError);
      expect(err).toBeInstanceOf(Error);
    }
  });

  it("serializes query parameters, skipping undefined values", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({}) });
    vi.stubGlobal("fetch", fetchMock);

    await apiFetch("/projects/1/log-events", { query: { page: 1, crawler_name: undefined, status_code: 404 } });

    const [url] = fetchMock.mock.calls[0]!;
    expect(url).toContain("page=1");
    expect(url).toContain("status_code=404");
    expect(url).not.toContain("crawler_name");
  });
});
