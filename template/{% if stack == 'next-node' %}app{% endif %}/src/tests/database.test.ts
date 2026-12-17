import { afterAll, expect, it } from "vitest";
import { checkDatabase, closeDatabase, countNotes } from "../lib/db";

afterAll(closeDatabase);

it("executes SELECT 1 against PostgreSQL through the chosen ORM", async () => {
  expect(await checkDatabase()).toBe(true);
});

it("can query the migrated notes table", async () => {
  expect(await countNotes()).toBeGreaterThanOrEqual(0);
});
