"use client";

import { useEffect, useState } from "react";

export default function Health() {
  const [status, setStatus] = useState("loading");
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/health", { signal: controller.signal, cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error("API unavailable");
        const data: { status: string; db: boolean } = await response.json();
        setStatus(data.status === "ok" && data.db ? "ok" : "unavailable");
      })
      .catch(() => {
        if (!controller.signal.aborted) setStatus("unavailable");
      });
    return () => controller.abort();
  }, []);
  return <p role="status">API: {status}</p>;
}
