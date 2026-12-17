import { NextResponse } from "next/server";
import { checkDatabase } from "../../../lib/db";

export const dynamic = "force-dynamic";

export async function GET() {
  let healthy = false;
  try {
    healthy = await checkDatabase();
  } catch {
    // Do not expose driver diagnostics or database connection strings.
  }
  return NextResponse.json(
    { status: healthy ? "ok" : "error", db: healthy },
    {
      status: healthy ? 200 : 503,
      headers: {
        "Cache-Control": "no-store",
        "X-Devkit-Runtime": process.versions.bun ? "bun" : "node",
      },
    },
  );
}
