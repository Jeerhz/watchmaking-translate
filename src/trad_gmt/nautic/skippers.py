"""Skippers magazine PDFs: the French and German editions of issues 92–101, page for page.

Both editions have the same page count and the same article on the same page, so French and
German are aligned page by page with the GMT Magazine extraction (drop capitals, hyphenation,
LaBSE). Skippers prints no English edition: these rows are French ↔ German only.
"""

import logging
import re
from pathlib import Path

from pydantic import BaseModel
from tqdm import tqdm

from trad_gmt.align import SentenceAligner
from trad_gmt.io import SourceOutput
from trad_gmt.schemas import ParallelSegment, SourceInfo
from trad_gmt.sources.common import align_document
from trad_gmt.sources.gmt_magazine import _blocks, _paragraphs, _vocab, polish

log = logging.getLogger(__name__)

NAME = "skippers"
PDF_DIR = Path.home() / "Downloads" / "wetransfer_skippers_2026-09-29_0712"
TEST_ISSUE = "101"  # never in the memory: the Compare page's passages and the test set


class Issue(BaseModel):
    label: str
    fr: Path
    de: Path


def _lang(stem: str) -> str | None:
    s = stem.upper()
    if re.search(r"(^|[_ ])(FR|F)(?=[_ .\d]|$)", s):
        return "fr"
    if re.search(r"(^|[_ ])(DE|D|ALL)(?=[_ .\d]|$)", s):
        return "de"
    return None


def _number(stem: str) -> str | None:
    nums = [int(n) for n in re.findall(r"(?<!\d)(\d{2,3})(?!\d)", stem)]
    issue = [n for n in nums if 50 <= n < 150]
    return str(issue[0]) if issue else None


def issues(pdf_dir: Path = PDF_DIR) -> list[Issue]:
    by_num: dict[str, dict[str, Path]] = {}
    for p in sorted(pdf_dir.glob("*.pdf")):
        lang, num = _lang(p.stem), _number(p.stem)
        if lang and num:
            by_num.setdefault(num, {})[lang] = p
    return [
        Issue(label=k, fr=v["fr"], de=v["de"]) for k, v in sorted(by_num.items()) if len(v) == 2
    ]


def collect(pdf_dir: Path = PDF_DIR) -> SourceOutput:
    import pymupdf

    aligner = SentenceAligner()
    segments: list[ParallelSegment] = []
    for issue in issues(pdf_dir):
        fr_doc, de_doc = pymupdf.open(issue.fr), pymupdf.open(issue.de)
        if len(fr_doc) != len(de_doc):
            log.warning("Skippers %s: %d vs %d pages", issue.label, len(fr_doc), len(de_doc))
        vocab = _vocab([fr_doc, de_doc])
        for p in tqdm(range(min(len(fr_doc), len(de_doc))), desc=f"Skippers {issue.label}"):
            fr = _paragraphs(_blocks(fr_doc[p], vocab), "fr")
            de = _paragraphs(_blocks(de_doc[p], vocab), "de")
            if not fr or not de:
                continue
            aligned = align_document(
                NAME,
                f"{NAME}:{issue.label}:p{p + 1}",
                {"fr": [" ".join(fr)], "de": [" ".join(de)]},
                aligner,
                tags=["folder:Skippers", "type:magazine", f"issue:{issue.label}"],
            )
            segments += [s for s in (polish(a, vocab) for a in aligned) if s]
            aligner.clear_cache()
        log.info("Skippers %s: %d segments so far", issue.label, len(segments))
    info = SourceInfo(
        name=NAME,
        title="Skippers — French and German editions, issues 92–101 (PDF)",
        url="https://www.skippers.ch",
        license="© GMT Publishing / Skippers — internal use only",
        notes="Text layer of the print PDFs; FR↔DE page by page; LaBSE. No English edition.",
    )
    return SourceOutput(info=info, segments=segments)
