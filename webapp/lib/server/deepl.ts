// DeepL customised for GMT (docs/deepl-system.md): EN-GB / DE-CH, the GMT glossary (terms GMT's
// own translations render consistently), the GMT English style rule list or inline house rules
// for German, the remaining watchmaking termbase hits as one-term instructions, and the
// preceding paragraph as context (free, not translated). Setup is created by
// `trad_gmt.mt.deepl.setup` and exported to deepl-setup.json.

import setup from "@/lib/deepl-setup.json";
import { findTerms } from "@/lib/server/engine";
import type { Domain, Lang, Src } from "@/lib/types";

const KEY = process.env.DEEPL_API_KEY ?? "";
const BASE = KEY.endsWith(":fx") ? "https://api-free.deepl.com" : "https://api.deepl.com";
const HARD: Record<Lang, Set<string>> = { en: new Set(setup.hard.en), de: new Set(setup.hard.de), fr: new Set() };
const WATCH = new Set(setup.watch_words);

export const DEEPL = {
  configured: Boolean(KEY),
  label: "DeepL · GMT glossary + house style",
  plan: KEY.endsWith(":fx") ? "free" : "pro",
};

/** Below this many characters left, DeepL is switched off: a passage costs a few thousand. */
const RESERVE = 5000;
const USAGE_TTL_MS = 10 * 60 * 1000;
let usage: { at: number; used: number; limit: number } | null = null;

export type DeepLStatus = { available: boolean; reason: string | null; used: number | null; limit: number | null };

function statusOf({ used, limit }: { used: number; limit: number }): DeepLStatus {
  if (limit - used >= RESERVE) return { available: true, reason: null, used, limit };
  const fmt = (n: number) => n.toLocaleString("en");
  return { available: false, reason: `DeepL’s character quota is used up (${fmt(used)} of ${fmt(limit)})`, used, limit };
}

/** Whether DeepL can take a passage: /v2/usage (costs no characters), checked every ten minutes.
 * If the check itself fails, DeepL stays available and a 456 on translation switches it off. */
export async function deeplStatus(): Promise<DeepLStatus> {
  if (!KEY) return { available: false, reason: "DeepL is not set up", used: null, limit: null };
  if (!usage || Date.now() - usage.at > USAGE_TTL_MS) {
    try {
      const res = await fetch(`${BASE}/v2/usage`, { headers: { authorization: `DeepL-Auth-Key ${KEY}` }, cache: "no-store" });
      if (res.ok) {
        const d = (await res.json()) as { character_count: number; character_limit: number };
        usage = { at: Date.now(), used: d.character_count, limit: d.character_limit };
      }
    } catch {}
  }
  return usage ? statusOf(usage) : { available: true, reason: null, used: null, limit: null };
}

/** EN common nouns lower-case; German nouns keep their capital. */
function caseFor(tgt: string, lang: Lang): string {
  return lang === "en" && /^[A-Z][a-z]/.test(tgt) && !/^(Arabic|Roman|Maltese|Gregorian|Swiss|GMT|Geneva)/.test(tgt)
    ? tgt[0].toLowerCase() + tgt.slice(1)
    : tgt;
}

/** Watchmaking termbase hits the glossary does not cover, as one-term instructions (≤ limit). */
export function softInstructions(
  source: string,
  lang: Lang,
  swiss: boolean,
  limit = 5,
  src: Src = "fr",
  domain: Domain = "watch",
  drop: ReadonlySet<string> = new Set(),
): string[] {
  const out: string[] = [];
  for (const h of findTerms(source, lang, 30, src, domain)) {
    // words the desk pruned as ordinary in this text ("basé" is not a berth here) are not imposed
    if (drop.has(h.key)) continue;
    const fr = h.term.toLowerCase();
    if (domain === "watch" && (HARD[lang].has(fr) || HARD[lang].has(h.surface.toLowerCase()))) continue;
    // everyday words are left to DeepL: one-word terms pass only if they are watchmaking words
    // (French source) or carry a GMT house rule (English source). For nautism only renderings
    // found in Skippers are imposed, whatever the length of the term: DeepL applies an
    // instruction every time, and the other sources list German the magazine does not print
    // ("en cours de route" → "in Fahrt"). Skippers' minority renderings stay: without them
    // DeepL lost 8 of 93 house terms on 40 passages (Segeltrimmer, J-Class, Wertung, Lauf)
    if (domain === "nautic" && h[lang][0][2] > 1) continue;
    const oneWordOk = domain === "nautic" || (src === "fr" ? WATCH.has(fr) : h[lang][0][2] <= 0);
    if (!fr.includes(" ") && !oneWordOk) continue;
    let tgt = caseFor(h[lang][0][0], lang);
    // dictionary headwords are capitalised ("Phases de lune"); GMT house terms keep their own case
    if (lang === "fr" && h[lang][0][2] > 0 && /^\p{Lu}\p{Ll}/u.test(tgt)) tgt = tgt[0].toLowerCase() + tgt.slice(1);
    if (lang === "de" && swiss) tgt = tgt.replace(/ß/g, "ss");
    out.push(`Translate '${h.surface}' as '${tgt}'.`);
    if (out.length === limit) break;
  }
  return out;
}

export interface DeepLRequest {
  body: Record<string, unknown>;
  soft: string[];
}

const TARGET_CODE = (lang: Lang, swiss: boolean): string => (lang === "en" ? "EN-GB" : lang === "fr" ? "FR" : swiss ? "DE-CH" : "DE-DE");

/** Skippers' German is standard German vocabulary in Swiss-style spelling: ss, «…» quotes,
 *  thousands with a space from five digits (24 000, but 1950). DeepL's DE-CH variant adds Swiss
 *  number formats Skippers never prints (1.60 m, 20’000), so nautism asks for DE-DE and converts
 *  its spelling here (same chrF on 30 Skippers passages, no decimal points left). */
export function skippersSpelling(text: string): string {
  return text
    .replace(/ß/g, "ss")
    .replace(/„/g, "«")
    .replace(/“/g, "»")
    .replace(/‚/g, "‹")
    .replace(/‘/g, "›")
    .replace(/(?<![\d.,’'])\d{1,3}(?:[.’']\d{3})+(?![\d.,’']*\d)/g, (m) => {
      const d = m.replace(/[.’']/g, "");
      return d.length < 5 ? d : d.replace(/\B(?=(\d{3})+$)/g, " ");
    });
}

/** English source: the GMT glossary and style list exist for French → English / German only, so
 *  DeepL gets what was measured to matter most there, the surrounding paragraphs as context, plus
 *  the termbase's French equivalents as one-term instructions. German gets context only, as for
 *  a French source. Not measured yet in this direction. */
function buildFromEnglish(source: string, lang: Lang, swiss: boolean, context: string | null): DeepLRequest {
  const soft = lang === "fr" ? softInstructions(source, lang, swiss, 5, "en") : [];
  return plain(source, "EN", lang, swiss, context, soft);
}

/** Nautism: no DeepL glossary or style list exists for Skippers yet, so DeepL gets the
 *  surrounding paragraphs and up to five term instructions from the nautical termbase, in
 *  every direction. German is Skippers' German whatever the client asks (no Swiss option). */
function buildNautic(source: string, lang: Lang, context: string | null, src: Src, drop: ReadonlySet<string>): DeepLRequest {
  // German: standard German (DE-DE), converted to Skippers' spelling afterwards; term
  // instructions already in that spelling
  const soft = softInstructions(source, lang, true, 5, src, "nautic", drop);
  return plain(source, src === "en" ? "EN" : "FR", lang, false, context, soft);
}

function plain(source: string, from: string, lang: Lang, swiss: boolean, context: string | null, soft: string[]): DeepLRequest {
  const body: Record<string, unknown> = {
    text: [source],
    source_lang: from,
    target_lang: TARGET_CODE(lang, swiss),
    model_type: "quality_optimized",
    preserve_formatting: true,
    formality: "prefer_more",
    show_billed_characters: true,
  };
  if (soft.length) body.custom_instructions = soft;
  if (context) body.context = context;
  return { body, soft };
}

/** `dropTerms`: termbase keys pruned as ordinary words in this text. Used for nautism only: the
 *  watchmaking instructions already skip everyday words and stay as they were measured. */
export function buildRequest(
  source: string,
  lang: Lang,
  swiss: boolean,
  context: string | null,
  src: Src = "fr",
  domain: Domain = "watch",
  dropTerms: string[] = [],
): DeepLRequest {
  if (domain === "nautic") return buildNautic(source, lang, context, src, new Set(dropTerms));
  if (src === "en") return buildFromEnglish(source, lang, swiss, context);
  const soft = lang === "en" ? softInstructions(source, lang, swiss) : [];
  const body: Record<string, unknown> = {
    text: [source],
    source_lang: "FR",
    target_lang: TARGET_CODE(lang, swiss),
    model_type: "quality_optimized",
    preserve_formatting: true,
    formality: "prefer_more",
    glossary_id: setup.glossary_id,
    show_billed_characters: true,
  };
  // Measured on GMT Magazine (docs/translation-systems.md): English gains from the style list and
  // soft terms; German inline rules cost 0.7 COMET, so German gets glossary + context only.
  if (lang === "en") {
    if (setup.style_en) body.style_id = setup.style_en;
    const instr = setup.style_en ? soft : [...setup.rules.en, ...soft];
    if (instr.length) body.custom_instructions = instr.slice(0, 10);
  }
  if (context) body.context = context;
  return { body, soft };
}

export async function translateDeepL(req: DeepLRequest, signal: AbortSignal): Promise<{ text: string; billed: number }> {
  const res = await fetch(`${BASE}/v2/translate`, {
    method: "POST",
    headers: { "content-type": "application/json", authorization: `DeepL-Auth-Key ${KEY}` },
    body: JSON.stringify(req.body),
    signal,
  });
  if (res.status === 456) {
    usage = { at: Date.now(), used: usage?.limit ?? 1, limit: usage?.limit ?? 1 };
    throw new Error("DeepL’s character quota is used up.");
  }
  if (!res.ok) throw new Error(`DeepL error ${res.status}: ${(await res.text()).slice(0, 200)}`);
  const data = (await res.json()) as { translations: { text: string; billed_characters?: number }[] };
  return { text: data.translations[0].text, billed: data.translations[0].billed_characters ?? 0 };
}
