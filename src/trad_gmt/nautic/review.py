"""Where the desk's German differs from Skippers' own, and which differences are systematic.

1. ``bundle``: a nautism bundle with the review issues held out of the memory too, so a
   passage never finds its own published German among the examples.
2. ``translate``: Skippers passages translated by the local desk (started with
   ``BUNDLE_NAUTIC`` pointing at that bundle): Claude's draft (no editor) and DeepL alone, the
   two drafts every system starts from.
3. ``score``: chrF of each system against Skippers' German.
4. ``analyse``: Claude lists, passage by passage, how each draft differs from Skippers' German,
   sorts the differences (term, convention, phrasing, error, Skippers' own adaptation…) and
   states a general rule when there is one. ``report`` groups the rules over all passages:
   what recurs goes to the termbase (``trad_gmt.nautic.house``) or the style guide
   (``trad_gmt.nautic.style``), after checking it against the whole magazine.

    uv run trad-gmt nautic review bundle
    BUNDLE_NAUTIC=$PWD/data/nautic/review/bundle-nautic.json.gz npx next start -p 3457  (webapp/)
    uv run trad-gmt nautic review translate --url http://localhost:3457
    uv run trad-gmt nautic review score | analyse | report
"""

import json
import logging
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from pydantic import BaseModel
from sacrebleu.metrics import CHRF

from trad_gmt.nautic.export import NauticExport, export, load_segments, samples
from trad_gmt.nautic.skippers import TEST_ISSUE
from trad_gmt.nautic.store import NAUTIC
from trad_gmt.nautic.terms import MODEL, _client

log = logging.getLogger(__name__)

REVIEW = NAUTIC / "review"
REVIEW_ISSUES = ["99", "100"]
SYSTEMS = ("claude", "deepl")


class ReviewConfig(BaseModel):
    name: str = "review"
    issues: list[str] = REVIEW_ISSUES
    n: int = 60
    url: str = "http://localhost:3457"
    effort: str = "high"
    workers: int = 4
    # the full desk systems (draft + editor) rather than the two raw drafts
    full: bool = False

    @property
    def runs(self) -> Path:
        return REVIEW / f"{self.name}.jsonl"

    @property
    def diffs(self) -> Path:
        return REVIEW / f"{self.name}-differences.jsonl"


def bundle() -> Path:
    return export(
        NauticExport(out=REVIEW / "bundle-nautic.json.gz", hold_out=[TEST_ISSUE, *REVIEW_ISSUES])
    )


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _stream(client: httpx.Client, path: str, body: dict) -> tuple[str, dict]:
    with client.stream("POST", path, json=body, timeout=600) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line.strip():
                continue
            e = json.loads(line)
            if e["t"] == "error":
                raise RuntimeError(e["message"])
            if e["t"] == "done":
                return e["text"], e["usage"]
    raise RuntimeError(f"{path}: stream ended early")


def _one(client: httpx.Client, p: dict, cfg: ReviewConfig) -> dict:
    base = {"domain": "nautic", "src": "fr", "lang": "de", "source": p["fr"], "swiss": True}
    pruned = client.post(
        "/api/terms", json={"text": p["fr"], "src": "fr", "domain": "nautic"}, timeout=300
    ).json()
    drop = [d["key"] for d in pruned.get("drop", [])]
    claude, cu = _stream(
        client, "/api/translate", {**base, "step": "draft", "effort": cfg.effort, "dropTerms": drop}
    )
    deepl, _ = _stream(client, "/api/deepl", base)
    return {
        "id": p["id"],
        "title": p["title"],
        "fr": p["fr"],
        "skippers": p["de"],
        "claude": claude,
        "deepl": deepl,
        "usage": {"claude": cu, "prune": pruned.get("usage")},
    }


def apply_edits(draft: str, edits: list[dict]) -> tuple[str, list[dict]]:
    """The desk's ``applyEdits`` (components/run.ts) without its QA veto: each edit replaces a
    span that occurs exactly once and keeps the paragraph structure."""
    text = draft
    out = []
    for e in edits:
        n = text.count(e["before"]) if e["before"] else 0
        ok = n == 1 and e["before"] != e["after"] and ("\n" in e["before"]) == ("\n" in e["after"])
        if ok:
            text = text.replace(e["before"], e["after"], 1)
        out.append({**e, "applied": ok})
    return text, out


def _editor(
    client: httpx.Client, base: dict, draft: str, draft_by: str | None
) -> tuple[str, dict, dict]:
    """The desk's editor: diagnose the draft, then repair the diagnosed spans (no QA flags)."""
    origin = {"draftBy": draft_by} if draft_by else {}
    text, du = _stream(
        client,
        "/api/translate",
        {**base, "step": "diagnose", "draft": draft, "issues": [], **origin},
    )
    errors = [e for e in json.loads(text)["errors"] if e["span"].strip()]
    usage = {"diagnose": du}
    final, edits = draft, []
    if errors:
        text, ru = _stream(
            client,
            "/api/translate",
            {**base, "step": "repair", "draft": draft, "errors": errors, **origin},
        )
        final, edits = apply_edits(draft, json.loads(text)["edits"])
        usage["repair"] = ru
    return final, {"errors": errors, "edits": edits}, usage


def _one_full(client: httpx.Client, p: dict, cfg: ReviewConfig) -> dict:
    """Both default desk systems: Claude draft + editor, and DeepL + editor."""
    base = {"domain": "nautic", "src": "fr", "lang": "de", "source": p["fr"], "swiss": True}
    pruned = client.post(
        "/api/terms", json={"text": p["fr"], "src": "fr", "domain": "nautic"}, timeout=300
    ).json()
    base |= {"effort": cfg.effort, "dropTerms": [d["key"] for d in pruned.get("drop", [])]}
    draft, cu = _stream(client, "/api/translate", {**base, "step": "draft"})
    deepl, _ = _stream(client, "/api/deepl", base)
    claude, ce, cus = _editor(client, base, draft, None)
    deepl_claude, de, dus = _editor(client, base, deepl, "DeepL")
    return {
        "id": p["id"],
        "title": p["title"],
        "fr": p["fr"],
        "skippers": p["de"],
        "claude_draft": draft,
        "claude": claude,
        "deepl": deepl,
        "deepl_claude": deepl_claude,
        "editor": {"claude": ce, "deepl_claude": de},
        "usage": {
            "prune": pruned.get("usage"),
            "draft": cu,
            **{f"claude.{k}": v for k, v in cus.items()},
            **{f"deepl_claude.{k}": v for k, v in dus.items()},
        },
    }


def translate(cfg: ReviewConfig) -> Path:
    passages = samples(load_segments(), n=cfg.n, issues=cfg.issues)
    done = {r["id"] for r in _read(cfg.runs)}
    todo = [p for p in passages if p["id"] not in done]
    log.info("%d passages, %d to translate", len(passages), len(todo))
    cfg.runs.parent.mkdir(parents=True, exist_ok=True)
    one = _one_full if cfg.full else _one
    with (
        httpx.Client(base_url=cfg.url) as client,
        ThreadPoolExecutor(cfg.workers) as pool,
        cfg.runs.open("a", encoding="utf-8") as out,
    ):
        futures = [pool.submit(one, client, p, cfg) for p in todo]
        for i, f in enumerate(futures):
            try:
                out.write(json.dumps(f.result(), ensure_ascii=False) + "\n")
                out.flush()
            except Exception as exc:  # noqa: BLE001 - a failed passage is retried on the next run
                log.warning("%s: %s", todo[i]["id"], exc)
            log.info("%d / %d", i + 1, len(todo))
    return cfg.runs


def usd(runs: list[dict]) -> float:
    """Claude list price of the drafts and pruning calls (Opus 5.5, USD per million tokens)."""
    price = {"input": 4, "output": 20, "cacheRead": 0.2, "cacheWrite": 5}
    return sum(
        u.get(k, 0) * v / 1e6
        for r in runs
        for u in r["usage"].values()
        if u
        for k, v in price.items()
    )


def score(cfg: ReviewConfig) -> dict:
    runs = _read(cfg.runs)
    refs = [[r["skippers"] for r in runs]]
    out: dict = {"passages": len(runs), "claude_usd": round(usd(runs), 2)}
    for s in ("claude_draft", "claude", "deepl", "deepl_claude"):
        if runs and s in runs[0]:
            out[s] = round(CHRF().corpus_score([r[s] for r in runs], refs).score, 1)
    return out


ANALYSE_SYSTEM = """\
You are the chief sub-editor of the German edition of Skippers, a Swiss sailing and yachting \
magazine. For each passage you get the French original, the German Skippers printed, and two \
machine translations of the French (A and B). The machine translations are meant to read as \
if Skippers' own translators had written them.

List the places where A or B differs from Skippers' German in a way a Skippers sub-editor \
would notice. Ignore differences of word order or synonym choice that neither improve nor \
worsen the text.

For each difference:
- fr: the French words concerned (short, exact).
- skippers: what Skippers printed for them ("" if Skippers left them out).
- a, b: what A and B wrote ("" when that system matches Skippers here).
- category:
  - "term": a nautical or technical word, a fixed expression of sailing, racing or \
boatbuilding, or a name of a part, manoeuvre, class or event;
  - "convention": typography, numbers, units, prices, dates, quotation marks, capitals, \
abbreviations, spelling, how names and titles are written;
  - "phrasing": general wording, idiom, register, sentence structure where Skippers' version \
is clearly more natural or more journalistic;
  - "error": the machine German is wrong (meaning, grammar) whatever Skippers did;
  - "omission" / "addition": the machine translation drops or adds information;
  - "adaptation": Skippers rewrote, cut or added freely — a translation should not copy it;
  - "noise": Skippers' text does not match the French (other text, misaligned extract).
- better: "skippers" if Skippers' choice is better, "equal" if both are acceptable, "machine" \
if the machine version is better.
- rule: when the difference follows a pattern that would recur in other Skippers texts, the \
general rule a translator should follow, in English, quoting the German exactly (e.g. \
"'chantier' (boat builder) → 'Werft'", "prices: 'CHF 1950.–'", "'au portant' → 'auf \
Vorwindkursen'"); "" for a one-off.

Return every difference that matters, and nothing else.\
"""

ANALYSE_SCHEMA = {
    "type": "object",
    "properties": {
        "differences": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "fr": {"type": "string"},
                    "skippers": {"type": "string"},
                    "a": {"type": "string"},
                    "b": {"type": "string"},
                    "category": {
                        "type": "string",
                        "enum": [
                            "term",
                            "convention",
                            "phrasing",
                            "error",
                            "omission",
                            "addition",
                            "adaptation",
                            "noise",
                        ],
                    },
                    "better": {"type": "string", "enum": ["skippers", "equal", "machine"]},
                    "rule": {"type": "string"},
                },
                "required": ["fr", "skippers", "a", "b", "category", "better", "rule"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["differences"],
    "additionalProperties": False,
}


def _analyse_one(r: dict, effort: str) -> dict:
    user = (
        f"<french>\n{r['fr']}\n</french>\n\n<skippers>\n{r['skippers']}\n</skippers>\n\n"
        f"<a>\n{r['claude']}\n</a>\n\n<b>\n{r['deepl']}\n</b>"
    )
    with _client().messages.stream(
        model=MODEL,
        max_tokens=32000,
        thinking={"type": "adaptive"},
        system=ANALYSE_SYSTEM,
        messages=[{"role": "user", "content": user}],
        output_config={
            "effort": effort,
            "format": {"type": "json_schema", "schema": ANALYSE_SCHEMA},
        },
    ) as stream:
        msg = stream.get_final_message()
    text = "".join(b.text for b in msg.content if b.type == "text")
    u = msg.usage
    return {
        "id": r["id"],
        "differences": json.loads(text)["differences"],
        "usd": (u.input_tokens * 4 + u.output_tokens * 20) / 1e6,
    }


def analyse(cfg: ReviewConfig, effort: str = "medium") -> Path:
    runs = _read(cfg.runs)
    done = {d["id"] for d in _read(cfg.diffs)}
    todo = [r for r in runs if r["id"] not in done]
    with ThreadPoolExecutor(cfg.workers) as pool, cfg.diffs.open("a", encoding="utf-8") as out:
        futures = [pool.submit(_analyse_one, r, effort) for r in todo]
        for i, f in enumerate(futures):
            try:
                out.write(json.dumps(f.result(), ensure_ascii=False) + "\n")
                out.flush()
            except Exception as exc:  # noqa: BLE001
                log.warning("%s: %s", todo[i]["id"], exc)
            log.info("%d / %d", i + 1, len(todo))
    return cfg.diffs


def report(cfg: ReviewConfig) -> str:
    """Counts by category and system, then every stated rule with the passages it came from."""
    rows = [dict(d, id=x["id"]) for x in _read(cfg.diffs) for d in x["differences"]]
    lines = [f"{len(rows)} differences in {len(_read(cfg.diffs))} passages"]
    lines.append(
        f"analysis cost ≈ ${sum(x['usd'] for x in _read(cfg.diffs)):.2f}; "
        f"drafts ≈ ${usd(_read(cfg.runs)):.2f}"
    )
    by = Counter((d["category"], "a" if d["a"] else "", "b" if d["b"] else "") for d in rows)
    cats: dict[str, Counter[str]] = defaultdict(Counter)
    for (cat, a, b), n in by.items():
        if a:
            cats[cat]["claude"] += n
        if b:
            cats[cat]["deepl"] += n
    lines.append("\ncategory: claude / deepl")
    for cat, c in sorted(cats.items(), key=lambda kv: -sum(kv[1].values())):
        lines.append(f"  {cat}: {c['claude']} / {c['deepl']}")
    lines.append("\nrules (category, better, systems, passage): rule — fr | skippers | a | b")
    for d in sorted(
        (d for d in rows if d["rule"]), key=lambda d: (d["category"], d["rule"].lower())
    ):
        who = "+".join(s for s, k in (("claude", "a"), ("deepl", "b")) if d[k])
        lines.append(
            f"- [{d['category']}/{d['better']}/{who}] {d['rule']} — {d['fr']} | "
            f"{d['skippers']} | {d['a']} | {d['b']}"
        )
    return "\n".join(lines)
