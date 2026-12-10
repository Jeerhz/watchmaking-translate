"use client";

// The Translator: one system per run, read and edited paragraph by paragraph.
// Comparing systems lives on the home page; what each component contributes, on /scoreboard.

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { cost, pruneTerms, setDomain } from "@/lib/client";
import { DOMAIN_INFO, LANG_NAME, SOURCES, TARGETS, langLabel, perLang, type Analysis, type Domain, type DroppedIn, type Effort, type Lang, type Src } from "@/lib/types";
import { storageKey } from "./Compare";
import AlignedGrid from "./AlignedGrid";
import AnalysisPanel, { type Dropped } from "./AnalysisPanel";
import LangColumn from "./LangColumn";
import { emptyRun, runLanguage, SYSTEMS, worksFrom, type LangRun, type SystemId } from "./run";

const SAMPLES_FR: Record<string, string> = {
  "Novelty review": `La nouvelle référence se distingue par un boîtier de 39 mm en or gris 18 carats, dont la lunette lisse et les cornes facettées dialoguent avec un cadran guilloché bleu nuit. À 6 h, une petite seconde décentrée équilibre la composition, tandis que l’indication de la phase de lune occupe le haut du cadran.

Animée par un calibre manufacture à remontage automatique, la montre bat à 28 800 alt/h (4 Hz) et offre une réserve de marche de 70 heures. Son spiral en silicium et son échappement à ancre suisse la rendent insensible aux champs magnétiques. Un fond saphir dévoile la masse oscillante en or rose, décorée de Côtes de Genève.

Étanche à 50 m, elle est présentée sur un bracelet en alligator et sera produite en série limitée de 150 exemplaires, au prix de 38 500 francs suisses.`,
  "Haute horlogerie feature": `Dans l’atelier des complications, chaque mouvement à répétition minutes passe entre les mains d’un seul horloger, du premier assemblage au réglage final des timbres. Il faut parfois plusieurs semaines pour obtenir la sonorité recherchée : un son clair, puissant, dont la résonance se prolonge sans jamais se brouiller.

Le tourbillon, inventé par Abraham-Louis Breguet en 1801, compense les effets de la gravité sur l’organe réglant en faisant tourner la cage de l’échappement sur elle-même, en général une fois par minute. Ici, la cage en titane ne pèse que 0,3 gramme. Les ponts, anglés et polis à la main, laissent apparaître le rouage à travers un cadran squeletté.`,
};

const SAMPLES_EN: Record<string, string> = {
  "Novelty review": `The new reference stands out with its 39 mm case in 18-carat white gold, whose smooth bezel and faceted lugs set off a midnight-blue guilloché dial. At 6 o’clock, an off-centre small seconds balances the composition, while the moon-phase display occupies the top of the dial.

Driven by a self-winding in-house calibre, the watch beats at 28,800 vibrations per hour (4 Hz) and offers a 70-hour power reserve. Its silicon balance spring and Swiss lever escapement make it impervious to magnetic fields. A sapphire caseback reveals the rose gold oscillating weight, decorated with Côtes de Genève.

Water-resistant to 50 metres, it comes on an alligator strap and will be produced in a limited edition of 150 pieces, priced at CHF 38,500.`,
  "Haute horlogerie feature": `In the complications workshop, each minute repeater movement passes through the hands of a single watchmaker, from first assembly to the final tuning of the gongs. It can take several weeks to obtain the sound he is looking for: clear and powerful, with a resonance that lingers without ever blurring.

The tourbillon, invented by Abraham-Louis Breguet in 1801, compensates for the effects of gravity on the regulating organ by rotating the escapement carriage on itself, generally once a minute. Here, the titanium carriage weighs just 0.3 grams. The bridges, bevelled and polished by hand, reveal the going train through an openworked dial.`,
};

const NAUTIC_FR: Record<string, string> = {
  "Boat test": `Long de 12,40 m pour 4,10 m de largeur, ce nouveau croiseur rapide affiche un déplacement lège de 7,2 tonnes et un tirant d’eau de 2,30 m avec sa quille en T. Son plan de voilure associe une grand-voile à corne de 62 m² et un génois sur enrouleur de 45 m².

Au près, par 14 nœuds de vent réel, le bateau remonte à 40° du vent apparent et file 7,5 nœuds sans effort à la barre. Dès que l’on abat, le gennaker gréé sur le bout-dehors le propulse au-delà de 11 nœuds au portant. Le cockpit, protégé par une capote, regroupe tous les winchs et bloqueurs à portée du barreur.

En version standard, il est proposé à partir de 395 000 euros hors taxes, avec un moteur diesel de 40 ch en saildrive.`,
  "Race report": `La flotte s’est élancée samedi matin devant Genève dans une petite brise de nord-est. Les multicoques ont rapidement pris la tête, enchaînant les virements de bord le long de la rive suisse pour échapper au courant.

À la bouée au vent, le leader a contourné la marque avec moins de deux minutes d’avance avant d’envoyer son code zéro pour le bord de retour. La nuit tombée, le vent a molli et plusieurs équipages ont dû empanner sans cesse pour aller chercher la risée.

Chez les monocoques, la victoire en temps compensé est restée indécise jusqu’à la ligne d’arrivée, franchie peu après minuit.`,
};

const NAUTIC_EN: Record<string, string> = {
  "Boat test": `At 12.40 m long with a 4.10 m beam, this new fast cruiser has a light displacement of 7.2 tonnes and a 2.30 m draught with her T-keel. Her sail plan combines a 62 m² square-top mainsail with a 45 m² furling genoa.

Upwind, in 14 knots of true wind, the boat points at 40° to the apparent wind and makes 7.5 knots with a light helm. As soon as she bears away, the gennaker set on the bowsprit drives her beyond 11 knots downwind. The cockpit, sheltered by a sprayhood, brings every winch and clutch within the helmsman’s reach.

In standard trim, she is offered from €395,000 excluding VAT, with a 40 hp diesel engine on a saildrive.`,
  "Race report": `The fleet set off on Saturday morning off Geneva in a light north-easterly breeze. The multihulls quickly took the lead, tacking again and again along the Swiss shore to stay out of the current.

At the windward mark, the leader rounded with less than two minutes in hand before hoisting the code zero for the return leg. After nightfall the wind eased and several crews had to gybe repeatedly in search of a puff.

Among the monohulls, victory on corrected time remained undecided until the finish line, crossed shortly after midnight.`,
};
const SAMPLES: Record<Domain, Record<Src, Record<string, string>>> = {
  watch: { fr: SAMPLES_FR, en: SAMPLES_EN },
  nautic: { fr: NAUTIC_FR, en: NAUTIC_EN },
};
const firstSample = (o: Record<string, string>) => Object.values(o)[0];
const DRAFT_KEY: Record<Src, string> = { fr: "gmt-desk-draft", en: "gmt-desk-draft-en" };
const SRC_KEY = "gmt-desk-source";

/** How hard Claude thinks: fast for a first read, or thorough for the text that will be printed. */
type Preset = "quick" | "publication";
const PRESETS: Record<Preset, { label: string; effort: Effort; help: string }> = {
  quick: { label: "Quick draft", effort: "high", help: "Less thinking by the editor: faster, for a first read" },
  publication: { label: "Publication", effort: "xhigh", help: "More thinking by the editor: slower, for copy that will be printed" },
};
const EDITED: SystemId[] = ["claude", "deepl-claude", "fusion", "claude-legacy"];

export default function Desk({ domain = "watch" }: { domain?: Domain }) {
  setDomain(domain);
  const info = DOMAIN_INFO[domain];
  const samples = SAMPLES[domain];
  const draftKey = (s: Src) => storageKey(DRAFT_KEY[s], domain);
  const srcKey = storageKey(SRC_KEY, domain);
  const router = useRouter();
  const [src, setSrc] = useState<Src>("fr");
  const [text, setText] = useState(firstSample(samples.fr));
  const [ready, setReady] = useState(false); // saved text restored: from here on, changes are saved
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [analysing, setAnalysing] = useState(false);
  const [preset, setPreset] = useState<Preset>("publication");
  const [system, setSystem] = useState<SystemId>("deepl-claude"); // DeepL drafts, Claude edits; Claude alone when DeepL is not set up
  const [swissChoice, setSwiss] = useState(true); // GMT prints Swiss German
  // nautism: no option, always Skippers' own German (its spelling: ss, «…»)
  const swiss = domain === "nautic" || swissChoice;
  const [runs, setRuns] = useState<Record<Lang, LangRun>>(perLang(() => emptyRun()));
  const [editing, setEditing] = useState<Record<Lang, boolean>>(perLang(() => false));
  const [have, setHave] = useState<{ deepl: boolean; open: boolean }>({ deepl: false, open: false });
  const [deeplOff, setDeeplOff] = useState<string | null>(null); // set up, but no characters left
  const [ran, setRan] = useState<{ text: string; src: Src; analysis: Analysis; dropped: Dropped[]; effort: Effort } | null>(null);
  const [pruning, setPruning] = useState(false);
  const [showParams, setShowParams] = useState(false);
  const [showEvidence, setShowEvidence] = useState(false);
  const [stats, setStats] = useState<{ terms: number; sentences: Record<string, number> } | null>(null);
  const ctl = useRef<AbortController | null>(null);
  const langs = TARGETS[ran?.src ?? src]; // the languages on screen are those of the last run
  const running = pruning || langs.some((l) => runs[l].status === "running");
  const effort = PRESETS[preset].effort;

  useEffect(() => {
    try {
      const from: Src = localStorage.getItem(srcKey) === "en" ? "en" : "fr";
      const saved = localStorage.getItem(draftKey(from));
      setSrc(from);
      setText(saved?.trim() ? saved : firstSample(samples[from]));
    } catch {}
    setReady(true);
    const json = (r: Response) => (r.ok ? r.json() : null);
    fetch(`/api/analyze?domain=${domain}`).then(json).then(setStats).catch(() => undefined);
    Promise.all([fetch("/api/deepl").then(json), domain === "watch" ? fetch("/api/open-mt").then(json) : null])
      .then(([d, o]) => {
        setHave({ deepl: Boolean(d?.available), open: Boolean(o?.configured) });
        setDeeplOff(d?.configured && !d.available ? d.reason : null);
        if (!d?.available) setSystem("claude");
      })
      .catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per domain
  }, [domain]);

  const analyse = useCallback(
    async (t: string, from: Src): Promise<Analysis | null> => {
      const res = await fetch("/api/analyze", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ text: t, src: from, domain }) });
      if (res.status === 401) {
        window.location.assign("/login?next=" + encodeURIComponent(window.location.pathname));
        return null;
      }
      return res.ok ? ((await res.json()) as Analysis) : null;
    },
    [domain],
  );

  useEffect(() => {
    const id = setTimeout(async () => {
      setAnalysing(true);
      const a = await analyse(text, src).catch(() => null);
      setAnalysis(a);
      setAnalysing(false);
    }, 350);
    if (ready) {
      try {
        localStorage.setItem(draftKey(src), text);
        localStorage.setItem(srcKey, src);
      } catch {}
    }
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the keys follow the domain
  }, [text, src, ready, analyse]);

  /** Switch the source language: each language keeps its own text. */
  function chooseSource(next: Src) {
    if (next === src) return;
    let saved: string | null = null;
    try {
      saved = localStorage.getItem(draftKey(next));
    } catch {}
    setAnalysis(null);
    setSrc(next);
    setText(saved?.trim() ? saved : firstSample(samples[next]));
    if (!worksFrom(system, next, domain)) setSystem(have.deepl ? "deepl-claude" : "claude");
  }

  function choosePreset(p: Preset) {
    setPreset(p);
  }

  const patchFor = (lang: Lang) => (fn: (r: LangRun) => LangRun) => setRuns((all) => ({ ...all, [lang]: fn(all[lang]) }));

  async function translate() {
    const body = text.trim();
    if (!body) return;
    const targets = TARGETS[src];
    const a = await analyse(body, src);
    if (!a) return;
    ctl.current = new AbortController();
    const signal = ctl.current.signal;
    setEditing(perLang(() => false));
    setRuns(perLang(() => emptyRun(system)));
    setRan({ text: body, src, analysis: a, dropped: [], effort });

    // Claude first removes the termbase matches that are ordinary words in this text
    let dropped: Dropped[] = [];
    let dropIn: DroppedIn[] = [];
    let sharedUsd = 0;
    if (EDITED.includes(system) && a.terms.length) {
      setPruning(true);
      try {
        const pr = await pruneTerms(body, signal, src);
        dropped = pr.drop;
        dropIn = pr.dropIn ?? [];
        sharedUsd = pr.usage ? cost([pr.usage]) / targets.length : 0;
      } catch {
        setPruning(false);
        return;
      }
      setPruning(false);
      setRan({ text: body, src, analysis: a, dropped, effort });
    }
    const gone = new Set(dropped.map((d) => d.key));
    const terms = a.terms.filter((h) => !gone.has(h.key));
    const one = (lang: Lang) =>
      runLanguage({ lang, src, text: body, terms, dropTerms: [...gone], dropIn, effort, swiss, signal, patch: patchFor(lang), system, sharedUsd, origin: "desk" });
    if (system === "open") for (const lang of targets) await one(lang); // one GPU: a language at a time
    else await Promise.all(targets.map(one));
    ctl.current = null;
  }

  function download() {
    if (!ran) return;
    const record = {
      created: new Date().toISOString(),
      settings: { system, effort: ran.effort, swiss, source_language: ran.src },
      source: ran.text,
      terms: ran.analysis.terms.map((h) => ({ source: h.surface, ...Object.fromEntries(TARGETS[ran.src].map((l) => [l, h[l][0]?.[0] ?? null])) })),
      pruned_terms: ran.dropped,
      references: ran.analysis.references,
      translations: Object.fromEntries(
        TARGETS[ran.src].map((l) => {
          const r = runs[l];
          return [
            l,
            {
              draft: r.draft,
              final: r.final,
              validated_text: r.approved ? r.edited : null,
              validation: r.approved ?? null,
              diagnosed_errors: r.errors,
              edits: r.changes,
              qa_verdicts: r.verdicts,
              qa_final: r.qaFinal,
              trace: r.trace,
              usage: r.usage,
            },
          ];
        }),
      ),
    };
    const url = URL.createObjectURL(new Blob([JSON.stringify(record, null, 2)], { type: "application/json" }));
    const el = document.createElement("a");
    el.href = url;
    el.download = `${domain === "watch" ? "gmt" : domain}-translation-${Date.now()}.json`;
    el.click();
    URL.revokeObjectURL(url);
  }

  function toCompare() {
    try {
      localStorage.setItem(storageKey("gmt-compare-text", domain), text);
      localStorage.setItem(storageKey("gmt-compare-source", domain), src);
    } catch {}
    router.push(`/${domain}`);
  }

  const anyDone = langs.some((l) => runs[l].status === "done");
  const started = langs.some((l) => runs[l].status !== "idle");
  const gone = new Set((ran?.dropped ?? []).map((d) => d.key));
  const keptTerms = (ran?.analysis.terms ?? []).filter((h) => !gone.has(h.key));
  const usable = SYSTEMS.filter((s) => s.id !== "claude-legacy" && (!s.needs || have[s.needs]) && worksFrom(s.id, src, domain));
  const [first, second] = TARGETS[src];
  // what is happening now, in words
  const progress = pruning
    ? `Reading the text: checking which of ${info.published}’s terms apply…`
    : langs
        .map((l) => `${langLabel(l, swiss, domain)}: ${runs[l].status === "running" ? runs[l].liveLabel || "starting" : runs[l].status === "done" ? "ready" : runs[l].status === "idle" ? "waiting" : "stopped"}`)
        .join(" · ");
  const memSize = stats ? Object.values(stats.sentences).reduce((x, y) => x + y, 0) : 0;

  return (
    <main className="page">
      <h1 className="page-title">Translate</h1>

      <section className="panel workbench" aria-labelledby="srcLabel">
        <div className="panel-head">
          <div className="row" style={{ gap: 10 }}>
            <span className="label" id="srcLabel">
              Translate from
            </span>
            <div className="seg" role="group" aria-label="Source language">
              {SOURCES.map((l) => (
                <button key={l} type="button" aria-pressed={src === l} onClick={() => chooseSource(l)} disabled={running}>
                  {LANG_NAME[l]}
                </button>
              ))}
            </div>
            <span className="muted small">
              into {langLabel(first, swiss, domain)} and {langLabel(second, swiss, domain)}
            </span>
          </div>
          <span className="muted small">{analysis ? `${analysis.words} words` : ""}</span>
        </div>
        <textarea className="source" lang={src} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} placeholder={`Paste ${LANG_NAME[src]} text here.`} aria-label={`${LANG_NAME[src]} source text`} />
        <div className="row">
          <button className="btn" onClick={translate} disabled={running || !text.trim()}>
            {running ? "Translating…" : "Translate"}
          </button>
          {running && (
            <button className="btn ghost" onClick={() => ctl.current?.abort()}>
              Stop
            </button>
          )}
          <span style={{ flex: 1 }} />
          <button className="btn ghost small quiet disclosure" type="button" aria-expanded={showEvidence} aria-controls="evidence" onClick={() => setShowEvidence((v) => !v)}>
            <span aria-hidden className="arrow">
              ▸
            </span>{" "}
            Terms and references{analysis ? ` (${analysis.terms.length})` : ""}
          </button>
          <button className="btn ghost small quiet disclosure" type="button" aria-expanded={showParams} aria-controls="params" onClick={() => setShowParams((v) => !v)}>
            <span aria-hidden className="arrow">
              ▸
            </span>{" "}
            Parameters
          </button>
        </div>
        {running && (
          <div className="progress" role="status" aria-live="polite">
            <div className="progress-bar" aria-hidden>
              <span />
            </div>
            <span>{progress}</span>
          </div>
        )}
        {showParams && (
          <div id="params" className="params">
            <div className="row" style={{ gap: "6px 16px" }}>
              <span className="label" style={{ minWidth: 190 }}>
                Quality
              </span>
              <div className="seg" role="group" aria-label="Quality">
                {(Object.keys(PRESETS) as Preset[]).map((p) => (
                  <button key={p} type="button" aria-pressed={preset === p} title={PRESETS[p].help} onClick={() => choosePreset(p)} disabled={running}>
                    {PRESETS[p].label}
                  </button>
                ))}
              </div>
              <span className="muted small">{PRESETS[preset].help}</span>
            </div>
            <div className="row" style={{ gap: "6px 16px" }}>
              <span className="label" style={{ minWidth: 190 }}>
                System
              </span>
              <select value={system} onChange={(e) => setSystem(e.target.value as SystemId)} disabled={running} aria-label="System">
                {usable.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.label}
                  </option>
                ))}
              </select>
              {domain === "watch" && (
                <label className="check">
                  <input type="checkbox" checked={swiss} onChange={(e) => setSwiss(e.target.checked)} disabled={running} /> Swiss spelling for German (ss, «»)
                </label>
              )}
            </div>
            <p className="muted small" style={{ margin: 0 }}>
              {SYSTEMS.find((s) => s.id === system)?.help}.
              {deeplOff && ` DeepL is off: ${deeplOff}, so Claude drafts and edits.`}
              {domain === "watch" && src === "en" && " From English, the termbase is read from its English side and DeepL runs without the GMT glossary; this direction has not been measured yet."}
              {domain === "nautic" && " Nautism: German is Skippers’ German (standard German in the magazine’s spelling: ss, «…»). DeepL gets term instructions from the nautical termbase and the surrounding paragraphs; Skippers’ own translations exist for French → German only."}
            </p>
            <div className="row" style={{ gap: "6px 16px" }}>
              <span className="label" style={{ minWidth: 190 }}>
                Example texts
              </span>
              {Object.keys(samples[src]).map((k) => (
                <button key={k} className="btn ghost small" type="button" onClick={() => setText(samples[src][k])} disabled={running}>
                  {k}
                </button>
              ))}
            </div>
            <div className="row" style={{ gap: "6px 16px" }}>
              <span className="label" style={{ minWidth: 190 }}>
                More
              </span>
              <button className="btn ghost small" onClick={toCompare} disabled={running || !text.trim()} title="Run several systems on this text and judge them blind">
                Compare systems on this text →
              </button>
              {anyDone && !running && (
                <button className="btn ghost small" onClick={download}>
                  Download the full record
                </button>
              )}
            </div>
          </div>
        )}
      </section>

      {showEvidence && (
        <div id="evidence">
          <AnalysisPanel
            text={text}
            analysis={analysis}
            loading={analysing || pruning}
            dropped={ran && ran.text === text.trim() && ran.src === src ? ran.dropped : []}
            stats={stats ? `${stats.terms.toLocaleString()} termbase keys · ${memSize.toLocaleString()} reference sentences` : ""}
          />
        </div>
      )}

      {started && ran && (
        <>
          <section className="panel" aria-label="Translation">
            <AlignedGrid source={ran.text} src={ran.src} swiss={swiss} terms={keptTerms} runs={runs} editing={editing} onEdit={(lang, t) => patchFor(lang)((r) => ({ ...r, edited: t }))} />
          </section>
          <div className="outputs">
            {langs.map((lang) => (
              <LangColumn
                key={lang}
                lang={lang}
                src={ran.src}
                run={runs[lang]}
                source={ran.text}
                terms={keptTerms}
                swiss={swiss}
                effort={ran.effort}
                editing={editing[lang]}
                onEditing={(on) => setEditing((e) => ({ ...e, [lang]: on }))}
                onEdit={(t) => patchFor(lang)((r) => ({ ...r, edited: t }))}
                onApprove={(by) =>
                  patchFor(lang)((r) => ({
                    ...r,
                    approved: { by, at: new Date().toISOString(), edited: r.edited !== r.final },
                    steps: { ...r.steps, validate: "done" },
                  }))
                }
                onReopen={() => patchFor(lang)((r) => ({ ...r, approved: undefined, steps: { ...r.steps, validate: "active" } }))}
              />
            ))}
          </div>
        </>
      )}
    </main>
  );
}
