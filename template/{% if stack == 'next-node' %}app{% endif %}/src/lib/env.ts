export function databaseUrl(
  env: Record<string, string | undefined> = process.env,
): string {
  const key =
    env.DEVKIT_CONTAINER === "1" ? "DATABASE_URL_CONTAINER" : "DATABASE_URL";
  const value = env[key];
  if (!value) throw new Error(`Missing ${key}`);
  return value;
}
