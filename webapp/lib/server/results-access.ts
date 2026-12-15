// Whether this request may see results: /results, the Scoreboard and the store's downloads.

import { cookies } from "next/headers";
import { RESULTS_COOKIE, resultsToken } from "../access";

export async function resultsOpen(): Promise<boolean> {
  const cookie = (await cookies()).get(RESULTS_COOKIE)?.value;
  const code = process.env.RESULTS_CODE;
  return Boolean(code) && cookie === (await resultsToken(code!));
}

export const resultsDenied = (): Response => Response.json({ error: "results code required" }, { status: 401 });
