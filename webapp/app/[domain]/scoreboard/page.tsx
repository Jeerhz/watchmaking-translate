import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import Scoreboard from "@/components/Scoreboard";
import { resultsOpen } from "@/lib/server/results-access";
import { DOMAIN_INFO, isDomain } from "@/lib/types";

// checked on every request, never prerendered
export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ domain: string }> }): Promise<Metadata> {
  const { domain } = await params;
  return { title: isDomain(domain) ? `Scoreboard · ${DOMAIN_INFO[domain].name} — GMT Translation Desk` : "GMT Translation Desk" };
}

export default async function ScoreboardPage({ params }: { params: Promise<{ domain: string }> }) {
  const { domain } = await params;
  if (!isDomain(domain)) notFound();
  if (!(await resultsOpen())) redirect(`/results?next=/${domain}/scoreboard`);
  return <Scoreboard key={domain} domain={domain} />;
}
