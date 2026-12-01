import Link from "next/link";
import { DOMAIN_INFO, DOMAINS } from "@/lib/types";

// The first page: choose the subject. Each has its own termbase, published examples, style
// guides and magazine passages; the systems and the editor are the same.

export default function Home() {
  return (
    <main className="page home">
      <h1 className="page-title">What are you translating?</h1>
      <div className="domain-cards">
        {DOMAINS.map((d) => (
          <Link key={d} href={`/${d}`} className={`domain-card ${d}`}>
            <span className="kicker">{DOMAIN_INFO[d].magazine}</span>
            <span className="domain-name">{DOMAIN_INFO[d].name}</span>
            <span className="domain-blurb">{DOMAIN_INFO[d].blurb}</span>
            <span className="domain-dirs">From French or English into French, English and (Swiss) German</span>
            <span className="domain-go" aria-hidden>
              Open →
            </span>
          </Link>
        ))}
      </div>
    </main>
  );
}
