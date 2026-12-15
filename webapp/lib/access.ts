// Shared-code gate: the site is open when ACCESS_CODE is unset (local dev); otherwise every
// page and API route needs the cookie set by /api/login.

export const COOKIE = "gmt_access";

export async function accessToken(code: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`gmt-desk:${code}`));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

// The evaluation results (/results) have their own code, RESULTS_CODE, and their own cookie: the
// desk's code does not open them. Without RESULTS_CODE the page stays closed, in development too.
export const RESULTS_COOKIE = "gmt_results";

export const resultsToken = (code: string): Promise<string> => accessToken(`results:${code}`);
