"""Skippers' own website: skippers.ch publishes its articles in French, German and English.

The print editions exist in French and German only (``trad_gmt.nautic.skippers``); the website
is the only place where Skippers' own English can be read, and it holds far more German than
the ten issues the desk started from.

The site's WordPress API returns the posts of every language, 100 per request, with their
text, title and date: the whole archive is about 150 requests. A translation is a post of its
own and the API does not say which post it translates. Up to 2019 it kept its original's
publication time to the second, so posts are paired by that time first (checked on the page
when the two posts were not created one after the other). The pages say the rest
in their ``hreflang`` links: the French pages when several French posts share a time, then the
page of every translation still unpaired (since 2020 a translation is published a minute or two
after its original). On 500 articles whose pages were all read, the two steps together give the
pairs the pages name. The German and English versions are edited
translations, not sentence-for-sentence ones, so only well-aligned sentences are kept (LaBSE,
as for every other source).

The export uses the German pairs to check the termbase against Skippers usage, not as
examples, and leaves the English out (``trad_gmt.nautic.export.WEB`` says why).

© GMT Publishing / Skippers — used inside the private bundle, as the print issues are.

``data/nautic/skippersweb/`` (gitignored):

    posts.jsonl      every post as published, one per line: id, lang, date, modified, section,
                     url, title, text (its paragraphs and headings)
    articles.csv     the index: one French article per row with its German and English versions
                     (ids, titles, urls, words) and how they were paired
    links.jsonl      the hreflang links of the pages looked up for the pairing (kept so that a
                     new crawl only reads the pages it has not seen)
    README.md        what the archive holds: articles by year, language and section
    segments.jsonl   aligned sentence pairs (with source.json and terms.jsonl, as every source)

    uv run trad-gmt nautic web crawl          # posts.jsonl, links.jsonl, articles.csv, README.md
    uv run trad-gmt nautic web pair           # articles.csv and README.md again, without the API
    uv run trad-gmt nautic collect skippersweb
"""

import html
import json
import logging
import re
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from tqdm import tqdm

from trad_gmt.align import SentenceAligner
from trad_gmt.io import SourceOutput
from trad_gmt.nautic.builders import DELAY_S, Fetcher, HTMLParser, hreflang
from trad_gmt.nautic.store import NAUTIC
from trad_gmt.schemas import ParallelSegment, SourceInfo
from trad_gmt.sources.common import align_document
from trad_gmt.text import node_text, normalize

log = logging.getLogger(__name__)

NAME = "skippersweb"
SITE = "https://skippers.ch"
API = f"{SITE}/wp-json/wp/v2/posts"
DIR = NAUTIC / NAME
POSTS = DIR / "posts.jsonl"
ARTICLES = DIR / "articles.csv"
LINKS = DIR / "links.jsonl"
README = DIR / "README.md"
LANGS = ("fr", "de", "en")
# /actualites/<section>/<slug>-<id>/, /de/aktuell/…, /en/news/…
_POST = re.compile(r"^https://skippers\.ch/(?:(de)/aktuell|(en)/news|actualites)/([^/]+)/[^/]+/$")
# a paragraph long enough to hold a sentence, as for the builders' pages
MIN_WORDS = 6
# pages read at once for the pairing: with the fetcher's pause, about one request a second
WORKERS = 3
# post ids further apart than this: a pair made on the publication time is checked on the page
FAR = 3


def blocks(content: str) -> list[str]:
    """The paragraphs, headings and list items of a post's rendered HTML, in order."""
    out: list[str] = []
    for node in HTMLParser(content).css("p, h2, h3, h4, li, blockquote"):
        if node.tag in ("li", "blockquote") and node.css_first("p"):
            continue
        text = normalize(node_text(node).replace("\n", " "))
        if text:
            out.append(text)
    return out


def _post(raw: dict) -> dict | None:
    m = _POST.match(raw["link"])
    if not m:
        return None
    return {
        "id": raw["id"],
        "lang": m.group(1) or m.group(2) or "fr",
        "date": raw["date"],
        "modified": raw["modified"],
        "section": m.group(3),
        "url": raw["link"],
        "title": normalize(html.unescape(raw["title"]["rendered"])),
        "text": blocks(raw["content"]["rendered"]),
    }


def fetch(f: Fetcher) -> list[dict]:
    """Every post of the site, oldest id first."""
    posts: list[dict] = []
    skipped: Counter[str] = Counter()
    page, pages = 1, 1
    with tqdm(desc=f"{NAME}: posts") as bar:
        while page <= pages:
            r = f.client.get(
                API,
                params={
                    "per_page": 100,
                    "page": page,
                    "orderby": "id",
                    "order": "asc",
                    "_fields": "id,date,modified,link,title,content",
                },
            )
            r.raise_for_status()
            pages = int(r.headers["x-wp-totalpages"])
            for raw in r.json():
                post = _post(raw)
                if post:
                    posts.append(post)
                else:
                    skipped[raw["link"].split("/")[3]] += 1
            bar.total = pages
            bar.update(1)
            page += 1
            time.sleep(DELAY_S)
    if skipped:
        log.info("posts outside the news sections, left out: %s", dict(skipped))
    return posts


def _plain(group: dict[str, list[dict]]) -> bool:
    """One French post at that time, at most one per other language: the time pairs them."""
    return len(group["fr"]) == 1 and all(len(group[lang]) <= 1 for lang in ("de", "en"))


class Links:
    """The language versions each page names (its ``hreflang`` links), read once.

    With a ``path`` the answers are kept on disk as they come, so an interrupted or repeated
    crawl reads only the pages it has not seen. A page that could not be fetched is not kept."""

    def __init__(self, f: Fetcher, path: Path | None = None) -> None:
        self.f = f
        self.path = path
        self.known: dict[str, dict[str, str]] = (
            {r["url"]: r["links"] for r in _read(path)} if path else {}
        )

    def _fetch(self, url: str) -> tuple[str, dict[str, str] | None]:
        page = self.f.get(url)
        return url, None if page is None else hreflang(page)

    def load(self, urls: list[str], desc: str) -> None:
        todo = [u for u in dict.fromkeys(urls) if u not in self.known]
        if not todo:
            return
        out = self.path.open("a", encoding="utf-8") if self.path else None
        with ThreadPoolExecutor(WORKERS) as pool:
            for url, links in tqdm(pool.map(self._fetch, todo), total=len(todo), desc=desc):
                if links is None:
                    continue
                self.known[url] = links
                if out:
                    out.write(json.dumps({"url": url, "links": links}, ensure_ascii=False) + "\n")
                    out.flush()
        if out:
            out.close()

    def __getitem__(self, url: str) -> dict[str, str]:
        return self.known.get(url, {})


def pair(posts: list[dict], links: Links) -> list[dict]:
    """One row per French article: its German and English posts (ids) and how they were found.

    ``by`` is "date" (the only French post published at that second, with at most one post per
    other language), "hreflang" (named by a page: the French one when several French posts
    share the time, otherwise the translation's own), "date+hreflang" (one version each way)
    or "" (no translation)."""
    by_url = {p["url"]: p for p in posts}
    at: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for p in posts:
        at[p["date"]][p["lang"]].append(p)
    rows: dict[int, dict] = {}
    unsure: list[dict] = []
    for group in at.values():
        if _plain(group) and (group["de"] or group["en"]):
            others = {lang: group[lang][0]["id"] for lang in ("de", "en") if group[lang]}
            rows[group["fr"][0]["id"]] = {"fr": group["fr"][0]["id"], **others, "by": "date"}
            continue
        rows |= {p["id"]: {"fr": p["id"], "by": ""} for p in group["fr"]}
        if group["de"] or group["en"]:
            unsure += group["fr"]
    paired = {r[lang] for r in rows.values() for lang in ("de", "en") if r.get(lang)}

    def add(fr: dict, named: dict[str, dict]) -> None:
        row = rows[fr["id"]]
        new = {
            lang: p["id"]
            for lang, p in named.items()
            if p["lang"] == lang and lang not in row and p["id"] not in paired
        }
        if new:
            row |= new
            row["by"] = "date+hreflang" if row["by"] == "date" else "hreflang"
            paired.update(new.values())

    def named(url: str) -> dict[str, dict]:
        return {lang: by_url[u] for lang, u in links[url].items() if u in by_url}

    # a translation is created right after its original (ids 1 apart for four pairs in five);
    # when the ids are further apart the translation's page is asked, and a page naming another
    # French article undoes the pair (3 of 390 such pairs in December 2026)
    by_id = {p["id"]: p for p in posts}
    far = [
        (r, lang)
        for r in rows.values()
        for lang in ("de", "en")
        if abs(r.get(lang, r["fr"]) - r["fr"]) > FAR
    ]
    links.load([by_id[r[lang]]["url"] for r, lang in far], f"{NAME}: date pairs far apart")
    for r, lang in far:
        fr = named(by_id[r[lang]]["url"]).get("fr")
        if fr and fr["lang"] == "fr" and fr["id"] != r["fr"]:
            paired.discard(r.pop(lang))
            r["by"] = "date" if r.get("de") or r.get("en") else ""

    links.load([p["url"] for p in unsure], f"{NAME}: French pages sharing a date")
    for p in unsure:
        add(p, {lang: q for lang, q in named(p["url"]).items() if lang != "fr"})
    # the German page names the English one too, so most English pages need no request
    for lang in ("de", "en"):
        left = [p for p in posts if p["lang"] == lang and p["id"] not in paired]
        links.load([p["url"] for p in left], f"{NAME}: unpaired {lang} pages")
        for p in left:
            versions = named(p["url"])
            fr = versions.pop("fr", None)
            if fr and fr["lang"] == "fr":
                add(fr, versions | {lang: p})
    orphans = Counter(p["lang"] for p in posts if p["lang"] != "fr" and p["id"] not in paired)
    log.info(
        "%d French articles: %s; translations without a French original: %s",
        len(rows),
        dict(Counter(r["by"] or "untranslated" for r in rows.values())),
        dict(orphans),
    )
    return sorted(rows.values(), key=lambda r: r["fr"])


def index(posts: list[dict], rows: list[dict]) -> pd.DataFrame:
    """``articles.csv``: the French articles with their versions, newest first."""
    by_id = {p["id"]: p for p in posts}
    out = []
    for r in rows:
        version = {"fr": by_id[r["fr"]], "de": by_id.get(r.get("de")), "en": by_id.get(r.get("en"))}
        fr = version["fr"]
        row: dict = {"id": fr["id"], "date": fr["date"][:10], "section": fr["section"]}
        for lang, p in version.items():
            row[f"title_{lang}"] = p["title"] if p else ""
            row[f"words_{lang}"] = sum(len(t.split()) for t in p["text"]) if p else 0
        row |= {"id_de": r.get("de") or "", "id_en": r.get("en") or "", "paired_by": r["by"]}
        row |= {f"url_{lang}": p["url"] if p else "" for lang, p in version.items()}
        out.append(row)
    return pd.DataFrame(out).sort_values(["date", "id"], ascending=False)


def readme(df: pd.DataFrame, posts: list[dict]) -> str:
    """What the archive holds, written next to it."""

    def counts(key: pd.Series) -> pd.DataFrame:
        t = pd.DataFrame(
            {
                "French articles": df.groupby(key).size(),
                "with German": df[df.id_de != ""].groupby(key).size(),
                "with English": df[df.id_en != ""].groupby(key).size(),
            }
        )
        return t.fillna(0)

    def table(t: pd.DataFrame, first: str) -> str:
        head = f"| {first} | " + " | ".join(t.columns) + " |\n|---|" + "---:|" * len(t.columns)
        body = [f"| {i} | " + " | ".join(f"{int(v):,}" for v in r) + " |" for i, r in t.iterrows()]
        return "\n".join([head, *body])

    words = {lang: int(df[f"words_{lang}"].sum()) for lang in LANGS}
    langs = Counter(p["lang"] for p in posts)
    sections = counts(df.section).sort_values("French articles", ascending=False)
    files = {
        "posts.jsonl": (
            "Every post as published, one per line: `id`, `lang`, `date`, `modified`, `section`, "
            f"`url`, `title`, `text` (paragraphs and headings). {len(posts):,} posts: "
            f"{langs['fr']:,} French, {langs['de']:,} German, {langs['en']:,} English."
        ),
        "articles.csv": (
            "The index: one French article per row, newest first, with its German and English "
            "versions (ids, titles, words, urls) and how they were paired (`date`: same "
            "publication second; `hreflang`: named by the page of one of the versions)."
        ),
        "links.jsonl": (
            "The `hreflang` links of the pages read for the pairing, one page per line. Kept so "
            "that the next crawl reads only new pages."
        ),
        "segments.jsonl": (
            "Aligned sentence pairs (with `source.json` and `terms.jsonl`), written by "
            "`uv run trad-gmt nautic collect skippersweb`."
        ),
    }
    listing = "\n".join(f"| `{name}` | {what} |" for name, what in files.items())
    return f"""# skippers.ch archive

Skippers' web articles, from the site's WordPress API ({API}), fetched
{time.strftime("%Y-%m-%d")}. © GMT Publishing / Skippers: client data, internal use only.
Written by `uv run trad-gmt nautic web crawl` (`src/trad_gmt/nautic/web.py`); do not edit by hand.

| File | What it holds |
|---|---|
{listing}

{len(df):,} French articles ({words["fr"]:,} words); {int((df.id_de != "").sum()):,} have a German
version ({words["de"]:,} words) and {int((df.id_en != "").sum()):,} an English one
({words["en"]:,} words).

## By year of publication

{table(counts(df.date.str[:4]), "Year")}

## By section

{table(sections, "Section")}
"""


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    # not splitlines(): article text holds U+2028 and other characters it would split on
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line]


def crawl(refetch: bool = True) -> Path:
    """Fetch the archive and write ``posts.jsonl``, ``articles.csv`` and ``README.md``.

    ``refetch=False`` pairs the posts already on disk again."""
    f = Fetcher()
    DIR.mkdir(parents=True, exist_ok=True)
    if refetch:
        posts = fetch(f)
        POSTS.write_text(
            "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in posts), encoding="utf-8"
        )
    posts = _read(POSTS)
    rows = pair(posts, Links(f, LINKS))
    df = index(posts, rows)
    df.to_csv(ARTICLES, index=False)
    README.write_text(readme(df, posts), encoding="utf-8")
    return DIR


def collect() -> SourceOutput:
    by_id = {p["id"]: p for p in _read(POSTS)}
    articles = pd.read_csv(ARTICLES, keep_default_na=False)
    articles = articles[(articles.id_de != "") | (articles.id_en != "")]
    aligner = SentenceAligner()
    segments: list[ParallelSegment] = []
    for a in tqdm(articles.to_dict("records"), desc=f"{NAME}: align"):
        ids = {"fr": a["id"], "de": a["id_de"], "en": a["id_en"]}
        texts = {
            lang: [t for t in by_id[int(i)]["text"] if len(t.split()) >= MIN_WORDS]
            for lang, i in ids.items()
            if i != ""
        }
        texts = {lang: paras for lang, paras in texts.items() if paras}
        if "fr" not in texts or len(texts) < 2:
            continue
        segments += align_document(
            NAME,
            f"{NAME}:{a['id']}",
            texts,
            aligner,
            url=a["url_fr"],
            tags=["title:skippers.ch", "type:web", f"date:{a['date']}", f"section:{a['section']}"],
        )
        aligner.clear_cache()
    info = SourceInfo(
        name=NAME,
        title="skippers.ch — Skippers' web articles in French, German and English",
        url=SITE,
        license="© GMT Publishing / Skippers — internal use only",
        notes=(
            f"{len(articles)} translated articles from the site's WordPress API, versions paired "
            "by publication time and the pages' hreflang links, LaBSE sentence alignment. The "
            "German and English versions are edited translations."
        ),
    )
    return SourceOutput(info=info, segments=segments)
