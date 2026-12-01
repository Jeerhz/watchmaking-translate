// Held-out magazine passages with the published translations, for blind comparison:
// GMT Magazine 97–98 (watchmaking, EN and DE), Skippers 101 (nautism, DE only).

import { getEngine } from "@/lib/server/engine";
import { domainOf } from "@/lib/types";

export const runtime = "nodejs";

export async function GET(req: Request): Promise<Response> {
  return Response.json(getEngine(domainOf(new URL(req.url).searchParams.get("domain"))).bundle.samples ?? []);
}
