import type { Metadata } from "next";
import { cookies } from "next/headers";
import Link from "next/link";
import ResultsLogin from "@/components/ResultsLogin";
import { RESULTS_COOKIE, resultsToken } from "@/lib/access";
import { candidateLabel } from "@/lib/candidates";
import { AUTOMATIC, ENOUGH, results, type Direction, type Results } from "@/lib/server/results";
import { STORE } from "@/lib/server/store";
import { DOMAIN_INFO, DOMAINS, isDomain, pairName, type Domain } from "@/lib/types";

export const dynamic = "force-dynamic";
export const maxDuration = 60;
export const metadata: Metadata = { title: "Evaluation results — GMT Translation Desk", robots: { index: false, follow: false } };

const day = (iso: string) => new Date(iso).toLocaleString("en-GB", { timeZone: "Europe/Zurich", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const BADGE = { Now: "error", Next: "warn", Later: "info" } as const;

export default async function ResultsPage({ searchParams }: { searchParams: Promise<{ domain?: string | string[] }> }) {
  const code = process.env.RESULTS_CODE;
  const cookie = (await cookies()).get(RESULTS_COOKIE)?.value;
  if (!code || cookie !== (await resultsToken(code))) return <ResultsLogin />;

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
            {data.tests ? ` ${data.tests} rating${data.tests === 1 ? "" : "s"} under a name starting with “test” left out.` : ""}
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
                      {j.best === c.system ? " · chosen best" : ""}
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
                <th className="num">Chosen best</th>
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
                    {s.best} of {s.seen}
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
