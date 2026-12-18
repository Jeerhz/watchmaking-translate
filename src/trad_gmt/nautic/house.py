"""Skippers house terms found by comparing the desk's German with Skippers' own.

The review of December 2026 (``trad_gmt.nautic.review``: Claude's draft and DeepL on 30 passages
of issues 99–100, the desk's memory without those issues) listed where the drafts' German
differed from Skippers'. A difference became a house term only after it was counted in the whole
magazine: ``n`` of ``of`` French–German sentence pairs of issues 92–100 with the French term use
the German. They rank first in the termbase (priority 0), before the automatic Skippers usage.

``WRONG`` removes equivalents from other sources that the review showed to be wrong for Skippers.
The outside equivalents that Skippers' own pairs contradict are found by counting, at every
export (``trad_gmt.nautic.terms.contradicted``).
"""

from trad_gmt.mt.glossary import term_key
from trad_gmt.schemas import TermEntry

NAME = "skippers-house"

# (French, German, sentences with the French term whose German uses it, sentences with the term)
HOUSE: list[tuple[str, str, int, int]] = [
    ("foil", "Foil", 67, 71),  # the reference texts' "Foilingschwert" never appears
    ("spi", "Spi", 13, 17),  # "Spinnaker" 4
    ("Coupe de l’America", "America’s Cup", 18, 19),
    ("Trophée Jules Verne", "Jules Verne Trophy", 4, 7),  # never "Jules-Verne-Trophäe"
    ("Mini Transat", "Mini-Transat", 16, 20),  # German text: 16 "Mini-Transat", 4 "Mini Transat"
    ("catboat", "Catboat", 1, 1),  # Wikidata's "Catboot" never appears
    ("mers du Sud", "Südpolarmeer", 3, 3),  # the desk wrote "Südmeere" (second review)
    # the automatic Skippers usage was attested by substring: "Final" inside "Finale", "Gross"
    # inside "Grosssegel" (and the adjective "gross"), "Kite" inside "Kitesurfen"
    ("finale", "Finale", 15, 21),  # "Final" 1
    ("grand-voile", "Grosssegel", 13, 25),  # "Gross" 5
    ("GV", "Grosssegel", 5, 7),
    ("kitesurf", "Kitesurfen", 8, 14),  # "Kite" 2
    # counted on print and skippers.ch (issues 99–101 held out) after the ablation of December
    # 2026 showed the desk writing German Skippers does not print
    ("cockpit avant", "vorderes Cockpit", 6, 7),  # the automatic "Buglounge" 0
    ("plateforme de bain", "Badeplattform", 8, 8),  # the reference texts' "Badedeck" 0
    # counted on print and skippers.ch after the German review of December 2026 (18 passages of
    # issue 101 through the deployed desk, read against Skippers' German)
    ("temps compensé", "berechnete Zeit", 81, 117),  # "nach berechneter Zeit"; "Zeitwertung" 10
    ("podium", "Podest", 359, 718),  # "Podium" 70 with podium(s); "Podestplätze"
    ("podiums", "Podest", 70, 111),
    ("cuisine", "Küche", 270, 480),  # "Pantry" 136
    ("refit", "Refit", 10, 22),  # never "Überholung"
    ("dessinateur", "Zeichner", 5, 7),  # "Designer" 2, never "Konstrukteur"
    # the 6 Metre JI: "6mR" 40, "Sechser" 26; never the French abbreviation (one entry per spelling)
    ("6mJI", "6mR", 40, 113),
    ("6 mJI", "6mR", 40, 113),
    ("6m JI", "6mR", 40, 113),
    ("6 m JI", "6mR", 40, 113),
    # counted on print and skippers.ch (issue 101 held out) after the translator's ratings of
    # December 2026 marked the desk's "Hochseesegeln", which drops the racing: "Offshore" 96,
    # "Hochseesegeln" 22
    ("course au large", "Hochseeregatten", 141, 402),
]

# English, counted on skippers.ch's English articles (Skippers has no English print edition):
# (French, English, sentences with the French term whose English uses it, sentences with the
# term). Priority 1, not 0: ranked first and named "Skippers usage", but an English source text
# does not get the reverse as a rule ("race" is mostly "course") and other renderings Skippers
# prints ("heat", "round") are not flagged
HOUSE_EN: list[tuple[str, str, int, int]] = [
    # "la dernière manche" → "the final race"; "heat" 9, "round" 7, the reference texts' "leg" 1
    ("manche", "race", 38, 61),
]

# (French term, German equivalent) pairs to drop from every other source
WRONG: set[tuple[tuple[str, ...], str]] = {
    (term_key("foil"), "Foilingschwert"),
    (term_key("catboat"), "Catboot"),
    (term_key("finale"), "Final"),
    (term_key("grand-voile"), "Gross"),
    (term_key("GV"), "Gross"),
    (term_key("kitesurf"), "Kite"),
    # attested inside other words too, and not Skippers' choice: "motorisation" → Motoren 3,
    # Antrieb 2, Motorisierung 1 ("Motor" only in "Verbrennungsmotor"…); "aile" → Flügel 3,
    # Wing 3, Flügelsegel 2; "multicoque" → Multihull 4, Katamaran 3, Trimaran 1 (the style
    # guide says how to choose; "Mehrrumpf" alone is no word)
    (term_key("motorisation"), "Motor"),
    (term_key("aile"), "Segel"),
    (term_key("multicoque"), "Katamaran"),
    (term_key("multicoque"), "Mehrrumpf"),
    (term_key("cockpit avant"), "Buglounge"),
}


def terms() -> list[dict]:
    return [
        TermEntry(
            id=f"{NAME}:{'_'.join(term_key(fr))}",
            source="skippers",
            source_id="_".join(term_key(fr)),
            fr=fr,
            de=de,
            priority=0,
            definition_de=f"Skippers: {n} of {of} sentences (house term)",
        ).model_dump()
        for fr, de, n, of in HOUSE
    ] + [
        TermEntry(
            id=f"{NAME}:en:{'_'.join(term_key(fr))}",
            source="skippers",
            source_id="_".join(term_key(fr)),
            fr=fr,
            en=en,
            priority=1,
            definition_en=f"skippers.ch: {n} of {of} sentences (house term)",
        ).model_dump()
        for fr, en, n, of in HOUSE_EN
    ]


def keep(row: dict) -> bool:
    """False for a term row whose German the review showed to be wrong for Skippers."""
    return not (row.get("de") and (term_key(row["fr"] or ""), row["de"]) in WRONG)
