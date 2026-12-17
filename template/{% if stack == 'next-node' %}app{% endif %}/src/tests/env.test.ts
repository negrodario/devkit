import { expect, it } from "vitest";
import { databaseUrl } from "../lib/env";

it("uses the published database on the host", () => {
  expect(
    databaseUrl({ DATABASE_URL: "host", DATABASE_URL_CONTAINER: "pod" }),
  ).toBe("host");
});

it("uses pod localhost only when explicitly marked as a container", () => {
  expect(
    databaseUrl({
      DEVKIT_CONTAINER: "1",
      DATABASE_URL: "host",
      DATABASE_URL_CONTAINER: "pod",
    }),
  ).toBe("pod");
});

it("fails closed for missing configuration", () => {
  expect(() => databaseUrl({})).toThrow("Missing DATABASE_URL");
  expect(() =>
    databaseUrl({ DEVKIT_CONTAINER: "1", DATABASE_URL: "host" }),
  ).toThrow("Missing DATABASE_URL_CONTAINER");
});
