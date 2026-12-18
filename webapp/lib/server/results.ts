// The private results page: the translators' ratings from the shared store, what they mean, and
// what to do about them. Every sentence is derived from the saved ratings by the fixed rules
// below; no model writes it.

import { candidateLabel, type Judgment } from "../candidates";
import { DOMAIN_INFO, domainOf, pairName, type Domain, type StoreEvent } from "../types";
import { getEngine } from "./engine";
import { listEvents } from "./store";

type J = StoreEvent & Judgment;

/** The system the desk proposes; every reading is about it. */
const MAIN = "claude";
const REF = "gmt";
/** Claude asked only "Translate this to German:": what the desk's engineering is measured against */
const PLAIN = "plain";
/** ratings per direction before a first reading, and before a decision */
export const FIRST = 10;
export const ENOUGH = 30;
const DAYS = 7;

const isTest = (rater: string) => /^\s*test\b/i.test(rater);
const words = (t: string) => (t.trim() ? t.trim().split(/\s+/).length : 0);
const mean = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
/** "Skippers’", "GMT’s" */
const own = (name: string) => (name.endsWith("s") ? `${name}’` : `${name}’s`);
const pairKey = (e: object): string => {
  const { pair, lang } = e as { pair?: unknown; lang?: unknown };
  return typeof pair === "string" ? pair : `fr>${String(lang)}`;
};

export interface SystemScore {
  id: string;
  label: string;
  n: number;
  score: number | null;
  low: number | null;
  high: number | null;
  best: number;
  seen: number;
  major: number;
  minor: number;
  majorPer1k: number | null;
}

export interface Marked {
  at: string;
  rater: string;
  pair: string;
  system: string;
  severity: "minor" | "major";
  before: string;
  text: string;
  after: string;
}

export interface Note {
  at: string;
  rater: string;
  pair: string;
  system: string;
  text: string;
}

export interface Direction {
  pair: string;
  name: string;
  ratings: number;
  raters: string[];
  systems: SystemScore[];
  /** desk minus published text, same passage and rater */
  gap: { n: number; delta: number; lo: number | null; hi: number | null } | null;
  /** desk minus Claude with a plain prompt, same passage and rater */
  baseline: { n: number; delta: number; lo: number | null; hi: number | null } | null;
  /** comparisons run on the Compare page in the last days, and ratings saved in that time */
  compared: number;
  rated: number;
  verdict: string;
  reading: string[];
}

export interface Action {
  priority: "Now" | "Next" | "Later";
  what: string;
  why: string;
}

/** One translation of one comparison, with what the desk's own checks found in it. */
export interface Compared {
  pair: string;
  lang: string;
  system: string;
  label: string;
  /** the translation; null for comparisons run before texts were kept */
  text: string | null;
  found: number;
  repaired: number;
  kinds: string[];
  flags: number;
  problems: { span: string; category: string; severity: string; explanation: string }[];
  score: number | null;
  rated: boolean;
}

export interface Comparison {
  id: string;
  at: string;
  by: string | null;
  words: number;
  source: string | null;
  /** the magazine passages it was run on: certain when recorded, otherwise those of the same length */
  passages: { id: string; label: string; source: string; published: { lang: string; text: string }[] }[];
  certain: boolean;
  usd: number;
  items: Compared[];
}

export interface Results {
  domain: Domain;
  comparisons: Comparison[];
  total: number;
  tests: number;
  last: string | null;
  days: number;
  directions: Direction[];
  actions: Action[];
  marked: Marked[];
  notes: Note[];
  ratings: J[];
}

function systemsOf(js: J[], domain: Domain): SystemScore[] {
  const ids = [...new Set(js.flatMap((j) => j.candidates.map((c) => c.system)))];
  return ids
    .map((id) => {
      const seen = js.filter((j) => j.candidates.some((c) => c.system === id));
      const scored = seen.flatMap((j) => j.candidates.filter((c) => c.system === id && typeof c.score === "number"));
      const scores = scored.map((c) => c.score as number);
      const count = (severity: string) => scored.reduce((n, c) => n + c.spans.filter((s) => s.severity === severity).length, 0);
      const w = scored.reduce((n, c) => n + words(c.text), 0);
      return {
        id,
        label: candidateLabel(id, domain),
        n: scores.length,
        score: scores.length ? mean(scores) : null,
        low: scores.length ? Math.min(...scores) : null,
        high: scores.length ? Math.max(...scores) : null,
        // a "best" ticked when the translation was shown alone was no choice
        best: seen.filter((j) => j.candidates.length > 1 && j.best === id).length,
        seen: seen.filter((j) => j.candidates.length > 1).length,
        major: count("major"),
        minor: count("minor"),
        majorPer1k: w ? (count("major") / w) * 1000 : null,
      };
    })
    .sort((a, b) => (b.score ?? -1) - (a.score ?? -1));
}

function gapOf(js: J[], other: string = REF): Direction["gap"] {
  const d = js.flatMap((j) => {
    const a = j.candidates.find((c) => c.system === MAIN)?.score;
    const b = j.candidates.find((c) => c.system === other)?.score;
    return typeof a === "number" && typeof b === "number" ? [a - b] : [];
  });
  if (!d.length) return null;
  const m = mean(d);
  if (d.length < FIRST) return { n: d.length, delta: m, lo: null, hi: null };
  const sd = Math.sqrt(d.reduce((s, x) => s + (x - m) ** 2, 0) / (d.length - 1));
  // 95 % interval of a paired mean (Student's t, rounded up)
  const half = ((d.length < 15 ? 2.27 : d.length < ENOUGH ? 2.15 : 2.05) * sd) / Math.sqrt(d.length);
  return { n: d.length, delta: m, lo: m - half, hi: m + half };
}

/** What a mean score says, on the scale raters see (50 needs real editing, 100 publishable as is). */
const band = (score: number) =>
  score >= 90
    ? "publishable almost as it is"
    : score >= 75
      ? "usable after light editing"
      : score >= 50
        ? "usable, but it needs real editing"
        : "not usable without rewriting";

function read(d: Omit<Direction, "verdict" | "reading">, domain: Domain): { verdict: string; reading: string[] } {
  const published = DOMAIN_INFO[domain].published;
  const main = d.systems.find((s) => s.id === MAIN);
  if (!main || main.score === null) {
    return { verdict: "No rating yet: nothing can be concluded about quality.", reading: [] };
  }
  const how = main.n >= ENOUGH ? "" : main.n >= FIRST ? " (early result)" : " (first impression only)";
  const reading = [
    `The desk’s translation scores ${main.score.toFixed(0)} out of 100 on average over ${plural(main.n, "passage")}${main.n > 1 ? ` (from ${main.low} to ${main.high})` : ""}.`,
  ];
  const g = d.gap;
  if (!g) reading.push(`It was never rated beside ${own(published)} published text, so there is no yardstick: one rater’s 70 can be another’s 85.`);
  else if (g.lo === null || g.hi === null) {
    const side = Math.abs(g.delta) < 0.5 ? `level with ${own(published)} published text` : `${Math.abs(g.delta).toFixed(0)} points ${g.delta > 0 ? "above" : "below"} ${own(published)} published text`;
    reading.push(`On ${plural(g.n, "passage")} rated side by side it is ${side}. That is too few to tell a real gap from chance.`);
  } else if (g.lo > 0 || g.hi < 0) {
    reading.push(
      `It is ${Math.abs(g.delta).toFixed(0)} points ${g.delta > 0 ? "above" : "below"} ${own(published)} published text over ${g.n} passages (95 % interval ${g.lo.toFixed(0)} to ${g.hi.toFixed(0)}). The gap is unlikely to be chance.`,
    );
  } else {
    reading.push(`Over ${g.n} passages it cannot be told apart from ${own(published)} published text (difference ${g.delta.toFixed(0)}, 95 % interval ${g.lo.toFixed(0)} to ${g.hi.toFixed(0)}).`);
  }
  const b = d.baseline;
  if (b) {
    const side = (x: number) => (Math.abs(x) < 0.5 ? "level with" : `${Math.abs(x).toFixed(0)} points ${x > 0 ? "above" : "below"}`);
    reading.push(
      b.lo === null || b.hi === null
        ? `Against Claude with a plain “Translate this” prompt it is ${side(b.delta)} on ${plural(b.n, "passage")}: too few to say what the desk’s terms, examples, style guide and editor add.`
        : b.lo > 0 || b.hi < 0
          ? `Against Claude with a plain “Translate this” prompt it is ${side(b.delta)} over ${b.n} passages (95 % interval ${b.lo.toFixed(0)} to ${b.hi.toFixed(0)}): that is what the desk’s terms, examples, style guide and editor add.`
          : `Over ${b.n} passages it cannot be told apart from Claude with a plain “Translate this” prompt (difference ${b.delta.toFixed(0)}, 95 % interval ${b.lo.toFixed(0)} to ${b.hi.toFixed(0)}).`,
    );
  }
  reading.push(
    main.major
      ? `Raters marked ${plural(main.major, "major error")} and ${main.minor} minor in it, or ${main.majorPer1k!.toFixed(1)} major per 1,000 words.`
      : main.minor
        ? `Raters marked no major error in it, and ${main.minor} minor.`
        : "Raters marked no error in it.",
  );
  if (d.raters.length === 1) reading.push(`All ratings come from one person (${d.raters[0]}): they show that person’s taste as much as quality.`);
  return { verdict: `The desk’s translation is ${band(main.score)}${how}.`, reading };
}

/** "French → German" first: the direction the magazine publishes. */
const rank = (pair: string) => ["fr>de", "fr>en", "en>de", "en>fr"].indexOf(pair);

function recommend(dirs: Direction[], js: J[], marked: Marked[], notes: Note[], domain: Domain): Action[] {
  const out: Action[] = [];
  const { magazine, published } = DOMAIN_INFO[domain];
  const first = dirs[0];

  const unrated = Math.max(0, first.compared - first.rated);
  if (unrated > 0) {
    out.push({
      priority: "Now",
      what: `Ask who ran the unrated ${first.name} comparisons, and have them click “Save my judgment”.`,
      why: `${plural(first.compared, "comparison")} in the last ${DAYS} days, ${first.rated} rated. Unsaved scores are lost when the tab closes.`,
    });
  }
  for (const d of dirs) {
    const main = d.systems.find((s) => s.id === MAIN);
    const n = main?.n ?? 0;
    if (n >= ENOUGH || (n === 0 && d !== first)) continue;
    const goal = n < FIRST ? FIRST : ENOUGH;
    out.push({
      priority: d === first ? "Now" : "Later",
      what: `Collect ${goal - n} more ${d.name} ratings, starting from “Load a ${magazine} passage”.`,
      why: `${n} so far. ${FIRST} give a first reading and ${ENOUGH} are enough to decide on. A loaded passage brings ${own(published)} own text when it exists, which gives the yardstick.`,
    });
  }
  const majors = marked.filter((m) => m.system === MAIN && m.severity === "major");
  if (majors.length) {
    out.push({
      priority: "Now",
      what: `Go through the ${plural(majors.length, "major error")} below and turn each wrong term into a house term, each wrong turn of phrase into a style rule.`,
      why: "The termbase is the part of the desk with a measured effect: a listed term gets used.",
    });
  }
  if (notes.length) {
    out.push({ priority: "Next", what: `Read the ${plural(notes.length, "note")} raters left and answer each one.`, why: "Notes hold the rules a score cannot express." });
  }
  const silent = js.filter((j) => j.candidates.some((c) => c.system === MAIN && typeof c.score === "number" && c.score < 70 && !c.spans.length && !c.note.trim()));
  if (silent.length) {
    out.push({
      priority: "Next",
      what: "Ask raters to mark the wording they dislike whenever they score under 70.",
      why: `${plural(silent.length, "low score")} came without any error marked or note, so nothing can be corrected from ${silent.length === 1 ? "it" : "them"}.`,
    });
  }
  const weakRef = js.filter((j) => j.candidates.some((c) => c.system === REF && typeof c.score === "number" && c.score < 60));
  if (weakRef.length) {
    out.push({
      priority: "Next",
      what: `Check ${plural(weakRef.length, "passage")} where ${own(published)} published text scored under 60.`,
      why: "The passage may have been damaged when it was extracted from the PDF (a headline inside a sentence, for example). A damaged yardstick flatters the desk.",
    });
  }
  if (first.ratings >= FIRST && first.raters.length === 1) {
    out.push({ priority: "Next", what: `Have a second person rate ${FIRST} of the same ${first.name} passages.`, why: "With one rater, taste and quality cannot be separated." });
  }
  for (const d of dirs) {
    const main = d.systems.find((s) => s.id === MAIN);
    if (!main || main.score === null || main.n < ENOUGH) continue;
    out.push(
      main.score >= 75
        ? { priority: "Next", what: `Use the desk for ${d.name} drafts on real articles, with a proofreader before print.`, why: `${main.score.toFixed(0)} out of 100 over ${main.n} passages.` }
        : { priority: "Now", what: `Keep full human editing on ${d.name}, and work on the errors below before using it on real articles.`, why: `${main.score.toFixed(0)} out of 100 over ${main.n} passages.` },
    );
  }
  const order = { Now: 0, Next: 1, Later: 2 };
  return out.sort((a, b) => order[a.priority] - order[b.priority]);
}

type R = StoreEvent & {
  words: number;
  lang: string;
  src?: string;
  system: string;
  variant?: string | null;
  usd?: number;
  comparison?: string;
  by?: string | null;
  sample?: string | null;
  source?: string;
  final?: string;
  problems?: Compared["problems"];
  diagnosed?: number;
  applied?: number;
  byCategory?: Record<string, number>;
  qaFinal?: { errors?: number; warnings?: number };
};

type Passage = { id: string; fr?: string; en?: string; de?: string };
const passages = (domain: Domain): Passage[] => {
  try {
    return (getEngine(domain).bundle.samples ?? []) as Passage[];
  } catch {
    return []; // the comparisons are still listed, without their passage
  }
};
/** "skippers:101:p78:69" → "Skippers 101, p. 78" */
const passageLabel = (id: string, domain: Domain) => {
  const [, issue, page] = id.split(":");
  return `${DOMAIN_INFO[domain].magazine} ${issue}, p. ${(page ?? "").replace(/^p/, "")}`;
};

/** Every comparison run on the Compare page, newest first. Older runs carry no comparison id:
 *  those of the same length within ten minutes are one comparison. */
function comparisonsOf(runs: R[], js: J[], domain: Domain): Comparison[] {
  const all = runs.length ? passages(domain) : [];
  const groups: R[][] = [];
  for (const r of runs) {
    const g = groups.find((x) =>
      r.comparison || x[0].comparison
        ? x[0].comparison === r.comparison
        : x[0].words === r.words && (x[0].src ?? "fr") === (r.src ?? "fr") && Date.parse(r.at) - Date.parse(x[0].at) < 600_000,
    );
    if (g) g.push(r);
    else groups.push([r]);
  }
  return groups
    .map((g): Comparison => {
      const r0 = g[0];
      const src = (r0.src ?? "fr") as "fr" | "en";
      const source = r0.source ?? null;
      const found = r0.comparison ? all.filter((p) => p.id === r0.sample) : all.filter((p) => words(p[src] ?? "") === r0.words);
      return {
        id: r0.id,
        at: r0.at,
        by: r0.by ?? null,
        words: r0.words,
        source,
        certain: Boolean(r0.comparison),
        passages: found.map((p) => ({
          id: p.id,
          label: passageLabel(p.id, domain),
          source: p[src] ?? "",
          published: (["de", "en", "fr"] as const).filter((l) => l !== src && p[l]?.trim()).map((l) => ({ lang: l, text: p[l] as string })),
        })),
        usd: g.reduce((s, r) => s + (r.usd ?? 0), 0),
        items: g
          .map((r): Compared => {
            const id = r.variant ?? r.system;
            const j = js.find((x) => {
              const wait = Date.parse(x.at) - Date.parse(r.at);
              return pairKey(x) === pairKey(r) && wait >= 0 && wait < 6 * 3_600_000 && (r.source ? x.source === r.source : words(x.source) === r.words);
            });
            return {
              pair: pairKey(r),
              lang: r.lang,
              system: id,
              label: candidateLabel(id, domain),
              text: r.final ?? null,
              found: r.diagnosed ?? 0,
              repaired: r.applied ?? 0,
              kinds: Object.entries(r.byCategory ?? {}).filter(([, n]) => n > 0).map(([k]) => k),
              flags: (r.qaFinal?.errors ?? 0) + (r.qaFinal?.warnings ?? 0),
              problems: r.problems ?? [],
              score: j?.candidates.find((c) => c.system === id)?.score ?? null,
              rated: Boolean(j),
            };
          })
          .sort((a, b) => rank(a.pair) - rank(b.pair)),
      };
    })
    .reverse();
}

export async function results(domain: Domain): Promise<Results> {
  const [allJ, allR] = await Promise.all([listEvents("judgment") as Promise<J[]>, listEvents("run")]);
  const inDomain = allJ.filter((j) => domainOf(j.domain) === domain && Array.isArray(j.candidates));
  const js = inDomain.filter((j) => !isTest(j.rater));
  const since = new Date(Date.now() - DAYS * 86_400_000).toISOString();
  const runs = allR.filter((r) => domainOf(r.domain) === domain && r.origin === "compare" && r.system === MAIN && !r.variant && r.at >= since);

  const marked: Marked[] = [];
  const notes: Note[] = [];
  for (const j of js) {
    for (const c of j.candidates) {
      const at = { at: j.at, rater: j.rater, pair: pairKey(j), system: c.system };
      for (const s of c.spans) {
        const from = Math.max(0, s.start - 70);
        marked.push({
          ...at,
          severity: s.severity,
          before: (from ? "…" : "") + c.text.slice(from, s.start),
          text: c.text.slice(s.start, s.end),
          after: c.text.slice(s.end, s.end + 70) + (s.end + 70 < c.text.length ? "…" : ""),
        });
      }
      if (c.note.trim()) notes.push({ ...at, text: c.note.trim() });
    }
  }
  marked.sort((a, b) => (a.severity === b.severity ? b.at.localeCompare(a.at) : a.severity === "major" ? -1 : 1));
  notes.reverse();

  const pairs = [...new Set(["fr>de", "fr>en", ...js.map(pairKey)])].sort((a, b) => rank(a) - rank(b));
  const directions = pairs.map((pair): Direction => {
    const mine = js.filter((j) => pairKey(j) === pair);
    const base = {
      pair,
      name: pairName(pair),
      ratings: mine.length,
      raters: [...new Set(mine.map((j) => j.rater))].sort(),
      systems: systemsOf(mine, domain),
      gap: gapOf(mine),
      baseline: gapOf(mine, PLAIN),
      compared: runs.filter((r) => pairKey(r) === pair).length,
      rated: mine.filter((j) => j.at >= since).length,
    };
    return { ...base, ...read(base, domain) };
  });

  return {
    domain,
    comparisons: comparisonsOf(allR.filter((r) => domainOf(r.domain) === domain && r.origin === "compare") as R[], inDomain, domain),
    total: js.length,
    tests: inDomain.length - js.length,
    last: js.at(-1)?.at ?? null,
    days: DAYS,
    directions,
    actions: recommend(directions, js, marked, notes, domain),
    marked,
    notes,
    ratings: [...js].reverse(),
  };
}

/** What the automatic tests said before any rating (docs/nautic.md, docs/results.md). */
export const AUTOMATIC: Record<Domain, { test: string; result: string; meaning: string }[]> = {
  nautic: [
    {
      test: "Termbase on or off, 40 French → German passages",
      result: "Skippers’ own terms used 91 times out of 93 with it, 78 without",
      meaning: "The termbase clearly helps. Correcting it is the surest way to improve the desk, and a wrong entry does real harm.",
    },
    {
      test: "Claude models, same 40 passages",
      result: "Against Opus 5.5: Sonnet 5.5 −1.6, Haiku 5.5 −2.3, Fable 5.2 level (chrF, closeness to Skippers’ wording)",
      meaning: "Keep Opus 5.5. The cheaper models are measurably further from Skippers’ German.",
    },
    {
      test: "DeepL alone, same 40 passages",
      result: "−1.2 chrF, and 85 of 93 house terms",
      meaning: "Further from Skippers’ wording and weaker on its terms. DeepL is switched off at the moment, its quota being used up.",
    },
    {
      test: "Examples, style guide, higher effort, one at a time",
      result: "No measurable difference",
      meaning: "This automatic score has reached its limit: Skippers rewrites freely, so closeness to its text is not quality. Only the translators’ ratings can guide the next changes.",
    },
  ],
  watch: [
    {
      test: "Claude against DeepL customised for GMT, 271 English and 255 German passages",
      result: "Level on overall quality (COMET-22 84.7 / 84.8 and 81.5 / 82.0). Approved terms: Claude 94.5 % and 97.0 %, DeepL 91.5 % and 93.6 %",
      meaning: "Claude for terminology, DeepL for price.",
    },
    {
      test: "Editor on a Claude draft, 80 passages",
      result: "No measurable gain, for 70–95 % more than the draft’s cost",
      meaning: "Whether the editor is worth keeping on Claude’s drafts is for the translators’ ratings to settle.",
    },
  ],
};
