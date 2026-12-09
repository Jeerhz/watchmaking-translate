import pandas as pd

from trad_gmt.mt.glossary import term_key
from trad_gmt.nautic.casebook import cases
from trad_gmt.nautic.export import _YACHT, _prose
from trad_gmt.nautic.skippers import _lang, _number
from trad_gmt.nautic.terms import _in_german, contradicted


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
