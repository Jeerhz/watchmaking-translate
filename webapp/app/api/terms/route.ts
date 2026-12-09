// Term pruning: one cheap Claude call that removes termbase matches which are ordinary words in
// this text ("approche", "soleil"), before any prompt, check or highlight uses them.
// (WMT25 terminology task: the best document-level system let the model pick the relevant
// glossary entries first; soft, relevant terms beat hard enforcement of every match.)

import Anthropic from "@anthropic-ai/sdk";
import { findTerms } from "@/lib/server/engine";
import { PRUNE_SCHEMA, PRUNE_SCHEMA_PARAGRAPHS, PRUNE_SYSTEM, pruneUser } from "@/lib/server/prompts";
import { paragraphSpans, splitParagraphs } from "@/lib/textnorm";
import { domainOf, isSrc, type DroppedIn, type Src, type Usage } from "@/lib/types";

export const runtime = "nodejs";
export const maxDuration = 120;

const MODEL = "claude-opus-5-5";
// the key is ANTHROPIC_API_KEY (Vercel) or CLAUDE_API_KEY (the name used in the local .env)
const client = new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY ?? process.env.CLAUDE_API_KEY });

export interface PruneResult {
  drop: { key: string; surface: string; reason: string }[];
  /** matches that are ordinary words in some paragraphs only: DeepL, which gets term
   *  instructions per paragraph, leaves them out there; nothing else changes */
  dropIn: DroppedIn[];
  usage: Usage | null;
  system: string;
  user: string;
}

export async function POST(req: Request): Promise<Response> {
  const body = (await req.json()) as { text?: string; src?: string; domain?: string };
  const lang: Src = isSrc(body.src) ? body.src : "fr";
  const domain = domainOf(body.domain);
  const { text } = body;
  if (typeof text !== "string" || !text.trim()) return Response.json({ error: "text required" }, { status: 400 });
  const src = text.slice(0, 40_000);
  const hits = findTerms(src, null, 150, lang, domain);
  const system = PRUNE_SYSTEM(lang, domain);
  const empty: PruneResult = { drop: [], dropIn: [], usage: null, system, user: "" };
  if (!hits.length) return Response.json(empty);
  // the paragraphs each match is in (those of splitParagraphs, as runs and DeepL requests use)
  const spans = paragraphSpans(src);
  const where = hits.map((h) => [...new Set(h.spans.map(([s]) => spans.findIndex(([a, b]) => s >= a && s < b)).filter((i) => i >= 0))].sort((a, b) => a - b));
  const several = where.some((w) => w.length > 1);
  const user = pruneUser(src, hits, lang, several ? { texts: splitParagraphs(src), where } : undefined);
  const started = Date.now();
  try {
    const message = await client.messages.create(
      {
        model: MODEL,
        max_tokens: 8000,
        thinking: { type: "adaptive" },
        system,
        messages: [{ role: "user", content: user }],
        output_config: { effort: "low", format: { type: "json_schema", schema: several ? PRUNE_SCHEMA_PARAGRAPHS : PRUNE_SCHEMA } },
      },
      { signal: req.signal },
    );
    const raw = message.content.flatMap((b) => (b.type === "text" ? [b.text] : [])).join("");
    const parsed = JSON.parse(raw) as { drop: { n: number; reason: string; paragraphs?: number[] }[] };
    const drop: PruneResult["drop"] = [];
    const dropIn: DroppedIn[] = [];
    for (const d of parsed.drop) {
      const h = hits[d.n - 1];
      if (!h) continue;
      const mine = where[d.n - 1];
      const some = [...new Set((d.paragraphs ?? []).map((p) => p - 1))].filter((p) => mine.includes(p));
      if (some.length && some.length < mine.length) dropIn.push({ key: h.key, surface: h.surface, reason: d.reason, paragraphs: some.sort((a, b) => a - b) });
      else drop.push({ key: h.key, surface: h.surface, reason: d.reason });
    }
    const u = message.usage;
    const result: PruneResult = {
      drop,
      dropIn,
      system,
      user,
      usage: {
        input: u.input_tokens,
        output: u.output_tokens,
        cacheRead: u.cache_read_input_tokens ?? 0,
        cacheWrite: u.cache_creation_input_tokens ?? 0,
        ms: Date.now() - started,
        model: message.model,
      },
    };
    return Response.json(result);
  } catch (err) {
    // pruning is an optimisation: on failure the run continues with every match
    return Response.json({ ...empty, user, error: err instanceof Error ? err.message : "pruning failed" });
  }
}
