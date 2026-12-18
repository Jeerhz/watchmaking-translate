import pandas as pd

from trad_gmt.mt.glossary import term_key
from trad_gmt.nautic.casebook import cases
from trad_gmt.nautic.export import _YACHT, _prose
from trad_gmt.nautic.skippers import _lang, _number
from trad_gmt.nautic.terms import _in_german, contradicted
from trad_gmt.nautic.web import Links, _post, blocks, pair


def test_issue_files() -> None:
    assert (_lang("SKIPPERS 98_ ALL150dpi"), _number("SKIPPERS 98_ ALL150dpi")) == ("de", "98")
    assert (
        _lang("Skippers_Magazine_no92_2024_Digital_F"),
        _number("Skippers_Magazine_no92_2024_Digital_F"),
    ) == ("fr", "92")
    assert (_lang("SKIPPERS_n100_DE_150_DPI"), _number("SKIPPERS_n100_DE_150_DPI")) == ("de", "100")
    assert _lang("SKIPPERS 101 - PDF WEB_FR_150_DPI") == "fr"


def test_german_match_at_word_edges() -> None:
    assert _in_german("Segel", "das grosssegel ist neu")  # compound head
    assert _in_german("Gross", "das grosssegel ist neu")  # compound start
    assert not _in_german("ross", "das grosssegel ist neu")


def test_outside_german_skippers_does_not_use() -> None:
    rows = [
        {"source": "wikidata", "fr": "bout", "de": "Tau"},
        {"source": "reference", "fr": "bout", "de": "Leine"},
        {"source": "skippers", "fr": "bout", "de": "Tau"},  # Skippers' own rows are not judged
        {"source": "reference", "fr": "étai", "de": "Stag"},  # too rare in Skippers to judge
    ]
    pairs = pd.DataFrame(
        {
            "fr": ["Il lance un bout.", "Le bout casse.", "Un bout traîne.", "Ce bout est neuf."],
            "de": ["Er wirft eine Leine.", "Die Leine reisst.", "Eine Leine hängt.", "Neu."],
        }
    )
    assert contradicted(rows, pairs) == {(term_key("bout"), "Tau"): (0, 4)}


def test_jacht_for_the_common_noun() -> None:
    def spell(t: str) -> str:
        return _YACHT.sub(lambda m: "Jacht" if m.group(0)[0] == "Y" else "jacht", t)

    assert [spell(t) for t in ("Motoryacht", "Yacht", "Yachthafen", "Segelyachten")] == [
        "Motorjacht",
        "Jacht",
        "Jachthafen",
        "Segeljachten",
    ]
    assert spell("Yacht Club") == "Yacht Club"
    assert spell("Yachting") == "Yachting"


def test_prose_filter() -> None:
    assert _prose("La flotte est partie samedi matin devant Genève.")
    assert not _prose("2017: Alan Roura est le plus jeune skipper à boucler le tour.")
    assert not _prose("Le Vendée Globe À croire qu’il suffisait de lancer la machine.")


def test_casebook_keeps_the_full_case() -> None:
    text = "CASE 3\nShort summary.\nCASE 3\nFacts: a long case body.\nDecision: upheld.\n"
    assert cases(text, "en")[3].startswith("Facts: a long case body.")
    assert list(cases(text, "en")) == [3]


def _web_post(i: int, path: str, date: str) -> dict:
    raw = {
        "id": i,
        "date": date,
        "modified": date,
        "link": f"https://skippers.ch/{path}-{i}/",
        "title": {"rendered": "L&rsquo;&eacute;quipe"},
        "content": {
            "rendered": "<h2>Rolex SailGP</h2><p>Un <strong>beau</strong> d&eacute;part.</p>"
        },
    }
    post = _post(raw)
    assert post is not None
    return post


def test_web_post_and_blocks() -> None:
    post = _web_post(7, "de/aktuell/rennen/magere-ausbeute", "2026-03-27T07:00:00")
    assert (post["lang"], post["section"], post["title"]) == ("de", "rennen", "L’équipe")
    assert post["text"] == ["Rolex SailGP", "Un beau départ."]
    assert blocks("<ul><li><p>Dans un paragraphe</p></li><li>Seul</li></ul>") == [
        "Dans un paragraphe",
        "Seul",
    ]
    assert _post({"link": "https://skippers.ch/agenda/bol-d-or-12/"}) is None


def test_web_versions_paired_by_publication_time() -> None:
    class Pages:
        """The French page of post 4 names its German version; post 5 has none. The German
        page of post 9, published a minute after post 8, names its French original. Post 40 was
        published at the same second as post 20, but its page names post 30."""

        def get(self, url: str) -> str:
            site = "https://skippers.ch"
            named = {
                "b-4/": ("de", f"{site}/de/aktuell/rennen/b-6/"),
                "d-9/": ("fr", f"{site}/actualites/regates/d-8/"),
                "-40/": ("fr", f"{site}/actualites/regates/g-30/"),
            }
            lang, href = named.get(url[-4:], ("", ""))
            return f'<link rel="alternate" hreflang="{lang}" href="{href}">' if lang else ""

    posts = [
        _web_post(1, "actualites/regates/a", "2026-03-27T07:00:00"),
        _web_post(2, "de/aktuell/rennen/a", "2026-03-27T07:00:00"),
        _web_post(3, "en/news/regattas/a", "2026-03-27T07:00:00"),
        _web_post(4, "actualites/regates/b", "2009-09-16T00:00:00"),
        _web_post(5, "actualites/regates/c", "2009-09-16T00:00:00"),
        _web_post(6, "de/aktuell/rennen/b", "2009-09-16T00:00:00"),
        _web_post(8, "actualites/regates/d", "2026-04-01T09:30:00"),
        _web_post(9, "de/aktuell/rennen/d", "2026-04-01T09:31:00"),
        _web_post(10, "actualites/regates/e", "2026-04-02T09:30:00"),
        _web_post(20, "actualites/regates/f", "2026-05-01T05:00:00"),
        _web_post(30, "actualites/regates/g", "2026-04-30T05:00:00"),
        _web_post(40, "de/aktuell/rennen/g", "2026-05-01T05:00:00"),
    ]
    assert pair(posts, Links(Pages())) == [  # type: ignore[arg-type]
        {"fr": 1, "de": 2, "en": 3, "by": "date"},
        {"fr": 4, "de": 6, "by": "hreflang"},
        {"fr": 5, "by": ""},
        {"fr": 8, "de": 9, "by": "hreflang"},
        {"fr": 10, "by": ""},
        {"fr": 20, "by": ""},
        {"fr": 30, "de": 40, "by": "hreflang"},
    ]


def test_sense_check_counts_only_the_same_meaning() -> None:
    from trad_gmt.nautic.senses import decide, judge

    pairs = [["fr", "de"]] * 8
    trips = [{"n": i, "same_sense": False, "rendering": ""} for i in range(6)]
    hull = [{"n": i, "same_sense": True, "rendering": "Gewicht"} for i in (6, 7)]
    # déplacement → Verdrängung: 48 of 275 pairs, but 6 of 8 others are trips
    v = judge(
        {"key": ["deplacement"], "de": "Verdrängung", "used": 48, "seen": 275, "pairs": pairs},
        trips + hull,
    )
    assert v["keep"] and v["share"] > 0.4
    # spi → Spinnaker: every other pair has the sail, printed "Spi"
    spi = [{"n": i, "same_sense": True, "rendering": "Spi"} for i in range(8)]
    v = judge({"key": ["spi"], "de": "Spinnaker", "used": 38, "seen": 198, "pairs": pairs}, spi)
    assert not v["keep"] and v["renderings"] == [("Spi", 8)]
    # a pronoun or a rephrasing is no evidence either way
    gone = [{"n": i, "same_sense": True, "rendering": ""} for i in range(8)]
    assert judge({"key": ["x"], "de": "Y", "used": 3, "seen": 40, "pairs": pairs}, gone)["keep"]
    # a counted use that the second step finds is no translation ("plateforme" → "Deck")
    deck = {"key": ["plateforme"], "de": "Deck", "used": 36, "seen": 302, "pairs": pairs}
    v = judge(deck, [{"n": i, "same_sense": False, "rendering": ""} for i in range(8)])
    assert v["keep"]
    assert not decide(v | {"use_sampled": 8, "use_confirmed": 0})["keep"]


def test_build_pins_single_documents_before_prefixes() -> None:
    from trad_gmt.build import BuildConfig, _split_of

    cfg = BuildConfig(
        pinned={"skippers:101:": "test"},
        pinned_docs={"skippersweb:7": "test", "skippers:101:p1": "validation"},
    )
    assert _split_of("skippersweb:7", cfg) == "test"
    assert _split_of("skippers:101:p1", cfg) == "validation"
    assert _split_of("skippers:101:p2", cfg) == "test"
