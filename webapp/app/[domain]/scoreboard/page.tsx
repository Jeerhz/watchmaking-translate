import type { Metadata } from "next";
import { notFound } from "next/navigation";
import Scoreboard from "@/components/Scoreboard";
import { DOMAIN_INFO, DOMAINS, isDomain } from "@/lib/types";

export const dynamicParams = false;
export const generateStaticParams = () => DOMAINS.map((domain) => ({ domain }));

export async function generateMetadata({ params }: { params: Promise<{ domain: string }> }): Promise<Metadata> {
  const { domain } = await params;
  return { title: isDomain(domain) ? `Scoreboard · ${DOMAIN_INFO[domain].name} — GMT Translation Desk` : "GMT Translation Desk" };
}

export default async function ScoreboardPage({ params }: { params: Promise<{ domain: string }> }) {
  const { domain } = await params;
  if (!isDomain(domain)) notFound();
  return <Scoreboard key={domain} domain={domain} />;
}
