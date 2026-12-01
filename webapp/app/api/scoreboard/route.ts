// The scoreboard's numbers, aggregated from the shared store on every request.

import { scoreboard } from "@/lib/server/scoreboard";
import { STORE } from "@/lib/server/store";
import { domainOf } from "@/lib/types";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function GET(req: Request): Promise<Response> {
  if (!STORE.configured) return Response.json({ error: "store not configured" }, { status: 503 });
  return Response.json(await scoreboard(domainOf(new URL(req.url).searchParams.get("domain"))), { headers: { "cache-control": "no-store" } });
}
