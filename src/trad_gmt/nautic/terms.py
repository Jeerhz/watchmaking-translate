"""Skippers usage: the French → German nautical terms the magazine's own translations use.

Claude reads Skippers' aligned French–German sentence pairs, a page's worth at a time, and
lists each nautical term with the German used for it in that pair (Message Batches API, half
price). The candidates are then checked against every pair: a French term is kept with a German
rendering only when that rendering appears in enough of the pairs whose French has the term,
so one-off paraphrases and model guesses drop out. Counts are kept with each entry.

    uv run trad-gmt nautic terms submit    # sends the batch, remembers its id
    uv run trad-gmt nautic terms collect   # waits for it, attests, writes data/nautic/skippers-terms/
"""

import json
import logging
import os
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from pydantic import BaseModel

from trad_gmt.io import SourceOutput
from trad_gmt.mt.glossary import term_key
from trad_gmt.mt.textnorm import tokens
from trad_gmt.nautic.skippers import TEST_ISSUE
from trad_gmt.nautic.store import NAUTIC, load, save
from trad_gmt.schemas import SourceInfo, TermEntry

log = logging.getLogger(__name__)

NAME = "skippers-terms"
STATE = NAUTIC / "terms-batch.json"
MODEL = "claude-opus-5-5"

SYSTEM = """\
You are a terminologist building the termbase of Skippers, a Swiss sailing and yachting \
magazine published in a French and a German edition. You are given aligned sentence pairs: a \
French sentence and the German the magazine published for it.

List the nautical terms of the French sentences together with the German the magazine used for \
each in that pair. Nautical terms: sailing and racing (points of sail, manoeuvres, rules, race \
formats, marks, boat classes as common nouns), boats and yachts (hull, deck, rig, sails, \
fittings, equipment, engine, layout), navigation and seamanship, weather and sea state, ports \
and marinas, boatbuilding and design. Include multi-word terms (grand-voile, bout-dehors, temps \
compensé, virement de bord, au près). Leave out proper names (boats, people, brands, clubs, \
events, places) and everyday words used in no nautical sense.

For each term:
- fr: the French term in dictionary form: singular, no article, infinitive for verbs, as \
the magazine spells it.
- de: the German rendering used in that pair, in dictionary form (nominative singular, \
infinitive), Swiss spelling (ss, never ß). If the German paraphrases, omits or generalises \
the term, leave the term out.
- pair: the number of the pair.

List each distinct (fr, de) once. Precision matters more than recall.\
"""

SCHEMA = {
    "type": "object",
    "properties": {
        "terms": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "fr": {"type": "string"},
                    "de": {"type": "string"},
                    "pair": {"type": "integer"},
                },
                "required": ["fr", "de", "pair"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["terms"],
    "additionalProperties": False,
}


class TermsConfig(BaseModel):
    chunk: int = 50  # sentence pairs per request
    min_score: float = 0.75
    effort: str = "medium"
    # attestation: in how many pairs whose French has the term the German must appear
    min_attested: int = 2
    min_share: float = 0.2
    # a house rule (priority 0): attested this often, in at least this share of the sentences
    house_attested: int = 4
    house_share: float = 0.5


def _client():  # noqa: ANN202 - anthropic client
    import anthropic

    key = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("CLAUDE_API_KEY")
    return anthropic.Anthropic(api_key=key)


def training_pairs(cfg: TermsConfig) -> pd.DataFrame:
    df = pd.DataFrame([s.model_dump() for s in load("skippers").segments])
    df = df[~df.doc_id.str.startswith(f"skippers:{TEST_ISSUE}:")]
    return df[df.de.notna() & (df.score_de >= cfg.min_score)].reset_index(drop=True)


def requests(cfg: TermsConfig) -> list[dict]:
    df = training_pairs(cfg)
    out = []
    for start in range(0, len(df), cfg.chunk):
        part = df.iloc[start : start + cfg.chunk]
        lines = [
            f"{i + 1}. FR: {fr}\n   DE: {de}"
            for i, (fr, de) in enumerate(zip(part.fr, part.de, strict=True))
        ]
        out.append(
            {
                "custom_id": f"c{start}",
                "params": {
                    "model": MODEL,
                    "max_tokens": 32000,
                    "thinking": {"type": "adaptive"},
                    "system": SYSTEM,
                    "messages": [
                        {"role": "user", "content": "<pairs>\n" + "\n".join(lines) + "\n</pairs>"}
                    ],
                    "output_config": {
                        "effort": cfg.effort,
                        "format": {"type": "json_schema", "schema": SCHEMA},
                    },
                },
            }
        )
    return out


def submit(cfg: TermsConfig | None = None) -> str:
    cfg = cfg or TermsConfig()
    reqs = requests(cfg)
    batch = _client().messages.batches.create(requests=reqs)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(
        json.dumps({"id": batch.id, "requests": len(reqs), "config": cfg.model_dump()}),
        encoding="utf-8",
    )
    log.info("batch %s: %d requests", batch.id, len(reqs))
    return batch.id


def _results(batch_id: str, wait: bool) -> tuple[list[dict], dict[str, int]]:
    client = _client()
    while True:
        b = client.messages.batches.retrieve(batch_id)
        if b.processing_status == "ended":
            break
        if not wait:
            raise RuntimeError(f"batch {batch_id} still {b.processing_status}: {b.request_counts}")
        log.info("batch %s: %s", batch_id, b.request_counts)
        time.sleep(30)
    found: list[dict] = []
    usage: Counter[str] = Counter()
    for r in client.messages.batches.results(batch_id):
        if r.result.type != "succeeded":
            usage["failed"] += 1
            continue
        m = r.result.message
        usage["input"] += m.usage.input_tokens
        usage["output"] += m.usage.output_tokens
        text = "".join(b.text for b in m.content if b.type == "text")
        try:
            found += json.loads(text)["terms"]
        except (json.JSONDecodeError, KeyError):
            usage["unreadable"] += 1
    return found, dict(usage)


def _de_norm(t: str) -> str:
    return t.lower().replace("ß", "ss").strip()


def _in_german(cand: str, low: str) -> bool:
    """The rendering at the start or end of a word, so compounds count (Grosssegel,
    Regattasegler) but not a short word inside an unrelated one."""
    c = re.escape(_de_norm(cand))
    return re.search(rf"(?<![a-zäöüé]){c}|{c}(?![a-zäöüé])", low) is not None


def attest(found: list[dict], df: pd.DataFrame, cfg: TermsConfig) -> list[TermEntry]:
    """Keep (fr, de) pairs whose German appears in enough of the pairs whose French has the term."""
    proposed: dict[tuple[str, ...], dict] = {}
    for t in found:
        fr, de = t["fr"].strip(), t["de"].strip().replace("ß", "ss")
        key = term_key(fr)
        if not key or not de or len(key) > 6 or re.search(r"\d", fr):
            continue
        p = proposed.setdefault(key, {"fr": Counter(), "de": Counter()})
        p["fr"][fr] += 1
        p["de"][de] += 1
    lengths = {len(k) for k in proposed}
    seen: Counter[tuple[str, ...]] = Counter()
    both: dict[tuple[str, ...], Counter[str]] = defaultdict(Counter)
    for fr, de in zip(df.fr, df.de, strict=True):
        toks = tokens(fr)
        grams = {tuple(toks[i : i + n]) for n in lengths for i in range(len(toks) - n + 1)}
        low = _de_norm(de)
        for key in grams & proposed.keys():
            seen[key] += 1
            hit = [c for c in proposed[key]["de"] if _in_german(c, low)]
            for cand in hit:
                # "Gross" inside a matching "Grosssegel" is that rendering, not this one
                if not any(o != cand and _de_norm(cand) in _de_norm(o) for o in hit):
                    both[key][cand] += 1
    entries: list[TermEntry] = []
    for key, p in proposed.items():
        fr = p["fr"].most_common(1)[0][0]
        counts = both[key]
        ranked = [
            (n, de)
            for de, n in counts.most_common()
            if n >= cfg.min_attested and n >= cfg.min_share * seen[key]
        ]
        for rank, (n, de) in enumerate(ranked[:3]):
            house = rank == 0 and n >= cfg.house_attested and n >= cfg.house_share * seen[key]
            entries.append(
                TermEntry(
                    id=f"{NAME}:{'_'.join(key)}:{rank}",
                    source="skippers",
                    source_id="_".join(key),
                    fr=fr,
                    de=de,
                    priority=0 if house else 1,
                    definition_de=f"Skippers: {n} of {seen[key]} sentences",
                )
            )
    log.info(
        "Skippers usage: %d proposed French terms → %d attested renderings",
        len(proposed),
        len(entries),
    )
    return entries


def contradicted(
    rows: list[dict], df: pd.DataFrame, min_seen: int = 4, max_share: float = 0.2
) -> dict[tuple[tuple[str, ...], str], tuple[int, int]]:
    """German equivalents from outside sources (official texts, dictionaries, Wikidata) that
    Skippers does not use: the French term is in at least ``min_seen`` of the magazine's
    sentence pairs and the German in under ``max_share`` of them ("bout" → "Tau" 0 of 22,
    "prise" → "Prisenrecht" 0 of 17, "croisière" → "Kreuzfahrt" 14 of 123). Returns
    (French key, German) → (pairs with the German, pairs with the French term).

    ``max_share`` is the share a rendering needs to count as seen in Skippers at all
    (``TermsConfig.min_share``); a right term is found in about half of its pairs, the German
    edition being a free translation. The ablation of December 2026
    (``trad_gmt.nautic.ablation``) showed why this matters: the termbase is the one part of the
    desk whose effect on the German can be measured, because a listed equivalent gets used."""
    cands: dict[tuple[str, ...], set[str]] = defaultdict(set)
    for r in rows:
        if r["source"] != "skippers" and r.get("fr") and r.get("de"):
            key = term_key(r["fr"])
            if key and len(key) <= 6:
                cands[key].add(r["de"])
    lengths = {len(k) for k in cands}
    seen: Counter[tuple[str, ...]] = Counter()
    used: Counter[tuple[tuple[str, ...], str]] = Counter()
    for fr, de in zip(df.fr, df.de, strict=True):
        toks = tokens(fr)
        grams = {tuple(toks[i : i + n]) for n in lengths for i in range(len(toks) - n + 1)}
        low = _de_norm(de)
        for key in grams & cands.keys():
            seen[key] += 1
            for cand in cands[key]:
                used[key, cand] += _in_german(cand, low)
    return {
        (key, cand): (used[key, cand], seen[key])
        for key, group in cands.items()
        if seen[key] >= min_seen
        for cand in group
        if used[key, cand] < max_share * seen[key]
    }


def collect(cfg: TermsConfig | None = None, wait: bool = True) -> Path:
    state = json.loads(STATE.read_text(encoding="utf-8"))
    cfg = cfg or TermsConfig(**state.get("config", {}))
    found, usage = _results(state["id"], wait)
    raw = NAUTIC / NAME / "proposed.jsonl"
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in found) + "\n", encoding="utf-8"
    )
    log.info("batch %s: %d candidate terms, usage %s", state["id"], len(found), usage)
    entries = attest(found, training_pairs(cfg), cfg)
    info = SourceInfo(
        name=NAME,
        title="Skippers usage — French → German nautical terms from the magazine's own editions",
        url="https://www.skippers.ch",
        license="© GMT Publishing / Skippers — internal use only",
        notes=f"Proposed by {MODEL} from aligned pairs (issues 92–100), kept when attested in the pairs. Usage: {usage}",
    )
    return save(SourceOutput(info=info, terms=entries))
