"""The nautism dataset on the Hub, next to the watchmaking one: ``data/nautic/`` built into the
same Parquet configs (``trad_gmt.build``) under ``data/nautic/processed/``.

Splits follow the desk: all of Skippers issue 101 is in the test set (the Compare page's passages
and the held-out issue of every measurement), all of issue 100 in the validation set; as in the
watchmaking dataset, 2 % of the other documents each go to test and validation by a hash.
A skippers.ch article that repeats sentences of those issues is that issue's article
(``trad_gmt.nautic.export`` holds it out of the memory for the same reason) and goes to the
same split, so no test text leaks into training through the website.
"""

import re

from trad_gmt.build import BuildConfig, BuildReport, build
from trad_gmt.hub import Card, PushConfig, push
from trad_gmt.nautic.skippers import TEST_ISSUE
from trad_gmt.nautic.store import NAUTIC, available, load

REPO = "AdleBenSalem/nautism-fr-en-de"
OUT = NAUTIC / "processed"
VALID_ISSUE = "100"
PRINT, WEB = "skippers", "skippersweb"
# Skippers' own usage first, then the reference texts, then Wikidata labels
TERM_PRIORITY: dict[str, int] = {"skippers": 1, "reference": 2, "wikidata": 3}

CARD = Card(
    pretty_name="Nautism FR/EN/DE multiparallel corpus",
    tags=["nautical", "sailing", "yachting", "terminology", "multiparallel"],
    intro="""Domain data for French → English / German translation of sailing and yachting copy
(Skippers, GMT Publishing's sailing magazine), built with the `trad-gmt` toolkit
(`uv run trad-gmt nautic collect && uv run trad-gmt nautic dataset --push`). The watchmaking
corpus is a separate dataset, `AdleBenSalem/watchmaking-fr-en-de`.""",
    about="""`segments` rows carry `granularity`, `alignment` (`embedding` = LaBSE aligner, with
`score_en` / `score_de` similarities) and source `tags` (`issue:` for the print magazine).
`skippers` is the print magazine, French and German editions page for page: Skippers prints no
English. `skippersweb` is skippers.ch, whose German and English versions are edited
translations; its English is in American spelling. The other sources are reference texts
(Swiss navigation law, the EU Recreational Craft Directive, the World Sailing Case Book,
builders' sites). Splits are made by document (`doc_id`): all of Skippers issue 101 is in the
test set and all of issue 100 in the validation set, as on the translation desk; a skippers.ch
article that repeats sentences of those issues goes to the same split; 2 % of the other
documents each go to test and validation. The terms are the collected ones
(Skippers usage, reference usage, Wikidata); the desk's curated house terms and termbase audit
are applied at export time and are not included.""",
    commit="Update nautism multiparallel dataset",
)


def _plain(t: str) -> str:
    return re.sub(r"\W+", " ", t.lower()).strip()


def pinned_docs() -> dict[str, str]:
    """skippers.ch articles that repeat sentences of the test or validation issue."""
    split_of = {TEST_ISSUE: "test", VALID_ISSUE: "validation"}
    held: dict[str, str] = {}
    for s in load(PRINT).segments:
        issue = s.doc_id.split(":")[1]
        if s.fr and issue in split_of:
            # the test issue wins over validation when a sentence is in both
            if held.get(_plain(s.fr)) != "test":
                held[_plain(s.fr)] = split_of[issue]
    # an article is the issue's when it shares two sentences, or one long one: a single short
    # line ("Par où commencer ?") recurs in unrelated articles
    shared: dict[str, list[tuple[str, int]]] = {}
    for s in load(WEB).segments:
        if s.fr and (split := held.get(_plain(s.fr))):
            shared.setdefault(s.doc_id, []).append((split, len(_plain(s.fr))))
    return {
        doc: "test" if any(sp == "test" for sp, _ in hits) else "validation"
        for doc, hits in shared.items()
        if len(hits) >= 2 or hits[0][1] >= 60
    }


def build_dataset() -> BuildReport:
    return build(
        BuildConfig(
            sources=available(),
            in_dir=NAUTIC,
            out_dir=OUT,
            pinned={f"{PRINT}:{TEST_ISSUE}:": "test", f"{PRINT}:{VALID_ISSUE}:": "validation"},
            pinned_docs=pinned_docs(),
            term_priority=TERM_PRIORITY,
        )
    )


def push_dataset() -> str:
    return push(PushConfig(repo_id=REPO, data_dir=OUT, card=CARD))
