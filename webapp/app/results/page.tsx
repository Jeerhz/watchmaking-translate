import type { Metadata } from "next";
import Link from "next/link";
import ResultsLogin from "@/components/ResultsLogin";
import { candidateLabel } from "@/lib/candidates";
import { AUTOMATIC, ENOUGH, results, type Comparison, type Direction, type Results } from "@/lib/server/results";
import { resultsOpen } from "@/lib/server/results-access";
import { STORE } from "@/lib/server/store";
import { DOMAIN_INFO, DOMAINS, isDomain, LANG_NAME, pairName, type Domain, type Lang } from "@/lib/types";

export const dynamic = "force-dynamic";
export const maxDuration = 60;
export const metadata: Metadata = { title: "Evaluation results — GMT Translation Desk", robots: { index: false, follow: false } };

const day = (iso: string) => new Date(iso).toLocaleString("en-GB", { timeZone: "Europe/Zurich", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const BADGE = { Now: "error", Next: "warn", Later: "info" } as const;

export default async function ResultsPage({ searchParams }: { searchParams: Promise<{ domain?: string | string[] }> }) {
  if (!(await resultsOpen())) return <ResultsLogin />;

  const asked = (await searchParams).domain;
  const domain: Domain = isDomain(asked) ? asked : "nautic";
  const data = STORE.configured ? await results(domain).catch(() => null) : null;
  return (
    <main className="page" style={{ maxWidth: 1180 }}>
      <div style={{ display: "grid", gap: 10 }}>
        <div className="panel-head">
          <h1 className="page-title">Evaluation results</h1>
          <div className="seg domain-switch" role="group" aria-label="Subject">
            {DOMAINS.map((d) => (
              <Link key={d} href={`/results?domain=${d}`} prefetch={false} aria-current={d === domain ? "true" : undefined}>
                {DOMAIN_INFO[d].name}
              </Link>
            ))}
          </div>
        </div>
        {data && (
          <p className="lede">
            {data.total} rating{data.total === 1 ? "" : "s"}
            {data.last ? `, the latest on ${day(data.last)}` : ""}. The page reads the desk’s ratings each time it is opened.
            {data.tests ? ` ${data.tests} rating${data.tests === 1 ? "" : "s"} under a name starting with “test” left out.` : ""}{" "}
            <Link href={`/${domain}/scoreboard`} prefetch={false}>
              Open the Scoreboard
            </Link>
          </p>
        )}
      </div>
      {data ? <Body data={data} /> : <div className="notice err">The ratings could not be read. Reload the page in a minute.</div>}
    </main>
  );
}

function Body({ data }: { data: Results }) {
  const { domain } = data;
  return (
    <>
      <section className="panel">
        <h2>What to do</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th style={{ width: 70 }}>When</th>
                <th>Action</th>
                <th>Why</th>
              </tr>
            </thead>
            <tbody>
              {data.actions.map((a) => (
                <tr key={a.what}>
                  <td>
                    <span className={`badge ${BADGE[a.priority]}`}>{a.priority}</span>
                  </td>
                  <td>
                    <b>{a.what}</b>
                  </td>
                  <td className="muted">{a.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!data.actions.length && <p className="muted small">Nothing to do for now.</p>}
        </div>
      </section>

      <section className="panel" style={{ gap: 28 }}>
        <h2>What the ratings say</h2>
        {data.directions.map((d) => (
          <DirectionBlock key={d.pair} d={d} days={data.days} />
        ))}
      </section>

      {data.marked.length > 0 && (
        <section className="panel">
          <h2>Errors marked by raters</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Severity</th>
                  <th>Wording, in context</th>
                  <th>Translation</th>
                  <th>Rater</th>
                </tr>
              </thead>
              <tbody>
                {data.marked.map((m, i) => (
                  <tr key={i}>
                    <td>
                      <span className={`badge ${m.severity === "major" ? "error" : "warn"}`}>{m.severity}</span>
                    </td>
                    <td lang={m.pair.split(">")[1]}>
                      <span className="muted">{m.before}</span>
                      <b>{m.text}</b>
                      <span className="muted">{m.after}</span>
                    </td>
                    <td className="small">
                      {candidateLabel(m.system, domain)}
                      <div className="muted">{pairName(m.pair)}</div>
                    </td>
                    <td className="small">
                      {m.rater}
                      <div className="muted">{day(m.at)}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {data.notes.length > 0 && (
        <section className="panel">
          <h2>Notes from raters</h2>
          {data.notes.map((n, i) => (
            <div key={i} className="change">
              <div>{n.text}</div>
              <div className="why">
                {n.rater} on {candidateLabel(n.system, domain)}, {pairName(n.pair)}, {day(n.at)}
              </div>
            </div>
          ))}
        </section>
      )}

      {data.ratings.length > 0 && (
        <section className="panel">
          <h2>Every rating</h2>
          {data.ratings.map((j) => (
            <details key={j.id}>
              <summary>
                {day(j.at)} · {j.rater} · {pairName(j.pair ?? `fr>${j.lang}`)} · {j.candidates.map((c) => `${candidateLabel(c.system, domain)} ${c.score ?? "not scored"}`).join(", ")}
              </summary>
              <div style={{ display: "grid", gap: 12, padding: "12px 0 16px" }}>
                <div className="muted small src-quote" style={{ whiteSpace: "pre-wrap" }}>
                  {j.source}
                </div>
                {j.candidates.map((c) => (
                  <div key={c.system} style={{ display: "grid", gap: 4 }}>
                    <div className="label">
                      {candidateLabel(c.system, domain)} · {c.score ?? "not scored"}
                      {j.candidates.length > 1 && j.best === c.system ? " · chosen best" : ""}
                    </div>
                    <div lang={j.lang} style={{ whiteSpace: "pre-wrap" }}>
                      {c.text}
                    </div>
                  </div>
                ))}
              </div>
            </details>
          ))}
        </section>
      )}

      <Comparisons rows={data.comparisons} domain={domain} />

      <section className="panel">
        <h2>What the automatic tests said before</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Test</th>
                <th>Result</th>
                <th>What it means</th>
              </tr>
            </thead>
            <tbody>
              {AUTOMATIC[domain].map((a) => (
                <tr key={a.test}>
                  <td>{a.test}</td>
                  <td>{a.result}</td>
                  <td>{a.meaning}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <p className="muted small" style={{ margin: 0, maxWidth: "78ch" }}>
        Scores run from 0 (unusable) through 50 (needs real editing) to 100 (publishable as is). The readings and actions follow fixed rules applied to the saved ratings; no model writes
        them. Under {ENOUGH} ratings in a direction, treat them as a first impression.
      </p>
    </>
  );
}

const langName = (l: string) => LANG_NAME[l as Lang] ?? l;

function Comparisons({ rows, domain }: { rows: Comparison[]; domain: Domain }) {
  const items = rows.flatMap((r) => r.items);
  const found = items.reduce((n, i) => n + i.found, 0);
  const repaired = items.reduce((n, i) => n + i.repaired, 0);
  const clean = items.filter((i) => !i.found && !i.flags).length;
  const published = DOMAIN_INFO[domain].published;
  return (
    <section className="panel">
      <h2>Every comparison, rated or not</h2>
      {rows.length === 0 ? (
        <p className="muted small">No comparison recorded.</p>
      ) : (
        <>
          <p style={{ margin: 0 }}>
            {rows.length} comparison{rows.length === 1 ? "" : "s"}, {items.length} translation{items.length === 1 ? "" : "s"}. The desk’s own checks found nothing in {clean} of them. Its editor found{" "}
            {found} problem{found === 1 ? "" : "s"} in all and repaired {repaired}. <b>This is the desk checking itself, not a translator’s opinion.</b>
          </p>
          <p className="muted small" style={{ margin: 0 }}>
            Until 15 December 2026 the desk kept only numbers: for those comparisons the translations are lost, and the passage is found by its length. Since then the text, the translations and the
            name typed are kept.
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th style={{ width: 110 }}>When, who</th>
                  <th>Text</th>
                  <th style={{ width: 300 }}>What the desk’s checks found</th>
                  <th style={{ width: 90 }}>Rating</th>
                  <th className="num">Cost</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((c) => {
                  const text = c.source ?? (c.passages.length === 1 ? c.passages[0].source : null);
                  const many = c.items.some((i) => i.system !== "claude");
                  return (
                    <tr key={c.id}>
                      <td className="small">
                        {day(c.at)}
                        <div className="muted">{c.by ?? "no name"}</div>
                      </td>
                      <td>
                        <div className="small muted">
                          {c.words} words
                          {c.passages.length ? `, ${c.certain ? "" : "probably "}${c.passages.map((p) => p.label).join(" or ")}` : c.certain ? ", pasted text" : ", passage unknown"}
                        </div>
                        {text && <div>{text.length > 110 ? `${text.slice(0, 110).trimEnd()}…` : text}</div>}
                        <details>
                          <summary>Show the texts</summary>
                          <div style={{ display: "grid", gap: 14, padding: "8px 0 12px" }}>
                            {c.source && <Text label="Source" body={c.source} />}
                            {c.passages.map((p) => (
                              <div key={p.id} style={{ display: "grid", gap: 14 }}>
                                {!c.source && <Text label={`Source, ${p.label}`} body={p.source} />}
                                {p.published.map((t) => (
                                  <Text key={t.lang} label={`${langName(t.lang)}, ${published}’${published.endsWith("s") ? "" : "s"} published text`} body={t.text} lang={t.lang} />
                                ))}
                              </div>
                            ))}
                            {c.items.map((i) => (
                              <div key={i.pair + i.system} style={{ display: "grid", gap: 6 }}>
                                <Text label={`${langName(i.lang)}, ${i.label}`} body={i.text ?? "Not kept."} lang={i.text ? i.lang : undefined} />
                                {i.problems.map((p, k) => (
                                  <div key={k} className="small muted">
                                    The editor’s finding in the draft ({p.severity}, {p.category}): “{p.span}”. {p.explanation}
                                  </div>
                                ))}
                              </div>
                            ))}
                          </div>
                        </details>
                      </td>
                      <td className="small">
                        {c.items.map((i) => (
                          <div key={i.pair + i.system}>
                            {langName(i.lang)}
                            {many ? `, ${i.label}` : ""}:{" "}
                            {i.found || i.flags ? (
                              <>
                                {i.found > 0 && `${i.found} problem${i.found === 1 ? "" : "s"} (${i.kinds.join(", ")}), ${i.repaired === i.found ? "repaired" : `${i.repaired} repaired`}`}
                                {i.found > 0 && i.flags > 0 && "; "}
                                {i.flags > 0 && <b>{`${i.flags} automatic flag${i.flags === 1 ? "" : "s"} left`}</b>}
                              </>
                            ) : (
                              "nothing"
                            )}
                          </div>
                        ))}
                      </td>
                      <td className="small">
                        {c.items.map((i) => (
                          <div key={i.pair + i.system}>{i.rated ? `${langName(i.lang)} ${i.score ?? "not scored"}` : <span className="muted">not rated</span>}</div>
                        ))}
                      </td>
                      <td className="num small">${c.usd.toFixed(2)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

function Text({ label, body, lang }: { label: string; body: string; lang?: string }) {
  return (
    <div style={{ display: "grid", gap: 4 }}>
      <div className="label">{label}</div>
      <div lang={lang} style={{ whiteSpace: "pre-wrap" }}>
        {body}
      </div>
    </div>
  );
}

function DirectionBlock({ d, days }: { d: Direction; days: number }) {
  return (
    <div style={{ display: "grid", gap: 10 }}>
      <h3>{d.name}</h3>
      <p style={{ margin: 0 }}>
        <b>{d.verdict}</b> {d.reading.join(" ")}
      </p>
      <p className="muted small" style={{ margin: 0 }}>
        Last {days} days: {d.compared} comparison{d.compared === 1 ? "" : "s"} run, {d.rated} rated.
      </p>
      {d.systems.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Translation</th>
                <th className="num">Rated</th>
                <th className="num">Average score</th>
                <th className="num">Lowest to highest</th>
                <th className="num" title="Only when it was shown beside another translation">Chosen best</th>
                <th className="num">Major errors</th>
                <th className="num">Minor errors</th>
              </tr>
            </thead>
            <tbody>
              {d.systems.map((s) => (
                <tr key={s.id}>
                  <td>{s.label}</td>
                  <td className="num">{s.n}</td>
                  <td className="num">
                    <b>{s.score === null ? "—" : s.score.toFixed(0)}</b>
                  </td>
                  <td className="num">{s.low === null ? "—" : `${s.low} to ${s.high}`}</td>
                  <td className="num">
                    {s.seen ? `${s.best} of ${s.seen}` : "—"}
                  </td>
                  <td className="num">{s.major}</td>
                  <td className="num">{s.minor}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
