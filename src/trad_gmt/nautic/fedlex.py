"""Swiss federal navigation law on Fedlex: the official French and German texts, article by article.

Swiss law texts are not protected by copyright (Art. 5 CopA). Both language versions carry the
same ``id="art_N"`` anchors, so each article is aligned on its own (sentence level, LaBSE). The
German is Swiss (no ß). No English exists for these acts.

Acts: the inland navigation ordinance (ONI / BSV), the inland navigation act (LNI / BSG), the
Lake Geneva and Lake Constance navigation rules, the boat-engine ordinance, the Lake Maggiore /
Lugano convention, and COLREG 1972 as published in the Swiss collection.
"""

import logging
import re
import time

import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from tqdm import tqdm

from trad_gmt.align import SentenceAligner
from trad_gmt.io import SourceOutput
from trad_gmt.schemas import ParallelSegment, SourceInfo
from trad_gmt.sources.common import align_document

log = logging.getLogger(__name__)

NAME = "fedlex"
SPARQL = "https://fedlex.data.admin.ch/sparqlendpoint"
LANG_URI = {"fr": "FRA", "de": "DEU"}
# short name → (ELI of the consolidated act, title)
ACTS: dict[str, tuple[str, str]] = {
    "oni": ("1979/337_337_337", "Ordonnance sur la navigation intérieure"),
    "lni": ("1976/725_724_724", "Loi sur la navigation intérieure"),
    "leman": ("1978/1994_1993_1993", "Règlement de la navigation sur le Léman"),
    "constance": ("1976/1338_1338_1338", "Règlement de la navigation sur le lac de Constance"),
    "moteurs": ("2015/731", "Ordonnance sur les gaz d'échappement des moteurs de bateaux"),
    "majeur": ("2000/301", "Convention sur la navigation sur le lac Majeur et le lac de Lugano"),
    "colreg": ("1977/1084_1084_1084", "COLREG 1972 (règles pour prévenir les abordages en mer)"),
}

QUERY = """\
PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT ?date ?file WHERE {{
  ?cons jolux:isMemberOf <https://fedlex.data.admin.ch/eli/cc/{eli}> .
  ?cons jolux:dateApplicability ?date .
  ?cons jolux:isRealizedBy ?expr .
  ?expr jolux:language <http://publications.europa.eu/resource/authority/language/{lang}> .
  ?expr jolux:isEmbodiedBy ?manif .
  ?manif jolux:userFormat <https://fedlex.data.admin.ch/vocabulary/user-format/html> .
  ?manif jolux:isExemplifiedBy ?file .
}} ORDER BY DESC(?date) LIMIT 20"""


def _latest(client: httpx.Client, eli: str) -> dict[str, str]:
    """The HTML file of each language for the newest consolidation that exists in both."""
    files: dict[str, dict[str, str]] = {}
    for lang, uri in LANG_URI.items():
        r = client.post(
            SPARQL,
            data={"query": QUERY.format(eli=eli, lang=uri)},
            headers={"accept": "application/sparql-results+json"},
        )
        r.raise_for_status()
        for b in r.json()["results"]["bindings"]:
            files.setdefault(b["date"]["value"], {})[lang] = b["file"]["value"]
        time.sleep(0.5)
    both = sorted(d for d, f in files.items() if len(f) == len(LANG_URI))
    if not both:
        raise RuntimeError(f"no consolidation of {eli} in both languages")
    return files[both[-1]]


def _text(node) -> str:  # noqa: ANN001 - selectolax node
    for sup in node.css("sup"):  # paragraph numbers and footnote calls
        sup.decompose()
    return re.sub(r"\s+", " ", node.text(separator=" ")).strip()


def articles(html: str) -> dict[str, list[str]]:
    """Article anchor → its paragraphs and list items, in order."""
    out: dict[str, list[str]] = {}
    for art in HTMLParser(html).css("article"):
        aid = art.attributes.get("id") or ""
        if not aid.startswith("art_"):
            continue
        units = [_text(n) for n in art.css("p.absatz, dd")]
        units = [u for u in units if len(u.split()) >= 4]
        if units:
            out[aid] = units
    return out


def collect() -> SourceOutput:
    aligner = SentenceAligner()
    segments: list[ParallelSegment] = []
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        for short, (eli, title) in ACTS.items():
            try:
                files = _latest(client, eli)
            except (httpx.HTTPError, RuntimeError) as exc:
                log.warning("%s: %s", short, exc)
                continue
            texts = {lang: articles(client.get(url).text) for lang, url in files.items()}
            common = [a for a in texts["fr"] if a in texts["de"]]
            log.info("%s: %d articles in both languages", short, len(common))
            page = f"https://www.fedlex.admin.ch/eli/cc/{eli}/fr"
            for aid in tqdm(common, desc=short):
                segments += align_document(
                    NAME,
                    f"{NAME}:{short}:{aid}",
                    {"fr": texts["fr"][aid], "de": texts["de"][aid]},
                    aligner,
                    url=f"{page}#{aid}",
                    tags=[f"title:{title}", "type:law"],
                )
                aligner.clear_cache()
    info = SourceInfo(
        name=NAME,
        title="Swiss navigation law and COLREG on Fedlex — official French and German texts",
        url="https://www.fedlex.admin.ch/",
        license="Swiss official texts, not protected by copyright (Art. 5 CopA)",
        notes="Article-aligned (same anchors), then sentence-aligned with LaBSE.",
    )
    return SourceOutput(info=info, segments=segments)
