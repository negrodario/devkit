import { useEffect, useState } from "react";
import type { components } from "./api/schema";

type Health = components["schemas"]["Health"];

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/health", { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error("API unavailable");
        return (await response.json()) as Health;
      })
      .then(setHealth)
      .catch((error: unknown) => {
        if (!(error instanceof DOMException && error.name === "AbortError")) {
          setFailed(true);
        }
      });
    return () => controller.abort();
  }, []);

  return (
    <main>
      <h1>React + Django</h1>
      <p role="status">
        API: {failed ? "unavailable" : (health?.status ?? "loading")}
      </p>
      {health && <p>Database: {health.db ? "connected" : "unavailable"}</p>}
    </main>
  );
}
