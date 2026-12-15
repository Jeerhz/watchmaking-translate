"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { DOMAIN_INFO, DOMAINS, isDomain } from "@/lib/types";

// /architecture and /roadmap document how the system was built; they stay reachable by address.

export default function Nav() {
  const path = usePathname();
  if (path === "/login") return null;
  const first = path.split("/")[1];
  const domain = isDomain(first) ? first : null;
  const rest = domain ? path.slice(domain.length + 1) : "";
  const links = domain
    ? [
        { href: `/${domain}`, label: "Compare" },
        { href: `/${domain}/translator`, label: "Translator" },
        // the Scoreboard needs the results code: it is linked from /results only
      ]
    : [];
  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Link href="/" className="brand" aria-label="GMT Translation Desk — choose a subject">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/gmt-logo.png" alt="GMT" width={70} height={30} className="gmt-logo" />
          <span>Translation Desk</span>
        </Link>
        {domain && (
          <div className="seg domain-switch" role="group" aria-label="Subject">
            {DOMAINS.map((d) => (
              <Link key={d} href={`/${d}${rest}`} aria-current={d === domain ? "true" : undefined}>
                {DOMAIN_INFO[d].name}
              </Link>
            ))}
          </div>
        )}
        <nav className="nav" aria-label="Main">
          {links.map((l) => (
            <Link key={l.href} href={l.href} aria-current={path === l.href ? "page" : undefined}>
              {l.label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
