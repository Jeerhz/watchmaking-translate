"""EU law on recreational craft in English, French and German (Publications Office, Cellar).

Directive 2013/53/EU on recreational craft and personal watercraft: design categories, hull,
stability, propulsion engines, sails and rigging requirements. EU legal texts may be reused,
commercially included, with attribution (Commission Decision 2011/833/EU). The three language
versions share the same ``eli-subdivision`` anchors (recitals, articles, annexes); each
subdivision is aligned on its own, French as the pivot.
"""

import logging
import re

import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from tqdm import tqdm

from trad_gmt.align import SentenceAligner
from trad_gmt.io import SourceOutput
from trad_gmt.schemas import ParallelSegment, SourceInfo
from trad_gmt.sources.common import align_document

log = logging.getLogger(__name__)

NAME = "eulaw"
CELLAR = "http://publications.europa.eu/resource/cellar/"
# act → (title, {language: Cellar manifestation})
ACTS: dict[str, tuple[str, dict[str, str]]] = {
    "rcd": (
        "Directive 2013/53/UE bateaux de plaisance et véhicules nautiques à moteur",
        {
            "en": "68dca22c-76d8-11e3-b889-01aa75ed71a1.0006.05/DOC_1",
            "fr": "68dca22c-76d8-11e3-b889-01aa75ed71a1.0010.05/DOC_1",
            "de": "68dca22c-76d8-11e3-b889-01aa75ed71a1.0004.05/DOC_1",
        },
    ),
}


def subdivisions(html: str) -> dict[str, list[str]]:
    """Top-level subdivision anchor → its paragraphs and table text cells, in order."""
    out: dict[str, list[str]] = {}
    for div in HTMLParser(html).css("div.eli-subdivision"):
        sid = div.attributes.get("id") or ""
        if "." in sid:  # nested subdivisions are read with their parent
            continue
        units = [re.sub(r"\s+", " ", n.text(separator=" ")).strip() for n in div.css("p.oj-normal")]
        units = [u for u in units if len(u.split()) >= 4]
        if units:
            out[sid] = units
    return out


def collect() -> SourceOutput:
    aligner = SentenceAligner()
    segments: list[ParallelSegment] = []
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        for short, (title, docs) in ACTS.items():
            texts = {
                lang: subdivisions(client.get(CELLAR + doc).text) for lang, doc in docs.items()
            }
            common = [s for s in texts["fr"] if all(s in t for t in texts.values())]
            log.info("%s: %d subdivisions in every language", short, len(common))
            for sid in tqdm(common, desc=short):
                segments += align_document(
                    NAME,
                    f"{NAME}:{short}:{sid}",
                    {lang: t[sid] for lang, t in texts.items()},
                    aligner,
                    url="https://eur-lex.europa.eu/eli/dir/2013/53/oj",
                    tags=[f"title:{title}", "type:law"],
                )
                aligner.clear_cache()
    info = SourceInfo(
        name=NAME,
        title="EU Recreational Craft Directive 2013/53/EU — English, French and German",
        url="https://eur-lex.europa.eu/eli/dir/2013/53/oj",
        license="© European Union; reuse authorised with attribution (Decision 2011/833/EU)",
        notes="Aligned by ELI subdivision, then sentence-aligned with LaBSE (French pivot).",
    )
    return SourceOutput(info=info, segments=segments)
