import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import App from "./App";

it("renders the database-backed API health", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: "ok", db: true }),
    }),
  );
  render(<App />);
  expect(await screen.findByText("API: ok")).toBeInTheDocument();
  expect(screen.getByText("Database: connected")).toBeInTheDocument();
  expect(fetch).toHaveBeenCalledWith("/api/health", expect.any(Object));
});

it("reports a failed HTTP response", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false }));
  render(<App />);
  expect(await screen.findByText("API: unavailable")).toBeInTheDocument();
});

it("reports a network failure", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<App />);
  expect(await screen.findByText("API: unavailable")).toBeInTheDocument();
});
