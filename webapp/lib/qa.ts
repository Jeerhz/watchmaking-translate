// Automatic QA checks on a translation. They are deterministic string heuristics: cheap,
// explainable, and run on every draft and final text. A flag is a question for the editor
// pass (step "fix"), which decides whether it is a real error or a false alarm.

import { currentDomain } from "./client";
import { splitParagraphs, splitSentences } from "./textnorm";
import { DOMAIN_INFO, LANG_NAME, TERM_SOURCE, type Lang, type Src, type TargetRow, type TermHit } from "./types";

export type Severity = "error" | "warn" | "ok";
export type CheckKind = "terminology" | "figures" | "references" | "structure" | "untranslated" | "typography";

export interface QACheck {
  kind: CheckKind;
  severity: Severity;
  message: string;
  flag?: string; // wording sent to the editor when the check fails
}

const SOURCE_LABEL = TERM_SOURCE;

function norm(text: string): string {
  return text.toLocaleLowerCase().replace(/ß/g, "ss").replace(/[‐‑–—-]/g, " ").replace(/[’']/g, "'").replace(/\s+/g, " ");
}

interface Tok {
  w: string;
  s: number;
  e: number;
}

/** Normalised word tokens with their offsets in the original text. */
function toks(text: string): Tok[] {
  return [...text.matchAll(/[\p{L}\p{N}'’]+/gu)].map((m) => ({ w: norm(m[0]), s: m.index, e: m.index + m[0].length }));
}

function words(text: string): string[] {
  return toks(text).map((t) => t.w);
}

/** Inflection- and compound-tolerant search of a (multi-word) term: every [start, end) match. */
function termSpans(out: Tok[], term: string): [number, number][] {
  const t = words(term);
  const found: [number, number][] = [];
  if (!t.length) return found;
  const stemOf = (w: string) => (w.length >= 6 ? w.slice(0, w.length - 2) : w);
  for (let i = 0; i + t.length <= out.length; i++) {
    let ok = true;
    for (let j = 0; j < t.length && ok; j++) {
      const o = out[i + j].w;
      const st = stemOf(t[j]);
      // the last word may be the head of a German compound (Automatikkaliber ⊃ kaliber)
      ok = j === t.length - 1 ? o.includes(st) : o.startsWith(st);
    }
    if (ok) found.push([out[i].s, out[i + t.length - 1].e]);
  }
  return found;
}

function containsTerm(out: Tok[], term: string): boolean {
  return termSpans(out, term).length > 0;
}

/** Is this termbase hit one the checks enforce? Multi-word terms, and single words with a GMT
 *  house-usage rule (other single words are often ordinary words: "bleu nuit"). */
export function enforced(h: TermHit, lang: Lang): boolean {
  const targets = h[lang];
  return targets.length > 0 && (h.key.includes(" ") || targets[0][2] <= 0);
}

/** What a listed equivalent is, in the words of the domain's prompt: a house rule binds; the
 *  watchmaking termbase is "approved terminology"; in nautism only Skippers usage binds and the
 *  other sources (Wikidata, reference texts, "seen in Skippers") are suggestions. */
export function standing(t: TargetRow): string {
  if (t[2] <= 0 || t[1] === "gmt" || t[1] === "skippers") return "house term";
  return currentDomain() === "watch" ? "approved term" : "suggested term";
}

export interface TermUse {
  hit: TermHit;
  /** preferred = first equivalent used · variant = another listed equivalent · missing = none found */
  status: "preferred" | "variant" | "missing";
  target: string | null;
  spans: [number, number][];
}

/** How each termbase hit is rendered in a translation, with the offsets of the rendering. */
export function termUsage(output: string, lang: Lang, terms: TermHit[]): TermUse[] {
  const out = toks(output);
  return terms
    .filter((h) => h[lang].length)
    .map((h) => {
      for (const [i, t] of h[lang].entries()) {
        const spans = termSpans(out, t[0]);
        if (spans.length) return { hit: h, status: i === 0 ? ("preferred" as const) : ("variant" as const), target: t[0], spans };
      }
      return { hit: h, status: "missing" as const, target: null, spans: [] };
    });
}

const NUMBER = /\d{1,3}(?:[\s  '’.,](?=\d{3}\b)\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?/g;

export function numbers(text: string): string[] {
  return [...text.matchAll(NUMBER)].map((m) => m[0].replace(/\D/g, ""));
}

/** Small numbers a translation may write as words, cardinal and ordinal ("3e place" → "third",
 *  "2e" → "runner-up"). Articles that double as "one" (a, ein, un) are left out, or every lost
 *  1 would pass. German ordinals take any ending (erste, ersten, dritter…). */
const NUMBER_WORDS: Record<Lang, [string, string][]> = {
  en: [
    ["1", "one|first"], ["2", "two|second|runner-up|runners-up"], ["3", "three|third"], ["4", "four|fourth"],
    ["5", "five|fifth"], ["6", "six|sixth"], ["7", "seven|seventh"], ["8", "eight|eighth"], ["9", "nine|ninth"],
    ["10", "ten|tenth"], ["11", "eleven|eleventh"], ["12", "twelve|twelfth"], ["13", "thirteen|thirteenth"],
    ["14", "fourteen|fourteenth"], ["15", "fifteen|fifteenth"], ["16", "sixteen|sixteenth"],
    ["17", "seventeen|seventeenth"], ["18", "eighteen|eighteenth"], ["19", "nineteen|nineteenth"],
    ["20", "twenty|twentieth"], ["30", "thirty|thirtieth"], ["40", "forty|fortieth"], ["50", "fifty|fiftieth"],
    ["100", "hundred|hundredth"],
  ],
  de: [
    ["1", "eins|erste[nrsm]?"], ["2", "zwei|zweite[nrsm]?"], ["3", "drei|dritte[nrsm]?"],
    ["4", "vier|vierte[nrsm]?"], ["5", "fünf|fünfte[nrsm]?"], ["6", "sechs|sechste[nrsm]?"],
    ["7", "sieben|siebte[nrsm]?"], ["8", "acht|achte[nrsm]?"], ["9", "neun|neunte[nrsm]?"],
    ["10", "zehn|zehnte[nrsm]?"], ["11", "elf|elfte[nrsm]?"], ["12", "zwölf|zwölfte[nrsm]?"],
    ["20", "zwanzig|zwanzigste[nrsm]?"], ["100", "hundert|hundertste[nrsm]?"],
  ],
  fr: [
    ["1", "premier|première|premiers|premières"], ["2", "deux|deuxième|second|seconde"], ["3", "trois|troisième"],
    ["4", "quatre|quatrième"], ["5", "cinq|cinquième"], ["6", "six|sixième"], ["7", "sept|septième"],
    ["8", "huit|huitième"], ["9", "neuf|neuvième"], ["10", "dix|dixième"], ["11", "onze|onzième"],
    ["12", "douze|douzième"], ["20", "vingt|vingtième"], ["100", "cent|centième"],
  ],
};
const NUMBER_WORD_RE: Record<Lang, [string, RegExp][]> = Object.fromEntries(
  (Object.keys(NUMBER_WORDS) as Lang[]).map((l) => [l, NUMBER_WORDS[l].map(([n, w]) => [n, new RegExp(`(?<![\\p{L}-])(?:${w})(?![\\p{L}])`, "iu")])]),
) as Record<Lang, [string, RegExp][]>;

/** The numbers a text writes out in words. */
export function wordNumbers(text: string, lang: Lang): string[] {
  return (NUMBER_WORD_RE[lang] ?? []).filter(([, re]) => re.test(text)).map(([n]) => n);
}

/** Ordinals written with digits ("12e", "1er", "2nde", "3rd", "21st"): a translation writes them
 *  its own way ("12.", "12th"), so they are figures, not references to keep verbatim. */
const ORDINAL = /^\d+(?:e|er|re|ère|ème|eme|nd|nde|st|th|rd)$/i;

const REFERENCE = /\b(?=[\w./-]*\d)(?=[\w./-]*[A-Za-z])[A-Za-z0-9][\w./-]*[A-Za-z0-9]\b/g;
/** Function words that give away a sentence left in the source language. */
const TELLS: Record<Src, Set<string>> = {
  fr: new Set(["avec", "dans", "pour", "une", "les", "sur", "qui", "cette", "leur", "sont", "est", "aux", "très"]),
  en: new Set(["the", "and", "with", "of", "is", "are", "this", "that", "which", "from", "its", "has", "for"]),
};

const TYPO: Record<Lang, [RegExp, string][]> = {
  en: [
    [/\bcalibers?\b/i, "“caliber” — GMT writes “calibre”"],
    [/\bcolou?r(?<!colour)\b/i, "American “color” — GMT writes “colour”"],
    [/\bgray\b/i, "“gray” — GMT writes “grey”"],
    [/\bmeters\b/, "“meters” — GMT writes “metres”"],
    [/—/, "em dash — GMT uses a spaced en dash ( – )"],
    [/"/, "straight quotes — GMT uses curly quotes “ ”"],
    [/\d(mm)\b/, "“41mm” — GMT writes “41 mm” with a space"],
    [/\bvph\b/, "“vph” — GMT writes “vibrations per hour”"],
    [/[«»]/, "French guillemets « » left in English text"],
    [/\s[:;!?](\s|$)/, "space before : ; ! ? (French typography)"],
  ],
  de: [
    [/"/, "gerade Anführungszeichen — Hausstil «…» (Deutschland: „…“)"],
    [/«\s|\s»/, "Leerzeichen innerhalb « » (französische Typografie)"],
    [/—/, "Geviertstrich — Hausstil: Halbgeviertstrich mit Leerzeichen ( – )"],
    [/\s[:;!?](\s|$)/, "Leerzeichen vor : ; ! ? (französische Typografie)"],
  ],
  fr: [
    [/"/, "guillemets droits — GMT écrit « … »"],
    [/[“”]/, "guillemets anglais “ ” — GMT écrit « … »"],
    [/«\S|\S»/, "pas d’espace à l’intérieur des guillemets « … »"],
    [/[\p{L}\d»)][;!?]/u, "pas d’espace avant ; ! ? (typographie anglaise)"],
    [/\p{L}:(\s|$)/u, "pas d’espace avant les deux-points (typographie anglaise)"],
    [/—/, "tiret cadratin — GMT utilise le demi-cadratin avec espaces ( – )"],
    [/\d(mm)\b/, "« 41mm » — GMT écrit « 41 mm » avec une espace"],
    [/\b\d{1,3},\d{3}\b/, "milliers séparés par une virgule (format anglais) — GMT écrit 28'800"],
    [/\b\d+\.\d{1,2}\b(?![.\d])/, "point décimal (format anglais) — virgule en français"],
    [/\bo[’']clock\b/i, "« o’clock » laissé en anglais — « à 6 h »"],
  ],
};

/** Watchmaking-only rules, left out in other domains. */
const WATCH_ONLY = /calibre|vibrations per hour/;

/** The house rules of the page's domain: watchmaking's are written for GMT; another domain's
 *  house name replaces GMT's (the checks run in the browser, where the page sets the domain). */
function typoRules(lang: Lang): [RegExp, string][] {
  const domain = currentDomain();
  if (domain === "watch") return TYPO[lang];
  const house = DOMAIN_INFO[domain].published;
  return TYPO[lang].filter(([, l]) => !WATCH_ONLY.test(l)).map(([re, l]) => [re, l.replaceAll("GMT", house)]);
}

export function runQA(source: string, output: string, lang: Lang, terms: TermHit[], swiss = false, src: Src = "fr"): QACheck[] {
  const checks: QACheck[] = [];
  const house = DOMAIN_INFO[currentDomain()].published;
  const outWords = toks(output);

  // 1. terminology — multi-word terms, and single words with a GMT house-usage rule (other
  //    single words are often ordinary French: "bleu nuit", "équilibre la composition")
  for (const h of terms) {
    const targets = h[lang];
    if (!targets.length) continue;
    if (!enforced(h, lang)) continue;
    const used = targets.findIndex((t) => containsTerm(outWords, t[0]));
    const pref = targets[0];
    const prefLabel = `“${pref[0]}” (${SOURCE_LABEL[pref[1]] ?? pref[1]})`;
    if (used === 0) {
      checks.push({ kind: "terminology", severity: "ok", message: `“${h.surface}” → ${prefLabel}` });
    } else if (used > 0 && pref[2] <= 1) {
      const alt = targets[used];
      const message = `“${h.surface}” rendered “${alt[0]}” (${SOURCE_LABEL[alt[1]] ?? alt[1]}), preferred ${prefLabel}`;
      checks.push({ kind: "terminology", severity: "warn", message, flag: `Terminology: ${message}.` });
    } else if (used > 0) {
      checks.push({ kind: "terminology", severity: "ok", message: `“${h.surface}” → “${targets[used][0]}”` });
    } else {
      const message = `“${h.surface}”: ${standing(pref)} ${prefLabel} not found`;
      checks.push({ kind: "terminology", severity: "warn", message, flag: `Terminology: ${message} in the translation.` });
    }
  }

  // 2. figures — every number of the source must survive (format conversions allowed)
  const outNums = new Set([...numbers(output), ...wordNumbers(output, lang)]);
  const missing = [...new Set(numbers(source))].filter((n) => !outNums.has(n));
  if (missing.length) {
    const message = `figures missing or altered: ${missing.join(", ")}`;
    checks.push({ kind: "figures", severity: "error", message, flag: `Figures: ${message} (compared digit by digit, separators ignored).` });
  } else {
    checks.push({ kind: "figures", severity: "ok", message: `all ${new Set(numbers(source)).size} figures preserved` });
  }

  // 3. references, calibres, ™/® marks
  const refs = [...new Set([...source.matchAll(REFERENCE)].map((m) => m[0]))].filter((r) => !/^\d+(h|mm|m|cm|g|ct)$/i.test(r) && !ORDINAL.test(r))
    // English compounds of a number and a word ("18-carat", "70-hour") are not references
    .filter((r) => !(src === "en" && /^\d+(?:[.,]\d+)?-[a-z]+(?:-[a-z]+)*$/.test(r)));
  const lost = refs.filter((r) => !output.includes(r));
  if (lost.length) {
    const message = `references not found verbatim: ${lost.join(", ")}`;
    checks.push({ kind: "references", severity: "error", message, flag: `References: ${message}.` });
  } else if (refs.length) {
    checks.push({ kind: "references", severity: "ok", message: `${refs.length} reference(s) kept verbatim` });
  }
  for (const mark of ["™", "®"]) {
    const a = source.split(mark).length;
    const b = output.split(mark).length;
    if (a !== b) checks.push({ kind: "references", severity: "warn", message: `${mark} count differs (${a - 1} → ${b - 1})`, flag: `References: the ${mark} mark appears ${a - 1}× in the source and ${b - 1}× in the translation.` });
  }

  // 4. structure
  const ps = splitParagraphs(source).length;
  const po = splitParagraphs(output).length;
  if (ps !== po) {
    const message = `${ps} source paragraph(s), ${po} in the translation`;
    checks.push({ kind: "structure", severity: "error", message, flag: `Structure: ${message}; keep one output paragraph per source paragraph.` });
  } else {
    checks.push({ kind: "structure", severity: "ok", message: `${ps} paragraph(s) mirrored` });
  }

  // 5. text left in the source language
  const leftovers = splitParagraphs(output)
    .flatMap(splitSentences)
    .filter((s) => new Set((s.toLowerCase().match(/\p{L}+/gu) ?? []).filter((w) => TELLS[src].has(w))).size >= 3);
  for (const s of leftovers) {
    const message = `sentence looks ${LANG_NAME[src]}: “${s.slice(0, 90)}${s.length > 90 ? "…" : ""}”`;
    checks.push({ kind: "untranslated", severity: "error", message, flag: `Untranslated: ${message}.` });
  }

  // 6. house typography
  for (const [re, label] of typoRules(lang)) {
    const m = output.match(re);
    if (m) checks.push({ kind: "typography", severity: "warn", message: label, flag: `Typography: ${label} (found “${m[0].trim()}”).` });
  }
  const nautic = currentDomain() === "nautic";
  if (lang === "de" && swiss && output.includes("ß")) {
    checks.push(
      nautic
        ? { kind: "typography", severity: "warn", message: `ß — ${house}-Hausstil ss`, flag: `Typography: ${house} prints ss, never ß.` }
        : { kind: "typography", severity: "warn", message: "ß im Schweizer Text", flag: "Typography: Swiss German spelling was requested but the text contains ß." },
    );
  }
  if (lang === "de" && swiss && /[„“]/.test(output)) {
    checks.push({ kind: "typography", severity: "warn", message: `„…“ — ${house}-Hausstil «…»`, flag: `Typography: ${house}'s ${nautic ? "" : "Swiss "}German uses «…» quotes, not „…“.` });
  }
  if (lang === "de" && !swiss && /[«»]/.test(output)) {
    checks.push({ kind: "typography", severity: "warn", message: "« » im Text für Deutschland — „…“", flag: "Typography: German for Germany uses „…“ quotes, not « »." });
  }
  return checks;
}

export function summarize(checks: QACheck[]): { errors: number; warnings: number; passed: number } {
  return {
    errors: checks.filter((c) => c.severity === "error").length,
    warnings: checks.filter((c) => c.severity === "warn").length,
    passed: checks.filter((c) => c.severity === "ok").length,
  };
}
