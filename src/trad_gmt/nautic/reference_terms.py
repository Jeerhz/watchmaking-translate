"""Reference usage: French → English / German nautical terms from the reference sources' pairs.

The Skippers-usage method (``trad_gmt.nautic.terms``) applied to the other parallel texts: the
World Sailing Case Book (EN/FR), the EU Recreational Craft Directive (EN/FR/DE), builders'
pages (EN/FR/DE) and Swiss navigation law (FR/DE). Claude lists each nautical term of a French
sentence with the English and German used for it; a rendering is kept only when it appears in
enough of the pairs whose French has the term. This is where the termbase gets its English.

    uv run trad-gmt nautic reference-terms submit | collect
"""

import json
import logging
import re
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from pydantic import BaseModel

from trad_gmt.io import SourceOutput
from trad_gmt.mt.glossary import term_key
from trad_gmt.mt.textnorm import tokens
from trad_gmt.nautic.store import NAUTIC, load, save
from trad_gmt.nautic.terms import MODEL, _client, _in_german, _results
from trad_gmt.schemas import SourceInfo, TermEntry

log = logging.getLogger(__name__)

NAME = "reference-terms"
STATE = NAUTIC / "reference-terms-batch.json"
SOURCES = ("casebook", "eulaw", "builders", "fedlex")

SYSTEM = """\
You are a terminologist building the nautical termbase of Skippers, a Swiss sailing and \
yachting magazine. You are given aligned sentences from official and professional sources \
(racing rules case book, EU directive on recreational craft, boat builders, Swiss navigation \
law): a French sentence with its English and/or German version.

List the nautical terms of the French sentences together with the English and the German used \
for each in that unit. Nautical terms: sailing and racing (points of sail, manoeuvres, rules, \
marks, protests and penalties), boats and yachts (hull, deck, rig, sails, fittings, equipment, \
engine, layout), navigation and seamanship, ports and marinas, boatbuilding and design, \
inland navigation regulations. Include multi-word terms. Leave out proper names and everyday \
words used in no nautical sense.

For each term:
- fr: the French term in dictionary form (singular, no article, infinitive for verbs).
- en: the English rendering used in that unit, in dictionary form; "" if the unit has no \
English or the English paraphrases or omits the term.
- de: the German rendering used in that unit, in dictionary form (nominative singular, \
infinitive), Swiss spelling (ss, never ß); "" if the unit has no German or paraphrases it.
- unit: the number of the unit.

List each distinct (fr, en, de) once; skip a term when both renderings are "". Precision \
matters more than recall.\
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
                    "en": {"type": "string"},
                    "de": {"type": "string"},
                    "unit": {"type": "integer"},
                },
                "required": ["fr", "en", "de", "unit"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["terms"],
    "additionalProperties": False,
}


class RefTermsConfig(BaseModel):
    chunk: int = 40
    min_score: float = 0.75
    max_fedlex: int = 1500  # law is repetitive: a sample is enough
    effort: str = "medium"
    min_attested: int = 2
    min_share: float = 0.2
    seed: int = 0


def units(cfg: RefTermsConfig) -> pd.DataFrame:
    df = pd.DataFrame([s.model_dump() for name in SOURCES for s in load(name).segments])
    ok = pd.Series(False, index=df.index)
    for lang in ("en", "de"):
        score = df[f"score_{lang}"]
        good = df[lang].notna() & (score.isna() | (score >= cfg.min_score))
        df.loc[~good, lang] = None
        ok |= good
    df = df[ok]
    law = df[df.source == "fedlex"]
    df = pd.concat(
        [
            df[df.source != "fedlex"],
            law.sample(min(len(law), cfg.max_fedlex), random_state=cfg.seed),
        ]
    )
    return df.drop_duplicates("fr").reset_index(drop=True)


def requests(cfg: RefTermsConfig) -> list[dict]:
    df = units(cfg)
    out = []
    for start in range(0, len(df), cfg.chunk):
        part = df.iloc[start : start + cfg.chunk]
        lines = []
        for i, (fr, en, de) in enumerate(zip(part.fr, part.en, part.de, strict=True)):
            line = f"{i + 1}. FR: {fr}"
            if isinstance(en, str):
                line += f"\n   EN: {en}"
            if isinstance(de, str):
                line += f"\n   DE: {de}"
            lines.append(line)
        out.append(
            {
                "custom_id": f"r{start}",
                "params": {
                    "model": MODEL,
                    "max_tokens": 32000,
                    "thinking": {"type": "adaptive"},
                    "system": SYSTEM,
                    "messages": [
                        {"role": "user", "content": "<units>\n" + "\n".join(lines) + "\n</units>"}
                    ],
                    "output_config": {
                        "effort": cfg.effort,
                        "format": {"type": "json_schema", "schema": SCHEMA},
                    },
                },
            }
        )
    return out


def submit(cfg: RefTermsConfig | None = None) -> str:
    cfg = cfg or RefTermsConfig()
    reqs = requests(cfg)
    batch = _client().messages.batches.create(requests=reqs)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(
        json.dumps({"id": batch.id, "requests": len(reqs), "config": cfg.model_dump()}),
        encoding="utf-8",
    )
    log.info("batch %s: %d requests", batch.id, len(reqs))
    return batch.id


def _in_english(cand: str, low: str) -> bool:
    c = re.escape(cand.lower().strip())
    return re.search(rf"(?<![a-z]){c}(?:s|es)?(?![a-z])", low) is not None


def attest(found: list[dict], df: pd.DataFrame, cfg: RefTermsConfig) -> list[TermEntry]:
    proposed: dict[tuple[str, ...], dict] = {}
    for t in found:
        fr = t["fr"].strip()
        key = term_key(fr)
        if not key or len(key) > 6 or re.search(r"\d", fr):
            continue
        p = proposed.setdefault(key, {"fr": Counter(), "en": Counter(), "de": Counter()})
        p["fr"][fr] += 1
        for lang in ("en", "de"):
            if t[lang].strip():
                p[lang][t[lang].strip().replace("ß", "ss")] += 1
    lengths = {len(k) for k in proposed}
    seen = {lang: Counter() for lang in ("en", "de")}
    both: dict[str, dict[tuple[str, ...], Counter[str]]] = {
        "en": defaultdict(Counter),
        "de": defaultdict(Counter),
    }
    match = {"en": _in_english, "de": _in_german}
    for fr, en, de in zip(df.fr, df.en, df.de, strict=True):
        toks = tokens(fr)
        grams = {
            tuple(toks[i : i + n]) for n in lengths for i in range(len(toks) - n + 1)
        } & proposed.keys()
        for lang, text in (("en", en), ("de", de)):
            if not isinstance(text, str):
                continue
            low = text.lower().replace("ß", "ss")
            for key in grams:
                seen[lang][key] += 1
                for cand in proposed[key][lang]:
                    if match[lang](cand, low):
                        both[lang][key][cand] += 1
    entries: list[TermEntry] = []
    for key, p in proposed.items():
        fr = p["fr"].most_common(1)[0][0]
        for lang in ("en", "de"):
            ranked = [
                (n, t)
                for t, n in both[lang][key].most_common()
                if n >= cfg.min_attested and n >= cfg.min_share * seen[lang][key]
            ]
            for rank, (n, t) in enumerate(ranked[:3]):
                entries.append(
                    TermEntry(
                        id=f"{NAME}:{'_'.join(key)}:{lang}{rank}",
                        source="reference",
                        source_id="_".join(key),
                        fr=fr,
                        priority=2 if rank == 0 else 3,
                        **{
                            lang: t,
                            f"definition_{lang}": f"reference texts: {n} of {seen[lang][key]} sentences",
                        },
                    )
                )
    log.info(
        "reference usage: %d proposed French terms → %d attested renderings",
        len(proposed),
        len(entries),
    )
    return entries


def collect(wait: bool = True) -> Path:
    state = json.loads(STATE.read_text(encoding="utf-8"))
    cfg = RefTermsConfig(**state.get("config", {}))
    found, usage = _results(state["id"], wait)
    raw = NAUTIC / NAME / "proposed.jsonl"
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in found) + "\n", encoding="utf-8"
    )
    log.info("batch %s: %d candidate terms, usage %s", state["id"], len(found), usage)
    entries = attest(found, units(cfg), cfg)
    info = SourceInfo(
        name=NAME,
        title="Reference usage — French → English / German nautical terms from the reference texts",
        url="",
        license="Derived from the reference sources (see their licences); internal use",
        notes=f"Proposed by {MODEL} from aligned units, kept when attested. Usage: {usage}",
    )
    return save(SourceOutput(info=info, terms=entries))
