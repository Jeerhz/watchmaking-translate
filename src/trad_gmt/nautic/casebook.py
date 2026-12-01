"""World Sailing Case Book 2025–2028, English and French (FFVoile translation), case by case.

The best free English ↔ French prose on racing situations: each case states facts, a question
and a decision in the wording of the Racing Rules of Sailing (« bateau engagé », « place pour
virer », « au plus près »). © World Sailing / FFVoile with no licence stated: used only as
internal reference examples in the private bundle, never republished.

Both PDFs list every case under "CASE n" / "CAS n" twice — a summary in the index, the full
case in the body — so each case is the longest block under its number.
"""

import logging
import re
from pathlib import Path

import httpx
from tqdm import tqdm

from trad_gmt.align import SentenceAligner
from trad_gmt.io import SourceOutput
from trad_gmt.nautic.store import NAUTIC
from trad_gmt.schemas import ParallelSegment, SourceInfo
from trad_gmt.sources.common import align_document

log = logging.getLogger(__name__)

NAME = "casebook"
URLS = {
    "en": "https://arbitrage.ffvoile.fr/media/eippsqy0/ws-case-book-2025-2028-v2025-07.pdf",
    "fr": "https://arbitrage.ffvoile.fr/media/dydny2p5/fra-livre-des-cas-ws-2025-2028-juillet-25.pdf",
}
HEADER = {"en": re.compile(r"^CASE (\d+)\s*$", re.M), "fr": re.compile(r"^CAS (\d+)\s*$", re.M)}


def _pdf_text(path: Path) -> str:
    import pymupdf

    text = "\n".join(page.get_text() for page in pymupdf.open(path))
    text = re.sub(r"(?m)^\s*\d{1,3}\s*$\n?", "", text)  # page numbers
    return text.replace("­", "")


def cases(text: str, lang: str) -> dict[int, str]:
    """Case number → the longest block under that header, lines joined into paragraphs."""
    parts = HEADER[lang].split(text)
    best: dict[int, str] = {}
    for num, body in zip(parts[1::2], parts[2::2], strict=True):
        n = int(num)
        if len(body) > len(best.get(n, "")):
            best[n] = body
    out: dict[int, str] = {}
    for n, body in best.items():
        body = re.sub(r"-\n(?=[a-zà-ÿ])", "", body)  # hyphenated line ends
        body = re.sub(r"(?<![.:!?»”’)])\n(?!\n)", " ", body)  # lines inside a sentence
        out[n] = re.sub(r"[ \t]+", " ", body).strip()
    return out


def collect() -> SourceOutput:
    raw = NAUTIC / "raw" / NAME
    raw.mkdir(parents=True, exist_ok=True)
    texts: dict[str, dict[int, str]] = {}
    with httpx.Client(timeout=180, follow_redirects=True) as client:
        for lang, url in URLS.items():
            path = raw / f"{lang}.pdf"
            if not path.exists():
                path.write_bytes(client.get(url).content)
            texts[lang] = cases(_pdf_text(path), lang)
    common = sorted(set(texts["en"]) & set(texts["fr"]))
    log.info("case book: %d cases in both languages", len(common))
    aligner = SentenceAligner()
    segments: list[ParallelSegment] = []
    for n in tqdm(common, desc="cases"):
        paras = {
            lang: [p for p in re.split(r"\n+", texts[lang][n]) if len(p.split()) >= 4]
            for lang in ("fr", "en")
        }
        if not paras["fr"] or not paras["en"]:
            continue
        segments += align_document(
            NAME,
            f"{NAME}:case{n}",
            paras,
            aligner,
            url=URLS["fr"],
            tags=[f"title:Livre des cas, cas {n}", "type:rules"],
        )
        aligner.clear_cache()
    info = SourceInfo(
        name=NAME,
        title="World Sailing Case Book 2025–2028 — English and French (FFVoile)",
        url="https://arbitrage.ffvoile.fr/regles-et-documents/",
        license="© World Sailing / FFVoile — internal reference only, not republished",
        notes="Aligned case by case, then sentence-aligned with LaBSE.",
    )
    return SourceOutput(info=info, segments=segments)
