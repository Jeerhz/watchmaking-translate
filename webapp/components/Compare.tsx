"use client";

// Blind side-by-side comparison of systems — and of one system with a component switched off —
// on the same source text (French or English). Raters mark error spans (minor / major) and give a 0–100 score
// (Error Span Annotation, WMT 2024); judgments go to the shared store and feed the scoreboard.

import { useEffect, useRef, useState } from "react";
import { CANDIDATES, candidateLabel, type Candidate, type Judgment, type Span } from "@/lib/candidates";
import { cost, pruneTerms, rememberedName, rememberName, saveEvent, setDomain } from "@/lib/client";
import { runQA, summarize } from "@/lib/qa";
import { findPassage } from "@/lib/passages";
import { splitParagraphs } from "@/lib/textnorm";
import { DOMAIN_INFO, LANG_NAME, SOURCES, TARGETS, langLabel, pairOf, perLang, type Analysis, type Domain, type DroppedIn, type Effort, type Lang, type Src, type TermHit } from "@/lib/types";
import { marked, paragraphOffsets, type Mark } from "./marks";
import { emptyRun, runLanguage, worksFrom, type LangRun } from "./run";

const LOCAL = "gmt-judgments-unsent";
/** Browser storage keys: watchmaking keeps the original names, other domains their own. */
export const storageKey = (key: string, domain: Domain): string => (domain === "watch" ? key : key.replace(/^gmt-/, `${domain}-`));

interface Sample {
  id: string;
  title: string;
  fr: string;
  en: string;
  de: string;
}

interface Rating {
  score: number | null;
  spans: Span[];
  note: string;
}
const NO_RATING: Rating = { score: null, spans: [], note: "" };

const letter = (i: number) => String.fromCharCode(65 + i);

function shuffle<T>(xs: T[]): T[] {
  const a = [...xs];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

/** Run tasks a few at a time: many Claude pipelines at once hit the API's rate limit. */
async function pool(tasks: (() => Promise<void>)[], size: number): Promise<void> {
  let next = 0;
  await Promise.all(
    Array.from({ length: Math.min(size, tasks.length) }, async () => {
      while (next < tasks.length) await tasks[next++]().catch(() => undefined);
    }),
  );
}

export default function Compare({ domain = "watch" }: { domain?: Domain }) {
  setDomain(domain);
  const info = DOMAIN_INFO[domain];
  const [src, setSrc] = useState<Src>("fr");
  const [text, setText] = useState("");
  const [samples, setSamples] = useState<Sample[]>([]);
  const [sample, setSample] = useState<Sample | null>(null);
  const [langs, setLangs] = useState<Record<Lang, boolean>>(perLang(() => true));
  const [chosen, setChosen] = useState<Record<string, boolean>>({ claude: true, plain: true, gmt: true });
  const [effort, setEffort] = useState<Effort>("xhigh");
  const [swissChoice, setSwiss] = useState(true);
  // nautism: no option, always Skippers' own German (its spelling: ss, «…»)
  const swiss = domain === "nautic" || swissChoice;
  const [blind, setBlind] = useState(true);
  const [rater, setRater] = useState("");
  const [have, setHave] = useState<{ deepl: boolean; open: boolean }>({ deepl: false, open: false });

  const [runSrc, setRunSrc] = useState<{ text: string; src: Src; sample: Sample | null; langs: Lang[]; terms: TermHit[] } | null>(null);
  const [order, setOrder] = useState<Record<Lang, string[]>>(perLang(() => []));
  const [runs, setRuns] = useState<Record<string, LangRun>>({});
  const [ratings, setRatings] = useState<Record<string, Rating>>({});
  const [best, setBest] = useState<Record<Lang, string | null>>(perLang(() => null));
  const [revealed, setRevealed] = useState<Record<Lang, boolean>>(perLang(() => false));
  const [saved, setSaved] = useState<Record<Lang, "shared" | "local" | null>>(perLang(() => null));
  const [running, setRunning] = useState(false);
  const [phase, setPhase] = useState<"read" | "terms" | "translate" | null>(null);
  const [showParams, setShowParams] = useState(false);
  const ctl = useRef<AbortController | null>(null);

  useEffect(() => {
    // scripted evaluations drive the same pipeline code from the browser console
    (window as unknown as { gmtDesk?: object }).gmtDesk = { runLanguage, emptyRun, pruneTerms };
    setRater(rememberedName());
    let arrived = false;
    try {
      const sent = localStorage.getItem(storageKey("gmt-compare-text", domain));
      if (sent?.trim()) {
        arrived = true;
        setText(sent);
        if (localStorage.getItem(storageKey("gmt-compare-source", domain)) === "en") setSrc("en");
      }
      localStorage.removeItem(storageKey("gmt-compare-text", domain));
      localStorage.removeItem(storageKey("gmt-compare-source", domain));
    } catch {}
    const json = (r: Response) => (r.ok ? r.json() : null);
    // open on a random magazine passage, unless a text was sent over from the Translator
    fetch(`/api/samples?domain=${domain}`)
      .then((r) => (r.ok ? r.json() : []))
      .then((list: Sample[]) => {
        setSamples(list);
        const french = list.filter((s) => s.fr?.trim());
        if (!arrived && french.length) {
          const s = french[Math.floor(Math.random() * french.length)];
          setSample(s);
          setText((t) => (t.trim() ? t : s.fr));
        }
      })
      .catch(() => undefined);
    Promise.all([fetch("/api/deepl").then(json), domain === "watch" ? fetch("/api/open-mt").then(json) : null])
      .then(([d, o]) => setHave({ deepl: Boolean(d?.available), open: Boolean(o?.configured) }))
      .catch(() => undefined);
  }, [domain]);

  const LANGS = TARGETS[src];
  /** the magazine passage in the box, picked from the list or pasted (labels and quote marks set aside) */
  const passage = sample && text.trim() === sample[src]?.trim() ? sample : findPassage(text, samples, src);
  /** passages that exist in the source language (Skippers prints no English) */
  const srcSamples = samples.filter((s) => s[src]?.trim());
  const usable = (c: Candidate) =>
    (!c.system || worksFrom(c.system, src, domain)) &&
    (c.needs === "sample" ? Boolean(passage?.[src]?.trim()) : c.needs === "deepl" ? have.deepl : c.needs === "open" ? have.open : true);
  const picked = CANDIDATES.filter((c) => chosen[c.id] && usable(c));

  function pickSample(s: Sample | null) {
    setSample(s);
    if (s) setText(s[src]);
  }

  /** Switch the source language; a loaded sample is shown in that language. */
  function chooseSource(next: Src) {
    if (next === src) return;
    setSrc(next);
    const shown = passage ?? sample;
    setSample(shown);
    setText(shown?.[next] ?? "");
  }

  async function run() {
    // a pasted passage is translated as published, without the labels it was pasted with
    const body = (passage ? passage[src] : text).trim();
    const ls = LANGS.filter((l) => langs[l]);
    if (!body || !ls.length || !picked.length) return;
    setRunning(true);
    setPhase("read");
    setRunSrc(null);
    const res = await fetch("/api/analyze", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ text: body, src }) });
    if (res.status === 401) {
      window.location.assign("/login?next=" + encodeURIComponent(window.location.pathname));
      return;
    }
    if (!res.ok) {
      setRunning(false);
      setPhase(null);
      return;
    }
    const analysis = (await res.json()) as Analysis;
    const smp = passage;
    ctl.current = new AbortController();
    const signal = ctl.current.signal;
    setRunning(true);
    setRuns({});
    setRatings({});
    setBest(perLang(() => null));
    setRevealed(perLang(() => false));
    setSaved(perLang(() => null));
    // the published text joins only the languages it exists in
    setOrder(perLang((l) => shuffle(picked.filter((c) => c.id !== "gmt" || smp?.[l]?.trim()).map((c) => c.id))));

    // one pruning call serves every Claude-edited candidate
    let gone = new Set<string>();
    let dropIn: DroppedIn[] = [];
    let sharedUsd = 0;
    const edited = picked.filter((c) => c.system && c.system !== "deepl" && c.system !== "open");
    if (edited.some((c) => !c.noPrune) && analysis.terms.length) {
      setPhase("terms");
      try {
        const pr = await pruneTerms(body, signal, src);
        gone = new Set(pr.drop.map((d) => d.key));
        dropIn = pr.dropIn ?? [];
        sharedUsd = pr.usage ? cost([pr.usage]) / (ls.length * edited.length) : 0;
      } catch {
        setRunning(false);
        setPhase(null);
        return;
      }
    }
    setPhase("translate");
    const terms = analysis.terms.filter((h) => !gone.has(h.key));
    setRunSrc({ text: body, src, sample: smp, langs: ls, terms });

    const record = { comparison: crypto.randomUUID(), by: rater.trim() || null, sample: smp?.id ?? null };
    const patch = (k: string) => (fn: (r: LangRun) => LangRun) => setRuns((m) => ({ ...m, [k]: fn(m[k] ?? emptyRun()) }));
    const tasks: (() => Promise<void>)[] = [];
    const gpu: (() => Promise<void>)[] = []; // the fine-tuned model: one GPU, one job at a time
    for (const lang of ls) {
      for (const c of picked) {
        const k = `${lang}:${c.id}`;
        if (c.id === "gmt") {
          if (smp?.[lang]?.trim()) setRuns((m) => ({ ...m, [k]: { ...emptyRun(), status: "done", final: smp[lang], edited: smp[lang], live: smp[lang] } }));
          continue;
        }
        const job = () =>
          runLanguage({
            lang,
            src,
            text: body,
            terms: c.noPrune ? analysis.terms : terms,
            dropTerms: c.noPrune ? [] : [...gone],
            dropIn: c.noPrune ? [] : dropIn,
            effort,
            swiss,
            signal,
            patch: patch(k),
            system: c.system,
            variant: c.variant,
            variantId: c.id === c.system ? null : c.id,
            origin: "compare",
            record,
            sharedUsd: c.system === "deepl" || c.system === "open" || c.noPrune ? 0 : sharedUsd,
          });
        (c.system === "open" ? gpu : tasks).push(job);
      }
    }
    await Promise.all([
      pool(tasks, 4),
      (async () => {
        for (const job of gpu) await job().catch(() => undefined);
      })(),
    ]);
    ctl.current = null;
    setRunning(false);
    setPhase(null);
  }

  async function save(lang: Lang) {
    if (!runSrc || !rater.trim()) return;
    rememberName(rater);
    const j: Judgment = {
      domain,
      rater: rater.trim(),
      sample: runSrc.sample?.id ?? null,
      lang,
      src: runSrc.src,
      pair: pairOf(runSrc.src, lang),
      blind,
      source: runSrc.text,
      // "best" means something only when there was a choice
      best: order[lang].length > 1 ? best[lang] : null,
      candidates: order[lang].map((id, i) => {
        const r = ratings[`${lang}:${id}`] ?? NO_RATING;
        return { label: letter(i), system: id, text: runs[`${lang}:${id}`]?.final ?? "", score: r.score, spans: r.spans, note: r.note };
      }),
    };
    const ok = await saveEvent("judgment", { ...j, effort, swiss });
    if (!ok) {
      try {
        localStorage.setItem(LOCAL, JSON.stringify([...(JSON.parse(localStorage.getItem(LOCAL) ?? "[]") as Judgment[]), j]));
      } catch {}
    }
    setSaved((s) => ({ ...s, [lang]: ok ? "shared" : "local" }));
    setRevealed((r) => ({ ...r, [lang]: true }));
  }

  const groups: [string, Candidate[]][] = [
    ["Translations to compare", CANDIDATES.filter((c) => c.group !== "component")],
    ["One component switched off", CANDIDATES.filter((c) => c.group === "component")],
  ];

  // progress, in words: what is happening now and how much is done
  const jobs = runSrc ? runSrc.langs.flatMap((l) => order[l].map((id) => runs[`${l}:${id}`])) : [];
  const total = runSrc ? runSrc.langs.reduce((n, l) => n + order[l].length, 0) : 0;
  const finished = jobs.filter((r) => r && r.status !== "running" && r.status !== "idle").length;
  const into = TARGETS[src].filter((l) => langs[l]).map((l) => langLabel(l, swiss, domain)).join(" and ");
  const progress =
    phase === "read"
      ? `Reading the text: looking up ${info.published}’s terms and published sentences…`
      : phase === "terms"
        ? "Checking which terms apply to this text…"
        : phase === "translate"
          ? `Translating into ${into}: ${finished} of ${total} translations ready…`
          : "";

  return (
    <main className="page" style={{ display: "grid", gap: 20 }}>
      <h1 className="page-title">Compare translations</h1>
      <section className="panel workbench" style={{ display: "grid", gap: 12 }}>
        <div className="panel-head">
          <div className="row" style={{ gap: 10 }}>
            <span className="label">Translate from</span>
            <div className="seg" role="group" aria-label="Source language">
              {SOURCES.map((l) => (
                <button key={l} type="button" aria-pressed={src === l} onClick={() => chooseSource(l)} disabled={running}>
                  {LANG_NAME[l]}
                </button>
              ))}
            </div>
            <span className="muted small">into {into}</span>
          </div>
          {srcSamples.length > 0 && (
            <button
              className="btn ghost small"
              type="button"
              disabled={running}
              onClick={() => pickSample(srcSamples[Math.floor(Math.random() * srcSamples.length)])}
              title={`Load a passage from ${info.magazine}: the published translation then joins the comparison`}
            >
              Load a {info.magazine} passage
            </button>
          )}
        </div>
        <textarea
          className="source"
          lang={src}
          style={{ minHeight: 130 }}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={srcSamples.length ? `Paste ${LANG_NAME[src]} text here, or load a ${info.magazine} passage.` : `Paste ${LANG_NAME[src]} text here.`}
          aria-label={`${LANG_NAME[src]} source text`}
        />
        <div className="row">
          <button className="btn" onClick={run} disabled={running || !text.trim() || !picked.length || !into}>
            {running ? "Translating…" : "Translate and compare"}
          </button>
          {running && (
            <button className="btn ghost" onClick={() => ctl.current?.abort()}>
              Stop
            </button>
          )}
          <span className="small muted" style={{ flex: 1 }}>
            {passage && passage !== sample
              ? `Recognised: ${passage.title}. It is translated as published, and ${info.magazine}’s own translation joins the comparison.`
              : "Comparisons are kept for evaluation, with the name you rate under."}
          </span>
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
              <span style={phase === "translate" && total ? { width: `${Math.max(6, (finished / total) * 100)}%`, animation: "none" } : undefined} />
            </div>
            <span>{progress}</span>
          </div>
        )}
        {showParams && (
          <div id="params" className="params">
            {srcSamples.length > 0 && (
              <div className="row" style={{ gap: "6px 16px" }}>
                <span className="label" style={{ minWidth: 190 }}>
                  {info.magazine} passage
                </span>
                <select value={passage?.id ?? ""} onChange={(e) => pickSample(srcSamples.find((s) => s.id === e.target.value) ?? null)} disabled={running} aria-label={`${info.magazine} passage`}>
                  <option value="">Choose a passage…</option>
                  {srcSamples.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.title} — {s[src].slice(0, 50)}…
                    </option>
                  ))}
                </select>
              </div>
            )}
            {groups.map(([title, list], g) => (
              <div key={title} className="row" style={{ gap: "6px 16px" }}>
                <span className="label" style={{ minWidth: 190 }}>
                  {title}
                </span>
                {list.filter((c) => (c.needs !== "deepl" || have.deepl) && (!c.system || worksFrom(c.system, "fr", domain) || worksFrom(c.system, "en", domain))).map((c) => (
                  <label key={c.id} className="check" title={c.id === "gmt" ? `What ${info.magazine} printed in that language (passages only), hidden among the systems` : c.help} style={{ opacity: usable(c) ? 1 : 0.45 }}>
                    <input type="checkbox" checked={Boolean(chosen[c.id]) && usable(c)} disabled={running || !usable(c)} onChange={(e) => setChosen((x) => ({ ...x, [c.id]: e.target.checked }))} />{" "}
                    {g === 1 ? candidateLabel(c.id, domain).replace(/^Claude \+ editor, /, "").replace(/^Claude, /, "").replace(/^Claude \+ previous/, "previous") : candidateLabel(c.id, domain)}
                  </label>
                ))}
              </div>
            ))}
            <div className="row" style={{ gap: "6px 16px" }}>
              <span className="label" style={{ minWidth: 190 }}>
                Languages
              </span>
              {LANGS.map((l) => (
                <label key={l} className="check">
                  <input type="checkbox" checked={langs[l]} disabled={running} onChange={(e) => setLangs((x) => ({ ...x, [l]: e.target.checked }))} /> {LANG_NAME[l]}
                </label>
              ))}
              {domain === "watch" && (
                <label className="check">
                  <input type="checkbox" checked={swiss} disabled={running} onChange={(e) => setSwiss(e.target.checked)} /> Swiss spelling for German (ss, «»)
                </label>
              )}
            </div>
            <div className="row" style={{ gap: "6px 16px" }}>
              <span className="label" style={{ minWidth: 190 }}>
                Run
              </span>
              <div className="seg" role="group" aria-label="Quality">
                <button type="button" aria-pressed={effort === "high"} disabled={running} onClick={() => setEffort("high")}>
                  Quick draft
                </button>
                <button type="button" aria-pressed={effort === "xhigh"} disabled={running} onClick={() => setEffort("xhigh")}>
                  Publication
                </button>
              </div>
              <label className="check" title="Shuffle the candidates and hide which system wrote what until you save">
                <input type="checkbox" checked={blind} disabled={running} onChange={(e) => setBlind(e.target.checked)} /> Hide which system wrote what
              </label>
            </div>
          </div>
        )}
      </section>

      {runSrc &&
        runSrc.langs.map((lang) => (
          <LangCompare
            key={lang}
            domain={domain}
            lang={lang}
            src={runSrc.src}
            source={runSrc.text}
            terms={runSrc.terms}
            swiss={swiss}
            order={order[lang]}
            run={(id) => runs[`${lang}:${id}`] ?? emptyRun()}
            blind={blind && !revealed[lang]}
            rating={(id) => ratings[`${lang}:${id}`] ?? NO_RATING}
            setRating={(id, fn) => setRatings((r) => ({ ...r, [`${lang}:${id}`]: fn(r[`${lang}:${id}`] ?? NO_RATING) }))}
            best={best[lang]}
            setBest={(id) => setBest((b) => ({ ...b, [lang]: id }))}
            saved={saved[lang]}
            onSave={() => save(lang)}
            onReveal={() => setRevealed((r) => ({ ...r, [lang]: !r[lang] }))}
            running={running}
            rater={rater}
            setRater={setRater}
          />
        ))}
    </main>
  );
}

function LangCompare(props: {
  domain: Domain;
  lang: Lang;
  src: Src;
  source: string;
  terms: TermHit[];
  swiss: boolean;
  order: string[];
  run: (id: string) => LangRun;
  blind: boolean;
  rating: (id: string) => Rating;
  setRating: (id: string, fn: (r: Rating) => Rating) => void;
  best: string | null;
  setBest: (id: string) => void;
  saved: "shared" | "local" | null;
  onSave: () => void;
  onReveal: () => void;
  running: boolean;
  rater: string;
  setRater: (v: string) => void;
}) {
  const { lang, source, order, blind } = props;
  const [pending, setPending] = useState<{ id: string; start: number; end: number; text: string } | null>(null);
  const cands = order.map((id) => ({ id, r: props.run(id) }));
  const srcParas = splitParagraphs(source);
  const allDone = cands.every(({ r }) => r.status !== "running" && r.status !== "idle");
  const textOf = (r: LangRun) => (r.status === "done" ? r.final : r.live);
  const paras = cands.map(({ r }) => splitParagraphs(textOf(r)));
  const offs = cands.map(({ r }, i) => paragraphOffsets(textOf(r), paras[i]));
  const aligned = allDone && srcParas.length > 1 && paras.every((p, i) => cands[i].r.status !== "done" || p.length === srcParas.length);
  const name = (i: number) => (blind ? `Candidate ${letter(i)}` : `${letter(i)} · ${candidateLabel(order[i], props.domain)}`);
  const locked = props.saved !== null;
  // names stay hidden until every translation has a score, so no score is given knowing the system
  const scorable = cands.filter(({ r }) => r.status === "done");
  const unscored = cands.flatMap(({ id, r }, i) => (r.status === "done" && props.rating(id).score === null ? [name(i)] : []));
  const hold = blind && (!scorable.length || unscored.length > 0);
  const missing = [...(unscored.length ? [`a score for ${unscored.join(" and ")} (move the slider)`] : []), ...(props.rater.trim() ? [] : ["your name"])];

  /** Turn the browser's selection inside one candidate's text into offsets in that text. */
  function onSelect() {
    if (locked) return;
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed || !sel.rangeCount) return setPending(null);
    const range = sel.getRangeAt(0);
    const box = (n: Node | null) => (n instanceof Element ? n : n?.parentElement)?.closest<HTMLElement>("[data-cand]") ?? null;
    const el = box(range.startContainer);
    if (!el || el !== box(range.endContainer)) return setPending(null);
    const before = document.createRange();
    before.selectNodeContents(el);
    before.setEnd(range.startContainer, range.startOffset);
    const start = Number(el.dataset.off) + before.toString().length;
    const picked = range.toString();
    if (!picked.trim()) return setPending(null);
    setPending({ id: el.dataset.cand!, start, end: start + picked.length, text: picked });
  }

  function mark(severity: Span["severity"]) {
    if (!pending) return;
    const span: Span = { start: pending.start, end: pending.end, text: pending.text, severity };
    props.setRating(pending.id, (r) => ({ ...r, spans: [...r.spans.filter((s) => s.end <= span.start || s.start >= span.end), span].sort((a, b) => a.start - b.start) }));
    setPending(null);
    window.getSelection()?.removeAllRanges();
  }

  const card = (i: number, body: string, from: number) => {
    const { id, r } = cands[i];
    const marks: Mark[] = props.rating(id).spans.map((s) => ({
      s: s.start,
      e: s.end,
      cls: "err-span " + s.severity,
      title: `${s.severity} error — click to remove`,
      onClick: locked ? undefined : () => props.setRating(id, (x) => ({ ...x, spans: x.spans.filter((y) => y !== s) })),
    }));
    return (
      <div key={id} className="cand" lang={lang}>
        <div className="label" style={{ marginBottom: 6 }}>
          {name(i)}
          {(r.status === "running" || (r.status === "idle" && props.running)) && <span className="muted working"> — {r.status === "idle" ? "waiting its turn" : blind ? "translating" : r.liveLabel || "translating"}…</span>}
        </div>
        {r.error ? (
          <div className="notice err">{r.error}</div>
        ) : (
          <div className="cand-text" data-cand={r.status === "done" ? id : undefined} data-off={from}>
            {body ? (
              marked(body, marks, from)
            ) : r.status === "done" ? (
              <span className="muted">(empty)</span>
            ) : (
              <span className="skeleton" aria-hidden>
                <i />
                <i />
                <i />
              </span>
            )}
          </div>
        )}
        {pending?.id === id && pending.start >= from && pending.start < from + Math.max(body.length, 1) && (
          <div className="row mark-bar">
            <span className="small muted">Mark the selection as an error:</span>
            <button className="btn small ghost" onClick={() => mark("minor")}>
              Minor
            </button>
            <button className="btn small ghost" onClick={() => mark("major")}>
              Major
            </button>
          </div>
        )}
      </div>
    );
  };

  return (
    <section className="panel section" style={{ display: "grid", gap: 14 }} aria-label={`${langLabel(lang, props.swiss, props.domain)} comparison`}>
      <div className="panel-head">
        <h2 style={{ margin: 0, fontSize: "1.25rem" }}>{langLabel(lang, props.swiss, props.domain)}</h2>
        <button className="btn ghost small" onClick={props.onReveal} disabled={!allDone || hold} title={allDone && hold ? "Score every translation first" : undefined}>
          {blind ? "Reveal the systems" : "Hide the names"}
        </button>
      </div>
      {allDone && !locked && (
        <p className="muted small" style={{ margin: 0 }}>
          Select any wording that is wrong and mark it <b>minor</b> (polish) or <b>major</b> (a reader would notice: wrong term, wrong meaning, unnatural sentence). Then score each
          candidate and save.
        </p>
      )}

      <div onMouseUp={onSelect} onKeyUp={onSelect} style={{ display: "grid", gap: 14 }}>
        {aligned ? (
          srcParas.map((p, k) => (
            <div key={k} style={{ display: "grid", gap: 8 }}>
              <div className="muted small src-quote" lang={props.src}>
                {p}
              </div>
              <div className="cands">{cands.map((_, i) => card(i, paras[i][k] ?? "", offs[i][k] ?? 0))}</div>
            </div>
          ))
        ) : (
          <>
            {allDone && (
              <div className="muted small src-quote" lang={props.src} style={{ whiteSpace: "pre-wrap" }}>
                {source}
              </div>
            )}
            <div className="cands">{cands.map(({ r }, i) => card(i, textOf(r), 0))}</div>
          </>
        )}
      </div>

      {allDone && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Candidate</th>
                <th>Errors marked</th>
                <th style={{ minWidth: 240 }}>Score: 0 unusable · 50 needs real editing · 100 publishable as is</th>
                {cands.length > 1 && <th>Best</th>}
                <th>Note</th>
                {!blind && <th>Run</th>}
              </tr>
            </thead>
            <tbody>
              {cands.map(({ id, r }, i) => {
                const rt = props.rating(id);
                const ok = r.status === "done";
                const major = rt.spans.filter((s) => s.severity === "major").length;
                const qa = ok && id !== "gmt" ? summarize(runQA(source, r.final, lang, props.terms, props.swiss, props.src)) : null;
                return (
                  <tr key={id}>
                    <td>{name(i)}</td>
                    <td className="small">
                      {major} major · {rt.spans.length - major} minor
                    </td>
                    <td>
                      <div className="row" style={{ gap: 8, flexWrap: "nowrap" }}>
                        <input
                          type="range"
                          min={0}
                          max={100}
                          step={5}
                          value={rt.score ?? 50}
                          disabled={!ok || locked}
                          onChange={(e) => props.setRating(id, (x) => ({ ...x, score: Number(e.target.value) }))}
                          aria-label={`Score for ${name(i)}`}
                          style={{ flex: 1, opacity: rt.score === null ? 0.45 : 1 }}
                        />
                        <b className="num" style={{ width: 34 }}>
                          {rt.score ?? "—"}
                        </b>
                      </div>
                    </td>
                    {cands.length > 1 && (
                      <td>
                        <input type="radio" name={`best-${lang}`} checked={props.best === id} disabled={!ok || locked} onChange={() => props.setBest(id)} aria-label={`${name(i)} is the best`} />
                      </td>
                    )}
                    <td>
                      <input type="text" value={rt.note} disabled={locked} onChange={(e) => props.setRating(id, (x) => ({ ...x, note: e.target.value }))} placeholder="optional" style={{ width: "100%" }} />
                    </td>
                    {!blind && (
                      <td className="muted small">
                        {r.trace ? `${Math.round(r.trace.ms / 1000)} s · $${r.trace.usd.toFixed(3)}${r.trace.deeplChars ? ` · DeepL ${r.trace.deeplChars} chars` : ""}` : "—"}
                        {r.trace && r.trace.calls > 1 && (
                          <div>
                            {r.trace.diagnosed} diagnosed · {r.trace.applied} repaired
                          </div>
                        )}
                        {qa && (
                          <div>
                            QA: {qa.errors} errors · {qa.warnings} warnings
                          </div>
                        )}
                      </td>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {allDone && (
        <div className="row">
          {!locked && <input className="name" placeholder="Your name" value={props.rater} onChange={(e) => props.setRater(e.target.value)} aria-label="Your name" />}
          <button className="btn" onClick={props.onSave} disabled={locked || props.running || !scorable.length || missing.length > 0}>
            {locked ? "Saved — systems revealed" : "Save my judgment (and reveal)"}
          </button>
          {!locked && scorable.length > 0 && missing.length > 0 && <span className="small muted">Still needed: {missing.join(", and ")}.</span>}
          {props.saved === "shared" && <span className="small muted">Your rating is saved.</span>}
          {props.saved === "local" && <span className="small muted">The shared store is unavailable: kept in this browser only.</span>}
        </div>
      )}
    </section>
  );
}
