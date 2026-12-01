"""Boat builders' websites in French, English and German: model pages, news and boat tests.

The public text closest to a Skippers boat test: hull, deck plan, rig, sail plan, layout and
engine described by the builders' own copywriters and translators. © the builders; used as
internal reference examples in the private bundle, as the watch-brand pages are for
watchmaking.

- Beneteau: French pages found from a few listing pages; their English and German versions
  through the pages' hreflang links (the URL slugs are translated).
- Jeanneau: every language's sitemap; pages matched on the numbered last path segment
  ("717-sun-odyssey-455"), which is the same in every language.
"""

import logging
import re
import time
from urllib.parse import urljoin, urlparse

import httpx
import trafilatura
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from tqdm import tqdm

from trad_gmt.align import SentenceAligner
from trad_gmt.io import SourceOutput
from trad_gmt.schemas import ParallelSegment, SourceInfo
from trad_gmt.sources.brands import BROWSER_HEADERS
from trad_gmt.sources.common import align_document
from trad_gmt.text import normalize

log = logging.getLogger(__name__)

NAME = "builders"
DELAY_S = 1.0
BENETEAU_SEEDS = (
    "https://www.beneteau.com/fr",
    "https://www.beneteau.com/fr/newsroom/actualites",
    "https://www.beneteau.com/fr/newsroom/tests",
    "https://www.beneteau.com/fr/interviews",
    "https://www.beneteau.com/fr/nos-yachts",
    "https://www.beneteau.com/fr/voiliers",
    "https://www.beneteau.com/fr/bateaux-moteur",
)
BENETEAU_SKIP = re.compile(
    r"concession|mentions|accessibilit|contact|cookies|newsletter|recrutement|login|search"
)
JEANNEAU_SITEMAPS = {
    "fr": "https://www.jeanneau.com/fr/sitemap.xml",
    "en": "https://www.jeanneau.com/sitemap.xml",
    "de": "https://www.jeanneau.com/de/sitemap.xml",
}


def paragraphs(html: str) -> list[str]:
    """Main-text paragraphs (trafilatura), long enough to hold a sentence."""
    text = (
        trafilatura.extract(
            html, include_tables=False, include_comments=False, favor_precision=True
        )
        or ""
    )
    paras = [normalize(p) for p in text.split("\n")]
    return [p for p in paras if len(p.split()) >= 6]


class Fetcher:
    def __init__(self) -> None:
        self.client = httpx.Client(headers=BROWSER_HEADERS, timeout=60, follow_redirects=True)

    def get(self, url: str) -> str | None:
        time.sleep(DELAY_S)
        try:
            r = self.client.get(url)
        except httpx.HTTPError as exc:
            log.warning("%s: %s", url, exc)
            return None
        return r.text if r.status_code == 200 else None


def beneteau(f: Fetcher) -> list[dict[str, str]]:
    """Pages as {lang: url}, French pages two clicks from the seeds."""
    french: set[str] = set()
    frontier = list(BENETEAU_SEEDS)
    for depth in range(2):
        nxt: list[str] = []
        for url in frontier:
            html = f.get(url)
            if not html:
                continue
            for a in HTMLParser(html).css("a[href]"):
                href = urljoin(url, a.attributes.get("href") or "").split("#")[0].split("?")[0]
                p = urlparse(href)
                if (
                    p.netloc == "www.beneteau.com"
                    and p.path.startswith("/fr/")
                    and not BENETEAU_SKIP.search(p.path)
                ):
                    if href not in french:
                        french.add(href)
                        nxt.append(href)
        frontier = nxt if depth == 0 else []
    log.info("beneteau: %d French pages", len(french))
    return [{"fr": u} for u in sorted(french)]


def hreflang(html: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for link in HTMLParser(html).css('link[rel="alternate"][hreflang]'):
        lang = (link.attributes.get("hreflang") or "").lower()
        if lang in ("en", "de", "fr") and link.attributes.get("href"):
            out[lang] = link.attributes["href"]
    return out


def jeanneau(f: Fetcher) -> list[dict[str, str]]:
    by_slug: dict[str, dict[str, str]] = {}
    for lang, sm in JEANNEAU_SITEMAPS.items():
        xml = f.get(sm) or ""
        for url in re.findall(r"<loc>([^<]+)</loc>", xml):
            last = url.rstrip("/").rsplit("/", 1)[-1]
            if re.match(r"\d+-", last):
                by_slug.setdefault(last, {})[lang] = url
    pages = [v for v in by_slug.values() if "fr" in v and len(v) >= 2]
    log.info("jeanneau: %d pages in French and another language", len(pages))
    return pages


def collect() -> SourceOutput:
    f = Fetcher()
    aligner = SentenceAligner()
    segments: list[ParallelSegment] = []
    for site, pages in (("beneteau", beneteau(f)), ("jeanneau", jeanneau(f))):
        name = site.capitalize()
        for page in tqdm(pages, desc=site):
            fr_html = f.get(page["fr"])
            if not fr_html:
                continue
            urls = {**hreflang(fr_html), **page}
            texts = {"fr": paragraphs(fr_html)}
            for lang in ("en", "de"):
                if lang in urls and urls[lang] != page["fr"]:
                    html = f.get(urls[lang])
                    if html:
                        texts[lang] = paragraphs(html)
            texts = {k: v for k, v in texts.items() if v}
            if "fr" not in texts or len(texts) < 2:
                continue
            path = urlparse(page["fr"]).path.strip("/").replace("/", "_")
            segments += align_document(
                NAME,
                f"{NAME}:{site}:{path}",
                texts,
                aligner,
                url=page["fr"],
                tags=[f"title:{name}", "type:builder"],
            )
            aligner.clear_cache()
        log.info("%s: %d segments so far", site, len(segments))
    info = SourceInfo(
        name=NAME,
        title="Boat builders' websites (Beneteau, Jeanneau) — French, English and German pages",
        url="https://www.beneteau.com/",
        license="© the builders — internal reference only, not republished",
        notes="Main text by trafilatura, pages paired by hreflang or numbered slug, LaBSE sentence alignment.",
    )
    return SourceOutput(info=info, segments=segments)
