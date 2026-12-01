"""French Wikipedia nautical categories → Wikidata labels in fr / en / de (CC0).

The watchmaking collector (``trad_gmt.sources.wikidata``) with sailing and seamanship
categories, walked one level into their subcategories. People, companies, places and works
are filtered out by ``instance of`` (P31); boat names and classes whose label is the same in
every language add nothing and are dropped later by the termbase builder.
"""

import logging
import time

import httpx

from trad_gmt.io import SourceOutput
from trad_gmt.schemas import LANGS, SourceInfo, TermEntry
from trad_gmt.sources.wikidata import (
    EXCLUDED_P31,
    HEADERS,
    WIKIDATA,
    WikiConfig,
    _category_members,
    _get,
    _qids,
)
from trad_gmt.text import normalize

log = logging.getLogger(__name__)

NAME = "wikidata-nautic"
CATEGORIES: tuple[str, ...] = (
    "Catégorie:Vocabulaire maritime",
    "Catégorie:Navigation à voile",
    "Catégorie:Manœuvre à la voile",
    "Catégorie:Gréement",
    "Catégorie:Type de gréement",
    "Catégorie:Type de voile",
    "Catégorie:Voile d'étai",
    "Catégorie:Espar",
    "Catégorie:Cordage",
    "Catégorie:Manœuvres",
    "Catégorie:Matériel de manœuvre",
    "Catégorie:Matelotage",
    "Catégorie:Nœud marin",
    "Catégorie:Accastillage",
    "Catégorie:Partie d'un bateau",
    "Catégorie:Anatomie d'un bateau",
    "Catégorie:Architecture navale",
    "Catégorie:Construction navale",
    "Catégorie:Type de voilier",
    "Catégorie:Dériveur",
    "Catégorie:Multicoque",
    "Catégorie:Catamaran",
    "Catégorie:Trimaran",
    "Catégorie:Bateau de plaisance",
    "Catégorie:Régate",
    "Catégorie:Jauge de course à la voile",
    "Catégorie:Nautisme",
    "Catégorie:Motonautisme",
    "Catégorie:Instrument de navigation maritime",
    "Catégorie:Navigation maritime",
    "Catégorie:Sécurité maritime",
    "Catégorie:Météorologie marine",
    "Catégorie:Port de plaisance",
)
# subcategories not worth walking into: history, people, countries, lists
SKIP = (
    "par pays",
    "Histoire",
    "Wikipédia:",
    "Liste",
    "Personnalité",
    "Navigateur",
    "Skipper",
    "Record",
)
# also left out: events (a regatta edition) and Wikimedia lists
P31_EXTRA_EXCLUDED = frozenset({"Q1190554", "Q13406463"})  # occurrence, Wikimedia list


def crawl_titles(client: httpx.Client, cfg: WikiConfig) -> list[str]:
    titles: set[str] = set()
    seen: set[str] = set()
    queue = [(c, 0) for c in CATEGORIES]
    while queue:
        cat, depth = queue.pop(0)
        if cat in seen:
            continue
        seen.add(cat)
        pages, subcats = _category_members(client, cat, cfg)
        titles.update(pages)
        if depth == 0:
            queue += [(s, 1) for s in subcats if not any(k in s for k in SKIP)]
        time.sleep(cfg.pause_s)
    log.info("wikipedia: %d categories, %d articles", len(seen), len(titles))
    return sorted(titles)


def collect(cfg: WikiConfig | None = None) -> SourceOutput:
    cfg = cfg or WikiConfig()
    terms: list[TermEntry] = []
    with httpx.Client(headers=HEADERS, timeout=60) as client:
        qids = _qids(client, crawl_titles(client, cfg), cfg)
        ids = sorted(qids)
        for i in range(0, len(ids), 50):
            data = _get(
                client,
                WIKIDATA,
                {
                    "action": "wbgetentities",
                    "ids": "|".join(ids[i : i + 50]),
                    "props": "labels|descriptions|claims|aliases",
                    "languages": "|".join(LANGS),
                },
            )
            for qid, ent in data.get("entities", {}).items():
                p31 = {
                    c["mainsnak"].get("datavalue", {}).get("value", {}).get("id")
                    for c in ent.get("claims", {}).get("P31", [])
                }
                if p31 & (EXCLUDED_P31 | P31_EXTRA_EXCLUDED):
                    continue
                labels = {k: normalize(v["value"]) for k, v in ent.get("labels", {}).items()}
                descs = {k: normalize(v["value"]) for k, v in ent.get("descriptions", {}).items()}
                if "fr" not in labels or len(labels) < 2:
                    continue
                terms.append(
                    TermEntry(
                        id=f"{NAME}:{qid}",
                        source="wikidata",
                        source_id=qid,
                        url=f"https://www.wikidata.org/wiki/{qid}",
                        priority=5,
                        **{lang: labels.get(lang) for lang in LANGS},
                        **{f"definition_{lang}": descs.get(lang) for lang in LANGS},
                    )
                )
            time.sleep(cfg.pause_s)
    info = SourceInfo(
        name=NAME,
        title="Wikidata labels for French Wikipedia nautical categories",
        url="https://fr.wikipedia.org/wiki/Catégorie:Vocabulaire_maritime",
        license="CC0 (Wikidata)",
        notes="Concept labels; people, companies, places and works filtered via P31.",
    )
    return SourceOutput(info=info, terms=terms)
