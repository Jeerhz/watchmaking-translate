"""The nautism bundle for the web app: ``webapp/data/bundle-nautic.json.gz``.

Same shape as the watchmaking bundle (``trad_gmt.mt.export``), read by the same engine:

* ``memory.de.style`` — Skippers' own French → German (every issue but the held-out one);
* ``memory.<lang>.domain`` — French → English / German from reference sources (racing rules,
  official texts, multilingual sites);
* ``memory_en.de`` / ``memory_en.fr`` — English → German / French from the same sources;
* ``glossary`` — the nautical termbase keyed on French, Skippers usage first;
* ``glossary_en`` — the same read from its English side, each pair checked against sentence
  pairs (``trad_gmt.mt.export.english_glossary``);
* ``samples`` — held-out Skippers passages (issue 101) with Skippers' German, for blind
  comparison. Skippers prints no English: those passages have none.
"""

import gzip
import json
import logging
import random
import re
from collections import Counter
from pathlib import Path

import pandas as pd
from pydantic import BaseModel

from trad_gmt.mt.export import APP_DATA, english_glossary
from trad_gmt.mt.glossary import Glossary, generic_words_from, term_key
from trad_gmt.mt.textnorm import EN_STOPWORDS, FR_STOPWORDS, generic_english
from trad_gmt.nautic import house, prompts, senses, style
from trad_gmt.nautic.skippers import TEST_ISSUE
from trad_gmt.nautic.store import available, load
from trad_gmt.nautic.terms import contradicted
from trad_gmt.text import guess_lang

log = logging.getLogger(__name__)

OUT = APP_DATA / "bundle-nautic.json.gz"
HOUSE = "skippers"
# skippers.ch (``trad_gmt.nautic.web``). Where its articles are also in print the German is the
# print translation (181 of 207 sentences identical, the rest extraction differences), so its
# pairs count as Skippers usage when the termbase is checked. They stay out of the memory:
# 2,400 more house pairs changed nothing in the German (chrF −0.2 ± 0.5 on 40 passages, same
# house terms; ``trad_gmt.nautic.ablation``), the older web articles print „…“, and the web
# English is in American spelling (meters 18, metre 1; organiz- 20, organis- 0) against the
# desk's British house style
WEB = "skippersweb"
# a rendering Skippers printed in a minority of the sentences with the French term (priority 1
# of ``trad_gmt.nautic.terms``): shown to the model as a suggestion, not as the house choice
SEEN = "skippers_seen"
# how each termbase / sentence source is named to the model and on screen
SOURCE_LABELS: dict[str, str] = {
    "skippers": "Skippers usage",
    SEEN: "seen in Skippers",
    "reference": "reference texts",
    "wikidata": "Wikidata",
}
SOURCE_NAMES: dict[str, str] = {
    "skippers": "Skippers",
    "fedlex": "Swiss navigation law",
    "eulaw": "EU Recreational Craft Directive",
    "casebook": "World Sailing Case Book",
    "builders": "Builder",
}


class NauticExport(BaseModel):
    out: Path = OUT
    min_score: float = 0.80
    min_chars: int = 25
    max_chars: int = 420
    # sentences per pool (house = Skippers, domain = reference sources)
    max_domain: int = 40_000
    seed: int = 0
    # Skippers issues kept out of the memory: the test issue, plus the review issues for the
    # bundle used to compare translations with Skippers' German (``trad_gmt.nautic.review``)
    hold_out: list[str] = [TEST_ISSUE]


_LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"})


def load_segments(hold_out: list[str] | None = None) -> pd.DataFrame:
    rows = [s.model_dump() for name in available() for s in load(name).segments]
    df = pd.DataFrame(rows)
    for lang in ("fr", "en", "de"):
        df[lang] = df[lang].map(lambda t: t.translate(_LIGATURES) if isinstance(t, str) else t)
    # Skippers prints ss, never ß: reference German (EU law, builders) is shown in that spelling
    df["de"] = df.de.map(lambda t: t.replace("ß", "ss") if isinstance(t, str) else t)
    df["issue"] = df.doc_id.map(lambda d: d.split(":")[1] if d.startswith(f"{HOUSE}:") else None)
    df["held_out"] = df.issue.isin(hold_out or [TEST_ISSUE])
    # a web article that shares a sentence with a held-out issue is that issue's article
    held = set(df.fr[df.held_out].dropna().map(_plain))
    web = df.source == WEB
    leaked = set(df.doc_id[web & df.fr.map(lambda t: isinstance(t, str) and _plain(t) in held)])
    df.loc[web & df.doc_id.isin(leaked), "held_out"] = True
    return df


def _plain(t: str) -> str:
    return re.sub(r"\W+", " ", t.lower()).strip()


def house_pairs(df: pd.DataFrame) -> pd.DataFrame:
    """Skippers' own French–German pairs outside the held-out issues: print, and the website."""
    return df[df.source.isin([HOUSE, WEB]) & ~df.held_out].dropna(subset=["fr", "de"])


_YACHT = re.compile(r"^Yacht(?!ing)(?=$|[a-zäöü])|(?<=[a-zäöü])yacht(?=en$|$)")


def load_terms() -> list[dict]:
    """Every source's term rows. Wikidata writes common nouns in lower case: its capitalised
    labels are ships, boat classes and other names, which stay as they are in translation."""
    rows = [t.model_dump() for name in available() for t in load(name).terms]
    out = []
    for r in rows:
        if r["source"] == "wikidata":
            if not (r["fr"] or "")[:1].islower():
                continue
            # article titles joining two concepts ("Wahrer und scheinbarer Wind") are no equivalent
            for lang in ("en", "de"):
                if r[lang] and re.search(r"\b(?:und|and|et|oder|or|ou)\b", r[lang]):
                    r[lang] = None
        if r["source"] != HOUSE and r["de"]:
            # Skippers prints "Jacht" for the common noun (Segeljacht 9, Segelyacht 0, Motorjacht
            # 2, Motoryacht 0); names keep their Y ("Yacht Club", "Yachting")
            # and ss, never ß (Wikidata's "Außenbordmotor")
            de = _YACHT.sub(lambda m: "Jacht" if m.group(0)[0] == "Y" else "jacht", r["de"])
            r["de"] = de.replace("ß", "ss")
        if not house.keep(r):
            r["de"] = None
            if not r["en"]:
                continue
        out.append(r)
    return out + house.terms()


def audited(rows: list[dict], own: pd.DataFrame) -> list[dict]:
    """The term rows without the outside German that Skippers' own pairs contradict, and with
    Skippers' minority renderings marked as such."""
    # French words with several meanings: a sense check keeps what the plain count misjudges
    wrong = senses.confirmed(contradicted(rows, own))
    log.info(
        "nautic termbase: %d outside German equivalents Skippers does not use: %s",
        len(wrong),
        ", ".join(f"{' '.join(k)} → {de} ({n}/{of})" for (k, de), (n, of) in sorted(wrong.items())),
    )
    out = []
    for r in rows:
        r = dict(r)
        if r["source"] == HOUSE and r.get("priority") and not r["id"].startswith(house.NAME):
            r["source"] = SEEN
        elif r["de"] and (term_key(r["fr"] or ""), r["de"]) in wrong:
            r["de"] = None
            if not r["en"]:
                continue
        out.append(r)
    return out


def _clean(t: object) -> bool:
    return isinstance(t, str) and not any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in t)


def pairs(df: pd.DataFrame, a: str, b: str, cfg: NauticExport) -> pd.DataFrame:
    """Usable a → b sentence pairs: both sides present, aligned well enough, plausible length,
    in the right language."""
    ok = df[a].map(_clean).astype(bool) & df[b].map(_clean).astype(bool)
    for lang in (a, b):
        if lang != "fr":
            score = df[f"score_{lang}"]
            ok &= score.isna() | (score >= cfg.min_score)
    ok &= df[a].fillna("").str.len().between(cfg.min_chars, cfg.max_chars)
    d = df[ok.astype(bool)]
    if d.empty:
        return d
    right = d[a].map(lambda t: guess_lang(t) in (None, a)).astype(bool)
    right &= d[b].map(lambda t: guess_lang(t) in (None, b)).astype(bool)
    return d[right].drop_duplicates(a)


def label(source: str, doc_id: str, tags: list[str]) -> str:
    tag = dict(t.split(":", 1) for t in tags if ":" in t)
    name = SOURCE_NAMES.get(source, source)
    if source == HOUSE:
        return f"Skippers {tag.get('issue', '')}".strip()
    return " · ".join(x for x in (name, tag.get("title", "")) if x)


def rows(d: pd.DataFrame, a: str, b: str) -> list[list[str]]:
    return [
        [x, y, src, label(src, doc, list(tags)), url or ""]
        for x, y, src, doc, tags, url in zip(
            d[a], d[b], d.source, d.doc_id, d.tags, d.url.fillna(""), strict=True
        )
    ]


def memory(df: pd.DataFrame, a: str, b: str, cfg: NauticExport) -> dict[str, list[list[str]]]:
    """a → b pools: Skippers' own print pairs as "style", every other source as "domain"."""
    d = pairs(df[~df.held_out & (df.source != WEB)], a, b, cfg)
    out: dict[str, list[list[str]]] = {}
    house = d[d.source == HOUSE]
    if len(house):
        out["style"] = rows(house, a, b)
    other = d[d.source != HOUSE]
    if len(other):
        other = other.sample(min(len(other), cfg.max_domain), random_state=cfg.seed)
        out["domain"] = rows(other, a, b)
    log.info("nautic memory %s→%s: %s", a, b, {k: len(v) for k, v in out.items()})
    return out


# a sentence-opening word after a word with no punctuation: two texts glued together
_STARTER = re.compile(
    r"[a-zà-ÿ0-9] (?:À|Le|La|Les|Il|Elle|Ils|Un|Une|Ce|Cette|Ces|En|Au|Aux|Dans|Pour|Avec|Mais|"
    r"Lors|Après|Avant|Depuis|Der|Die|Das|Er|Sie|Es|Ein|Eine|Im|Am|Mit|Nach|Bei|Auch) "
)


def _prose(t: str) -> bool:
    """A sentence of running text: long enough, one capital-led sentence ending in punctuation
    (captions, headings and boxes glued to a sentence by the PDF layout fail)."""
    words = t.split()
    glued = re.search(_STARTER, t) is not None
    return (
        len(words) >= 6
        and t.rstrip()[-1:] in '.!?»…"”'
        and not re.search(r"\d{4}:", t)
        and not glued
    )


def samples(
    df: pd.DataFrame, n: int = 60, seed: int = 0, issues: list[str] | None = None
) -> list[dict[str, str]]:
    """Skippers passages of the given issues (default: the test issue): three to six
    consecutive aligned sentences, 50–220 words."""
    out: list[dict[str, str]] = []
    held = df[df.issue.isin(issues or [TEST_ISSUE]) & df.de.notna()]
    for doc, d in held.groupby("doc_id", sort=False):
        run: list[tuple[str, str]] = []
        for fr, de in [*zip(d.fr, d.de, strict=True), (None, None)]:
            if _clean(fr) and _clean(de) and _prose(fr) and _prose(de):
                run.append((fr, de))
                if len(run) < 6:
                    continue
            words = sum(len(x[0].split()) for x in run)
            if len(run) >= 3 and 50 <= words <= 220:
                _, issue, page = str(doc).split(":")
                out.append(
                    {
                        "id": f"{doc}:{len(out)}",
                        "title": f"Skippers {issue} · {page}",
                        "fr": " ".join(x[0] for x in run),
                        "en": "",
                        "de": " ".join(x[1] for x in run),
                    }
                )
            run = []
    random.Random(seed).shuffle(out)
    return out[:n]


def glossary(terms: list[dict], french: list[str]) -> list[dict]:
    """The French-keyed termbase in the bundle's shape. One-word keys too common in Skippers'
    French (bateau, course, voile…) are left out, as for watchmaking."""
    generic = generic_words_from(french)
    # best-ranked rows first: a duplicate rendering keeps the rank of its best source
    g = Glossary.from_rows(sorted(terms, key=lambda r: r["priority"]), generic)
    return [
        {
            "fr": e.fr,
            "key": list(e.key),
            **{
                lang: [[t.term, t.source, t.priority, t.definition] for t in getattr(e, lang)]
                for lang in ("en", "de")
            },
        }
        for e in g.entries.values()
    ]


def export(cfg: NauticExport | None = None) -> Path:
    cfg = cfg or NauticExport()
    df = load_segments(cfg.hold_out)
    terms = audited(load_terms(), house_pairs(df))
    log.info("nautic: %d segments, %d term rows, sources %s", len(df), len(terms), available())
    # the words too common to look up, from the corpus without skippers.ch: its six million words
    # of news would make house terms common (chantier, classe, skipper)
    french = df[df.source != WEB].fr.dropna().tolist()
    gloss = glossary(terms, french)

    kept = df[~df.held_out & (df.source != WEB)]
    en_fr = pairs(kept, "en", "fr", cfg)
    en_de = pairs(kept, "en", "de", cfg)
    generic_en = generic_english(df.en.dropna().tolist()) if df.en.notna().any() else frozenset()
    bundle = {
        "prompts": {
            "translate_system": prompts.TRANSLATE_SYSTEM,
            "translate_user": prompts.TRANSLATE_USER,
            "review_system": prompts.REVIEW_SYSTEM,
            "review_user": prompts.REVIEW_USER,
            "fix_user": prompts.FIX_USER,
        },
        "schemas": {"review": prompts.REVIEW_SCHEMA, "fix": prompts.FIX_SCHEMA},
        "style": {"en": style.STYLE_EN, "de": style.STYLE_DE},
        # one German for nautism, whatever the client asks: Skippers' own
        "swiss_de": style.SKIPPERS_DE,
        "germany_de": style.SKIPPERS_DE,
        "style_from_en": {"fr": style.STYLE_FR, "de": style.STYLE_DE_FROM_EN},
        "per_sentence": {"en": {"domain": 3}, "de": {"style": 2, "domain": 1}},
        "per_sentence_en": {"fr": {"domain": 3}, "de": {"domain": 3}},
        "stopwords": sorted(FR_STOPWORDS),
        "stopwords_en": sorted(EN_STOPWORDS),
        "source_labels": SOURCE_LABELS,
        "glossary": gloss,
        "memory": {"en": memory(df, "fr", "en", cfg), "de": memory(df, "fr", "de", cfg)},
        "memory_en": {"de": memory(df, "en", "de", cfg), "fr": memory(df, "en", "fr", cfg)},
        "glossary_en": english_glossary(
            gloss, en_fr[["en", "fr"]], en_de[["en", "de"]], generic_en
        ),
        "samples": samples(df),
    }
    sources = Counter(e[1] for g in gloss for lang in ("en", "de") for e in g[lang])
    log.info("nautic termbase: %d French keys; equivalents by source %s", len(gloss), dict(sources))
    cfg.out.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    cfg.out.write_bytes(gzip.compress(data, 9))
    log.info("bundle → %s (%.1f MB)", cfg.out, cfg.out.stat().st_size / 1e6)
    return cfg.out
