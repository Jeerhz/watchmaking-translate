"""What each part of the nautism desk contributes, measured on held-out Skippers passages.

The same passages go through variants of the desk — a component switched off (examples,
termbase, style guide), another effort, another bundle or another model — and each variant is
compared with the baseline by paired bootstrap on chrF against Skippers' own translation
(``compare``), and by how it follows the termbase (``term_use``). Only Claude's draft is run:
the editor barely changes it (``trad_gmt.nautic.review``, second round) and costs four times as
much. Term pruning is paid once per passage and cached.

A variant that needs another bundle or model is another local desk:

    (webapp) npx next build
    BUNDLE_NAUTIC=<bundle> [DESK_MODEL=<model id>] npx next start -p <port>

    from trad_gmt.nautic import ablation as ab
    ps = ab.passages(40)
    ab.run(ab.Variant(name="full-low", effort="low"), ps)
    ab.run(ab.Variant(name="no-examples", effort="low", off=["examples"]), ps)
    print(ab.table("full-low", ["no-examples"]))

December 2026, French → German, 40 passages of issues 99–101 (memory and termbase without
them), drafts at effort low, $11.36 of Claude credit for everything below:

    variant                          chrF   vs base (95 % interval)   house terms
    desk as it was (base)            57.7                             91/93
    effort high                      57.5   −0.1 (−0.7 to +0.4)       90/93
    no examples                      57.7   +0.1 (−0.6 to +0.8)       91/93
    no termbase                      57.6   −0.0 (−0.7 to +0.7)       78/93
    no style guide                   57.2   −0.4 (−1.0 to +0.2)       91/93
    none of the three                56.8   −0.8 (−1.6 to −0.0)       77/93
    DeepL alone                      56.5   −1.2 (−2.1 to −0.2)       85/93
    audited termbase (new base)      57.7   +0.1 (−0.6 to +0.7)       91/93
      + skippers.ch German in memory 57.6   −0.2 (−0.7 to +0.3)       91/93
      Claude Sonnet 5.5              56.1   −1.6 (−2.5 to −0.9)       89/93
      Claude Haiku 5.5               55.5   −2.3 (−3.2 to −1.4)       89/93
      Claude Fable 5.2               57.4   −0.4 (−1.0 to +0.4)       90/93
    sense-checked termbase, whole    57.7   +0.0 (−0.5 to +0.5)       92/93
      skippers.ch archive (vs audited)

What it says. chrF against one free, condensed translation (Skippers' German is 7 % shorter
than a faithful one, and the PDF passages are noisy) cannot tell the variants of one model
apart: no single component moves it, and all three together are worth 0.8. The termbase is the
one component with a measurable effect — a listed equivalent gets used — so a wrong entry does
measurable harm: of the 105 matches where Skippers wrote something else, the desk wrote the
listed outside-source German 16 times, against 8 without any termbase ("plateforme" → "Deck",
"bout" → "Tau", "en cours de route" → "in Fahrt", "Motoryacht"). Hence the audit
(``trad_gmt.nautic.terms.contradicted``, the "seen in Skippers" label and the <glossary>
instruction of ``trad_gmt.nautic.prompts``): 16 → 8 with the same 91/93 and the same chrF, and
on 40 other passages 57.6 → 57.7 with 116/120 → 117/120. Opus 5.5 stays the model, and effort
low translates as well as high by both measures.
"""

import gzip
import json
import logging
import random
import re
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from pydantic import BaseModel
from sacrebleu.metrics import CHRF

from trad_gmt.nautic.export import load_segments, samples
from trad_gmt.nautic.review import REVIEW, _read, _stream

log = logging.getLogger(__name__)

HELD_OUT = ["99", "100", "101"]
PRUNE = REVIEW / "prune.jsonl"
# USD per million tokens: input, output, cache read, cache write (5 min)
PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-5-5": (4.0, 20.0, 0.2, 5.0),
    "claude-sonnet-5-5": (2.0, 10.0, 0.1, 2.5),
    "claude-haiku-5-5": (0.1, 0.5, 0.01, 0.125),
    "claude-fable-5-2": (8.0, 40.0, 0.2, 10.0),
}
_lock = threading.Lock()


class Variant(BaseModel):
    name: str
    url: str = "http://localhost:3457"
    off: list[str] = []
    effort: str = "high"
    lang: str = "de"
    # "claude": Claude's draft; "deepl": DeepL alone (free of Claude credit)
    system: str = "claude"

    @property
    def path(self) -> Path:
        return REVIEW / f"ab-{self.name}.jsonl"


def passages(n: int = 40, issues: list[str] | None = None, seed: int = 1) -> list[dict]:
    """Held-out Skippers passages (French with Skippers' German), the same for every variant."""
    issues = issues or HELD_OUT
    return samples(load_segments(HELD_OUT), n=n, seed=seed, issues=issues)


def _pruned(client: httpx.Client, p: dict, src: str = "fr") -> list[str]:
    """Termbase matches that are ordinary words in this passage (one cheap call, cached)."""
    with _lock:
        cache = {r["id"]: r["drop"] for r in _read(PRUNE)}
    if p["id"] in cache:
        return cache[p["id"]]
    r = client.post(
        "/api/terms", json={"text": p["fr"], "src": src, "domain": "nautic"}, timeout=300
    ).json()
    drop = [d["key"] for d in r.get("drop", [])]
    with _lock, PRUNE.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"id": p["id"], "drop": drop, "usage": r.get("usage")}) + "\n")
    return drop


def _one(client: httpx.Client, p: dict, v: Variant) -> dict:
    base = {"domain": "nautic", "src": "fr", "lang": v.lang, "source": p["fr"], "swiss": True}
    if v.system == "deepl":
        out, usage = _stream(client, "/api/deepl", base)
    else:
        body = {**base, "step": "draft", "effort": v.effort, "off": v.off}
        out, usage = _stream(client, "/api/translate", {**body, "dropTerms": _pruned(client, p)})
    return {"id": p["id"], "fr": p["fr"], "ref": p[v.lang], "out": out, "usage": usage}


def run(v: Variant, ps: list[dict], workers: int = 4) -> Path:
    done = {r["id"] for r in _read(v.path)}
    todo = [p for p in ps if p["id"] not in done]
    v.path.parent.mkdir(parents=True, exist_ok=True)
    with (
        httpx.Client(base_url=v.url) as client,
        ThreadPoolExecutor(workers) as pool,
        v.path.open("a", encoding="utf-8") as out,
    ):
        futures = [pool.submit(_one, client, p, v) for p in todo]
        for i, f in enumerate(futures):
            try:
                out.write(json.dumps(f.result(), ensure_ascii=False) + "\n")
                out.flush()
            except Exception as exc:  # noqa: BLE001 - a failed passage is retried on the next run
                log.warning("%s %s: %s", v.name, todo[i]["id"], exc)
    log.info("%s: %d passages, $%.2f", v.name, len(_read(v.path)), usd(v.name))
    return v.path


def _price(u: dict | None) -> float:
    if not u:
        return 0.0
    price = next((p for m, p in PRICES.items() if str(u.get("model", "")).startswith(m)), None)
    if not price:
        return 0.0
    keys = ("input", "output", "cacheRead", "cacheWrite")
    return sum(u.get(k, 0) * x for k, x in zip(keys, price, strict=True)) / 1e6


def usd(name: str) -> float:
    """Claude list price of a variant's calls (0 for DeepL), from each call's own model."""
    return sum(_price(r["usage"]) for r in _read(REVIEW / f"ab-{name}.jsonl"))


def spent() -> float:
    """Everything this study has cost: every variant's drafts and the term pruning."""
    drafts = sum(usd(f.stem.removeprefix("ab-")) for f in REVIEW.glob("ab-*.jsonl"))
    return drafts + sum(_price(r.get("usage")) for r in _read(PRUNE))


def _rows(name: str) -> dict[str, dict]:
    return {r["id"]: r for r in _read(REVIEW / f"ab-{name}.jsonl")}


def compare(base: str, other: str, boot: int = 1000, seed: int = 0) -> dict:
    """Corpus chrF of both variants on their common passages, the difference (other − base)
    and its 95 % interval by paired bootstrap over passages."""
    a, b = _rows(base), _rows(other)
    ids = sorted(set(a) & set(b))
    refs = [a[i]["ref"] for i in ids]
    chrf = CHRF()

    def score(rows: dict[str, dict], pick: list[int]) -> float:
        return chrf.corpus_score(
            [rows[ids[k]]["out"] for k in pick], [[refs[k] for k in pick]]
        ).score

    every = list(range(len(ids)))
    rng = random.Random(seed)
    diffs = []
    for _ in range(boot):
        pick = [rng.choice(every) for _ in every]
        diffs.append(score(b, pick) - score(a, pick))
    diffs.sort()
    words = sum(len(b[i]["out"].split()) for i in ids) / max(sum(len(r.split()) for r in refs), 1)
    return {
        "variant": other,
        "n": len(ids),
        "chrf": round(score(b, every), 1),
        "base": round(score(a, every), 1),
        "diff": round(score(b, every) - score(a, every), 2),
        "low": round(diffs[int(0.025 * boot)], 2),
        "high": round(diffs[int(0.975 * boot)], 2),
        "length": round(words, 2),
        "usd": round(usd(other), 2),
    }


def term_use(names: list[str], bundle: Path = REVIEW / "bundle-nautic.json.gz") -> list[dict]:
    """How each variant follows the termbase of ``bundle`` (the one of before the audit, by
    default), on the variants' common passages. ``agree``: of the matches whose first listed
    German is in Skippers' translation, those where the variant has it too. ``forced``: of the
    matches where Skippers wrote something else, those where the variant writes the listed
    German anyway, by the source of the entry."""
    glossary = json.loads(gzip.decompress(bundle.read_bytes()))["glossary"]
    listed = [(g["fr"], g["de"][0][0], g["de"][0][1]) for g in glossary if g["de"]]
    rows = {n: _rows(n) for n in names}
    ids = sorted(set.intersection(*(set(r) for r in rows.values())))
    first = rows[names[0]]

    def has(text: str, term: str) -> bool:
        flags = re.IGNORECASE if term.islower() else 0
        return re.search(r"(?<!\w)" + re.escape(term), text, flags) is not None

    def in_source(text: str, fr: str) -> bool:
        return re.search(r"(?<!\w)" + re.escape(fr) + r"s?(?!\w)", text, re.IGNORECASE) is not None

    found = [(i, de, src) for i in ids for fr, de, src in listed if in_source(first[i]["fr"], fr)]
    used = [(i, de, src) for i, de, src in found if has(first[i]["ref"], de)]
    other = [(i, de, src) for i, de, src in found if not has(first[i]["ref"], de)]
    out = []
    for n in names:
        forced = Counter(src for i, de, src in other if has(rows[n][i]["out"], de))
        agree = sum(has(rows[n][i]["out"], de) for i, de, _ in used)
        out.append({"variant": n, "agree": f"{agree}/{len(used)}", "forced": dict(forced)})
    return out


def table(base: str, others: list[str]) -> str:
    lines = ["variant | n | chrF | vs base | 95 % interval | length / Skippers | $"]
    lines.append(f"{base} | {len(_rows(base))} | {compare(base, base, boot=1)['chrf']} | | | |")
    for o in others:
        c = compare(base, o)
        lines.append(
            f"{c['variant']} | {c['n']} | {c['chrf']} | {c['diff']:+} | "
            f"{c['low']:+} to {c['high']:+} | {c['length']} | {c['usd']}"
        )
    return "\n".join(lines)
