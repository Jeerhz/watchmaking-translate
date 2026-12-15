import { RESULTS_COOKIE, resultsToken } from "@/lib/access";

export async function POST(req: Request): Promise<Response> {
  const { code } = (await req.json().catch(() => ({}))) as { code?: unknown };
  const expected = process.env.RESULTS_CODE;
  if (!expected || typeof code !== "string" || (await resultsToken(code)) !== (await resultsToken(expected))) {
    await new Promise((r) => setTimeout(r, 1000)); // slow down guessing
    return Response.json({ ok: false }, { status: 401 });
  }
  const res = Response.json({ ok: true });
  const maxAge = 60 * 60 * 24 * 7;
  res.headers.append("set-cookie", `${RESULTS_COOKIE}=${await resultsToken(expected)}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${maxAge}`);
  return res;
}
