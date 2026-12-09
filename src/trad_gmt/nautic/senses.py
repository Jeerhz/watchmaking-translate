"""Senses: whether Skippers avoids an outside German equivalent, or the French had another meaning.

The termbase audit (``trad_gmt.nautic.terms.contradicted``) drops German equivalents from
outside sources that Skippers prints in under a fifth of the sentence pairs whose French has the
term. Counting every pair misleads for French words with several meanings: "déplacement" is a
trip more often than a displacement ("Verdrängung" 48 of 275 pairs), "voile" is sailing as often
as a sail, "croiseur" a cruise ship as well as a cruiser. On the whole skippers.ch archive the
plain count would have dropped such right equivalents along with the wrong ones.

So for each equivalent Skippers prints at least once but under that share, Claude reads up to
``SAMPLE`` pairs in which the German does not appear and says, for each, whether the French term
has the meaning of the equivalent there and which German words the magazine wrote for it. The
share is then estimated on the pairs with that meaning that the German renders with other words
(not on those it leaves out or rephrases), and the equivalent is dropped only if it stays under
the threshold. Equivalents Skippers never prints are still dropped without a check.

The count of pairs that "use" the equivalent is a count of German sentences containing the word,
and a common word ("Deck") is in many sentences for another reason. So a second step reads up
to ``SAMPLE`` of those pairs for each equivalent the first step would keep, and scales the count
by the share in which the German word does translate the term ("plateforme" → "Deck").

    uv run trad-gmt nautic senses submit    # 1st step (Message Batches API, half price)
    uv run trad-gmt nautic senses collect   # waits, writes data/nautic/skippers-terms/senses.jsonl
    uv run trad-gmt nautic senses submit    # 2nd step, for the equivalents kept
    uv run trad-gmt nautic senses collect   # updates senses.jsonl

The export reads ``senses.jsonl`` when it exists (``confirmed``).
"""

import json
import logging
import random
import time
from collections import Counter
from pathlib import Path

import pandas as pd

from trad_gmt.mt.glossary import term_key
from trad_gmt.mt.textnorm import tokens
from trad_gmt.nautic.store import NAUTIC
from trad_gmt.nautic.terms import MODEL, _client, _de_norm, _in_german, contradicted

log = logging.getLogger(__name__)

STATE = NAUTIC / "senses-batch.json"
OUT = NAUTIC / "skippers-terms" / "senses.jsonl"
SAMPLE = 8
MAX_SHARE = 0.2  # as in contradicted()

Key = tuple[tuple[str, ...], str]

SYSTEM = """\
You check one entry of a French → German nautical termbase against Skippers, a Swiss sailing \
and yachting magazine published in a French and a German edition. The entry pairs a French term \
with a German equivalent taken from a dictionary, official texts or Wikidata. You are given \
sentence pairs from the magazine: the French has the term, and the German the magazine \
published does not contain that equivalent.

For each pair:
- same_sense: true if the French term is used there in the meaning the German equivalent \
expresses; false if it has another meaning there, or is part of a name or of a different \
expression. Example: for «déplacement» → «Verdrängung», the weight of water a hull displaces is \
true; a journey or a move is false.
- rendering: when same_sense is true, the word or words of the German sentence that translate \
the term, copied exactly as printed. Empty when the German leaves the term out, refers to it \
with a pronoun, or rephrases so that no word stands for it. Empty when same_sense is false.\
"""

SYSTEM_USE = """\
You check one entry of a French → German nautical termbase against Skippers, a Swiss sailing \
and yachting magazine published in a French and a German edition. The entry pairs a French term \
with a German equivalent taken from a dictionary, official texts or Wikidata. You are given \
sentence pairs from the magazine: the French has the term, and the German the magazine \
published contains the German equivalent, alone or inside a compound.

For each pair, renders: true if that German word (or compound) translates the French term in \
this pair; false if it is there for another reason: it translates another word of the French \
sentence, or the French term has another meaning there.\
"""

SCHEMA_USE = {
    "type": "object",
    "properties": {
        "pairs": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"n": {"type": "integer"}, "renders": {"type": "boolean"}},
                "required": ["n", "renders"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["pairs"],
    "additionalProperties": False,
}

SCHEMA = {
    "type": "object",
    "properties": {
        "pairs": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "n": {"type": "integer"},
                    "same_sense": {"type": "boolean"},
                    "rendering": {"type": "string"},
                },
                "required": ["n", "same_sense", "rendering"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["pairs"],
    "additionalProperties": False,
}


def doubtful(rows: list[dict], own: pd.DataFrame) -> dict[Key, tuple[int, int]]:
    """The equivalents the plain count would drop although Skippers prints them sometimes."""
    return {k: v for k, v in contradicted(rows, own).items() if v[0] > 0}


def samples(
    keys: list[Key], own: pd.DataFrame, present: bool = False, k: int = SAMPLE
) -> dict[Key, list[tuple[str, str]]]:
    """Up to ``k`` pairs per equivalent whose French has the term and whose German lacks it
    (``present``: has it)."""
    lengths = {len(key) for key, _ in keys}
    wanted: dict[tuple[str, ...], list[str]] = {}
    for key, de in keys:
        wanted.setdefault(key, []).append(de)
    pools: dict[Key, list[tuple[str, str]]] = {kd: [] for kd in keys}
    for fr, de in zip(own.fr, own.de, strict=True):
        toks = tokens(fr)
        grams = {tuple(toks[i : i + n]) for n in lengths for i in range(len(toks) - n + 1)}
        low = _de_norm(de)
        for key in grams & wanted.keys():
            for cand in wanted[key]:
                if _in_german(cand, low) == present:
                    pools[key, cand].append((fr, de))
    rng = random.Random(0)
    return {kd: rng.sample(p, min(k, len(p))) for kd, p in pools.items()}


def _request(cid: str, system: str, schema: dict, entry: str, pairs: list[tuple[str, str]]) -> dict:
    lines = [f"{n + 1}. FR: {fr}\n   DE: {g}" for n, (fr, g) in enumerate(pairs)]
    user = f"<entry>{entry}</entry>\n\n<pairs>\n" + "\n".join(lines) + "\n</pairs>"
    return {
        "custom_id": cid,
        "params": {
            "model": MODEL,
            "max_tokens": 8000,
            "thinking": {"type": "adaptive"},
            "system": system,
            "messages": [{"role": "user", "content": user}],
            "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        },
    }


def requests(rows: list[dict], own: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    """First step: the batch requests and, in the same order, what each one checks."""
    doubt = doubtful(rows, own)
    surface = {term_key(r["fr"]): r["fr"] for r in rows if r.get("fr")}
    picked = samples(sorted(doubt), own)
    reqs, meta = [], []
    for i, ((key, de), (used, seen)) in enumerate(sorted(doubt.items())):
        pairs = picked[key, de]
        if not pairs:
            continue
        entry = f"{surface.get(key, ' '.join(key))} → {de}"
        reqs.append(_request(f"s{i}", SYSTEM, SCHEMA, entry, pairs))
        meta.append(
            {
                "id": f"s{i}",
                "key": list(key),
                "de": de,
                "used": used,
                "seen": seen,
                "entry": entry,
                "pairs": [list(p) for p in pairs],
            }
        )
    return reqs, meta


def use_requests(judged: list[dict], own: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    """Second step, for the equivalents the first one keeps."""
    todo = [j for j in judged if j["keep"] and "use_sampled" not in j]
    keys = [(tuple(j["key"]), j["de"]) for j in todo]
    picked = samples(keys, own, present=True)
    reqs, meta = [], []
    for i, (j, kd) in enumerate(zip(todo, keys, strict=True)):
        if pairs := picked[kd]:
            reqs.append(_request(f"u{i}", SYSTEM_USE, SCHEMA_USE, j["entry"], pairs))
            meta.append({"id": f"u{i}", "key": j["key"], "de": j["de"], "n": len(pairs)})
    return reqs, meta


def _read_out() -> list[dict]:
    if not OUT.exists():
        return []
    return [json.loads(line) for line in OUT.read_text(encoding="utf-8").split("\n") if line]


def submit() -> str:
    from trad_gmt.nautic.export import house_pairs, load_segments, load_terms

    own = house_pairs(load_segments())
    judged = _read_out()
    step = "use" if judged else "sense"
    if judged:
        reqs, meta = use_requests(judged, own)
    else:
        reqs, meta = requests(load_terms(), own)
    if not reqs:
        raise RuntimeError("nothing left to check")
    batch = _client().messages.batches.create(requests=reqs)
    STATE.write_text(
        json.dumps({"id": batch.id, "step": step, "meta": meta}, ensure_ascii=False),
        encoding="utf-8",
    )
    log.info("senses batch %s (%s): %d requests", batch.id, step, len(reqs))
    return batch.id


def decide(j: dict) -> dict:
    """``share``: the equivalent's share of the pairs where the term has its meaning and the
    German renders it, estimated from the samples; ``keep`` when it reaches the threshold."""
    used = j["used"]
    if j.get("use_sampled"):
        used *= j["use_confirmed"] / j["use_sampled"]
    other = j["other_rendering"] / j["sampled"] * (j["seen"] - j["used"]) if j["sampled"] else 0.0
    # no use left after the second step: as for equivalents Skippers never prints
    share = used / (used + other) if used else 0.0
    return j | {"share": round(share, 3), "keep": share >= MAX_SHARE}


def judge(entry: dict, pairs: list[dict]) -> dict:
    """First step: what the pairs without the equivalent say."""
    de = entry["de"]
    same = [p for p in pairs if p["same_sense"]]
    other = [
        p for p in same if p["rendering"].strip() and not _in_german(de, _de_norm(p["rendering"]))
    ]
    return decide(
        {
            "key": entry["key"],
            "de": de,
            "entry": entry.get("entry", f"{' '.join(entry['key'])} → {de}"),
            "used": entry["used"],
            "seen": entry["seen"],
            "sampled": len(entry["pairs"]),
            "same_sense": len(same),
            "other_rendering": len(other),
            "other_senses": len(pairs) - len(same),
            "renderings": Counter(p["rendering"].strip() for p in other).most_common(5),
        }
    )


def _answers(batch_id: str, wait: bool) -> tuple[dict[str, list[dict]], dict[str, int]]:
    client = _client()
    while (b := client.messages.batches.retrieve(batch_id)).processing_status != "ended":
        if not wait:
            raise RuntimeError(f"batch {batch_id} still {b.processing_status}")
        log.info("senses batch: %s", b.request_counts)
        time.sleep(20)
    usage: Counter[str] = Counter()
    out: dict[str, list[dict]] = {}
    for r in client.messages.batches.results(batch_id):
        if r.result.type != "succeeded":
            usage["failed"] += 1
            continue
        m = r.result.message
        usage["input"] += m.usage.input_tokens
        usage["output"] += m.usage.output_tokens
        try:
            out[r.custom_id] = json.loads("".join(b.text for b in m.content if b.type == "text"))[
                "pairs"
            ]
        except (json.JSONDecodeError, KeyError):
            usage["unreadable"] += 1
    return out, dict(usage)


def collect(wait: bool = True) -> Path:
    state = json.loads(STATE.read_text(encoding="utf-8"))
    answers, usage = _answers(state["id"], wait)
    meta = {m["id"]: m for m in state["meta"]}
    if state.get("step", "sense") == "sense":
        out = [judge(meta[cid], pairs) for cid, pairs in answers.items()]
    else:
        checked = {
            (tuple(meta[cid]["key"]), meta[cid]["de"]): (
                meta[cid]["n"],
                sum(p["renders"] for p in pairs),
            )
            for cid, pairs in answers.items()
        }
        out = []
        for j in _read_out():
            if (kd := (tuple(j["key"]), j["de"])) in checked:
                j = decide(j | {"use_sampled": checked[kd][0], "use_confirmed": checked[kd][1]})
            out.append(j)
    out.sort(key=lambda j: (j["keep"], j["share"]))
    OUT.write_text("".join(json.dumps(j, ensure_ascii=False) + "\n" for j in out), encoding="utf-8")
    log.info(
        "senses (%s): %d checked, %d kept, usage %s",
        state.get("step", "sense"),
        len(out),
        sum(j["keep"] for j in out),
        usage,
    )
    return OUT


def confirmed(wrong: dict[Key, tuple[int, int]]) -> dict[Key, tuple[int, int]]:
    """``wrong`` without the equivalents the sense check keeps."""
    kept = {(tuple(j["key"]), j["de"]) for j in _read_out() if j["keep"]}
    return {k: v for k, v in wrong.items() if k not in kept}
