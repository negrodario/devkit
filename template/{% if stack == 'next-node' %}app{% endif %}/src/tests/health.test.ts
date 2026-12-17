import { beforeEach, describe, expect, it, vi } from "vitest";
import { checkDatabase } from "../lib/db";
import { GET } from "../app/api/health/route";

vi.mock("../lib/db", () => ({ checkDatabase: vi.fn() }));
beforeEach(() => vi.resetAllMocks());

describe("GET /api/health", () => {
  it("reports a healthy database without caching", async () => {
    vi.mocked(checkDatabase).mockResolvedValue(true);
    const response = await GET();
    expect(response.status).toBe(200);
    expect(response.headers.get("Cache-Control")).toBe("no-store");
    expect(response.headers.get("X-Devkit-Runtime")).toBe(
      process.versions.bun ? "bun" : "node",
    );
    expect(await response.json()).toEqual({ status: "ok", db: true });
  });

  it("reports a failed probe", async () => {
    vi.mocked(checkDatabase).mockResolvedValue(false);
    const response = await GET();
    expect(response.status).toBe(503);
    expect(await response.json()).toEqual({ status: "error", db: false });
  });

  it("does not leak database error details", async () => {
    vi.mocked(checkDatabase).mockRejectedValue(
      new Error("private driver detail"),
    );
    const response = await GET();
    expect(response.status).toBe(503);
    expect(await response.text()).not.toContain("private driver detail");
  });
});
