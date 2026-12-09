"""Skippers' own website: skippers.ch publishes its articles in French, German and English.

The print editions exist in French and German only (``trad_gmt.nautic.skippers``); the website
is the only place where Skippers' own English can be read, and it holds far more German than
the ten issues the desk started from (about 4 in 10 of its ~10,000 French articles have a
German version, 1 in 25 an English one). Every article names its other language versions in
its ``hreflang`` links, so pages are paired exactly; the German and English versions are edited
translations, not sentence-for-sentence ones, so only well-aligned sentences are kept
(LaBSE, as for every other source).

The export uses the German pairs to check the termbase against Skippers usage, not as
examples, and leaves the English out (``trad_gmt.nautic.export.WEB`` says why).

© GMT Publishing / Skippers — used inside the private bundle, as the print issues are.

1. ``crawl``: French article URLs from the post sitemaps (a uniform sample of ``limit``
   articles, or all of them), each with its German and English versions; the main text of
   every page is cached in ``data/nautic/skippersweb/pages.jsonl`` so a crawl can resume.
2. ``collect``: sentence alignment of the cached pages.

    uv run trad-gmt nautic web crawl --limit 500
    uv run trad-gmt nautic collect skippersweb
"""

import json
import logging
import re
from pathlib import Path

from tqdm import tqdm

from trad_gmt.align import SentenceAligner
from trad_gmt.io import SourceOutput
from trad_gmt.nautic.builders import Fetcher, hreflang, paragraphs
from trad_gmt.nautic.store import NAUTIC
from trad_gmt.schemas import ParallelSegment, SourceInfo
from trad_gmt.sources.common import align_document

log = logging.getLogger(__name__)

NAME = "skippersweb"
SITE = "https://skippers.ch"
PAGES = NAUTIC / NAME / "pages.jsonl"
_URL = re.compile(r"<url>\s*<loc>([^<]+)</loc>\s*(?:<lastmod>([^<]+)</lastmod>)?")
_ARTICLE = re.compile(r"^https://skippers\.ch/actualites/[^/]+/[^/]+-(\d+)/$")


def french_articles(f: Fetcher) -> list[tuple[str, str]]:
    """(url, lastmod) of every French article in the post sitemaps, in sitemap order."""
    index = f.get(f"{SITE}/sitemap_index.xml") or ""
    out: list[tuple[str, str]] = []
    for sm in re.findall(r"<loc>([^<]+post-sitemap\d+\.xml)</loc>", index):
        out += [(u, d) for u, d in _URL.findall(f.get(sm) or "") if _ARTICLE.match(u)]
    log.info("skippers.ch: %d French articles in the sitemaps", len(out))
    return out


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def crawl(limit: int | None = 500) -> Path:
    """Cache the text of ``limit`` French articles (evenly spread over the archive; ``None`` =
    all) and of their German and English versions. Articles already cached are skipped."""
    f = Fetcher()
    articles = french_articles(f)
    if limit and len(articles) > limit:
        step = len(articles) / limit
        articles = [articles[int(i * step)] for i in range(limit)]
    done = {p["url"] for p in _read(PAGES)}
    todo = [(u, d) for u, d in articles if u not in done]
    log.info("%d articles to fetch (%d cached)", len(todo), len(done))
    PAGES.parent.mkdir(parents=True, exist_ok=True)
    with PAGES.open("a", encoding="utf-8") as out:
        for url, lastmod in tqdm(todo, desc=NAME):
            html = f.get(url)
            if not html:
                continue
            page = {"url": url, "lastmod": lastmod, "urls": {}, "texts": {"fr": paragraphs(html)}}
            for lang, other in hreflang(html).items():
                if lang != "fr" and other != url:
                    other_html = f.get(other)
                    if other_html:
                        page["urls"][lang] = other
                        page["texts"][lang] = paragraphs(other_html)
            out.write(json.dumps(page, ensure_ascii=False) + "\n")
            out.flush()
    return PAGES


def collect() -> SourceOutput:
    aligner = SentenceAligner()
    segments: list[ParallelSegment] = []
    pages = _read(PAGES)
    for page in tqdm(pages, desc=f"{NAME}: align"):
        texts = {k: v for k, v in page["texts"].items() if v}
        m = _ARTICLE.match(page["url"])
        if not m or "fr" not in texts or len(texts) < 2:
            continue
        segments += align_document(
            NAME,
            f"{NAME}:{m.group(1)}",
            texts,
            aligner,
            url=page["url"],
            tags=["title:skippers.ch", "type:web", f"date:{page['lastmod'][:10]}"],
        )
        aligner.clear_cache()
    info = SourceInfo(
        name=NAME,
        title="skippers.ch — Skippers' web articles in French, German and English",
        url=SITE,
        license="© GMT Publishing / Skippers — internal use only",
        notes=(
            f"{len(pages)} articles paired by hreflang, main text by trafilatura, LaBSE sentence "
            "alignment. The German and English versions are edited translations."
        ),
    )
    return SourceOutput(info=info, segments=segments)
