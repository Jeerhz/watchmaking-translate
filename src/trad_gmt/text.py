"""Text normalisation and lightweight multilingual sentence splitting."""

import re
import unicodedata

from selectolax.lexbor import LexborNode as Node

SUPERSCRIPTS = str.maketrans("0123456789+-=()n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ")
SUBSCRIPTS = str.maketrans("0123456789+-=()n", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₙ")

# Abbreviations after which a period does not end a sentence (fr / en / de).
ABBREVIATIONS: frozenset[str] = frozenset(
    {
        # fr
        "p.ex",
        "ex",
        "env",
        "cf",
        "etc",
        "av",
        "apr",
        "J.-C",
        "chap",
        "fig",
        "vol",
        "réf",
        "M",
        "MM",
        "Mme",
        "Mlle",
        "Dr",
        "St",
        "Ste",
        "No",
        "n°",
        "resp",
        "max",
        "min",
        "approx",
        # en
        "e.g",
        "i.e",
        "vs",
        "Mr",
        "Mrs",
        "Ms",
        "Prof",
        "Inc",
        "Ltd",
        "Co",
        "Nos",
        "ca",
        # de
        "z.B",
        "d.h",
        "u.a",
        "usw",
        "bzw",
        "vgl",
        "Nr",
        "Abb",
        "evtl",
        "ggf",
        "inkl",
        "sog",
        "u.ä",
        "z.T",
        "s.u",
        "s.o",
        "Jh",
        "Chr",
        "v",
        "n",
    }
)

_SPACES = re.compile(r"[ \t   ]+")
_SENT_END = re.compile(r"([.!?…](?:\s?[\"»”’)])*)\s+(?=(?:[\"«“‘(\[]\s?)?[A-ZÀ-ÖØ-ÞŒ0-9])")


def normalize(text: str) -> str:
    """NFC, unify whitespace (keeps French narrow no-break spaces out), strip."""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("­", "")  # soft hyphen
    text = _SPACES.sub(" ", text)
    return text.strip()


def node_text(node: Node) -> str:
    """Flatten an HTML node to text, rendering <sup>/<sub> and dropping images."""
    for img in node.css("img"):
        img.decompose()
    for sup in node.css("sup"):
        sup.replace_with((sup.text() or "").translate(SUPERSCRIPTS))
    for sub in node.css("sub"):
        sub.replace_with((sub.text() or "").translate(SUBSCRIPTS))
    for br in node.css("br"):
        br.replace_with("\n")
    return node.text(separator="", strip=False)


def _is_abbreviation(chunk: str) -> bool:
    last = chunk.rstrip().rsplit(" ", 1)[-1].rstrip(".")
    last = last.lstrip('([«"')
    return last in ABBREVIATIONS or (len(last) == 1 and last.isalpha())


# German ordinals: "11. Rang", "1. Mai", "100. Ausgabe". A period after a number of one to
# three digits ends the sentence only when the next word opens a sentence ("dem Nomad 40. Wie
# schon …"): German capitalises nouns, so the capital alone cannot tell.
_DE_ORDINAL = re.compile(r"(?<![\d.,])\b\d{1,3}\.$")
_NEXT_WORD = re.compile(r"[\"«“‘(\[]?\s?([^\W\d_]+)")
DE_SENTENCE_OPENERS: frozenset[str] = frozenset(
    """
    Der Die Das Den Dem Des Ein Eine Einen Einem Einer Eines Kein Keine
    Er Sie Es Wir Ich Ihr Man Du Dies Diese Dieser Dieses Diesen Jene Solche
    Sein Seine Seinen Seinem Ihre Ihren Ihrem Unser Unsere Mein Meine Alle Viele Manche Jeder Jede
    Wie Was Wer Wo Wann Warum Woher Wohin Welche Welcher Welches
    Und Aber Doch Denn Oder Sondern Auch Dann Danach Damit Dabei Dazu Daher Darum Deshalb
    Deswegen Trotzdem Dennoch Jedoch Allerdings Zudem Ausserdem Außerdem Schliesslich Schließlich
    Zuerst Zunächst Erst Bereits Schon Noch Nun Jetzt Heute Hier Dort Da So Nur Nicht Gar Bald
    Mit In Im Am An Auf Aus Bei Für Nach Vor Von Vom Zum Zur Unter Über Seit Bis Ohne Durch
    Gegen Um Zwischen Hinter Neben Während Wegen Trotz Dank Laut Als Wenn Weil Ob Obwohl Falls
    Sobald Nachdem Bevor Ja Nein Eigentlich Vielleicht Leider Insgesamt Immerhin Zwar Kurz
    Gleichzeitig Anschliessend Anschließend Zusätzlich Später Erstmals Wieder Somit Also Ebenfalls
    """.split()
)


def _german_ordinal(candidate: str, rest: str) -> bool:
    """A number ending ``candidate`` is an ordinal when the next word does not open a sentence."""
    if not _DE_ORDINAL.search(candidate):
        return False
    word = _NEXT_WORD.match(rest)
    return bool(word) and word.group(1) not in DE_SENTENCE_OPENERS


def split_sentences(text: str, lang: str | None = None) -> list[str]:
    """Split a paragraph into sentences, protecting common fr/en/de abbreviations and, when
    ``lang`` is "de", German ordinals."""
    text = normalize(text)
    if not text:
        return []
    pieces: list[str] = []
    start = 0
    for match in _SENT_END.finditer(text):
        candidate = text[start : match.end(1)]
        if _is_abbreviation(candidate.rstrip('"»”’) ')):
            continue
        if lang == "de" and _german_ordinal(candidate, text[match.end() :]):
            continue
        pieces.append(candidate.strip())
        start = match.end()
    pieces.append(text[start:].strip())
    return [p for p in pieces if p]


_FUNCTION_WORDS: dict[str, frozenset[str]] = {
    "fr": frozenset(
        "le la les un une des du de et est en dans pour par sur avec qui que au aux ce cette "
        "ses son sa il elle ne pas plus".split()
    ),
    "en": frozenset(
        "the a an of and is in to for by on with which that this its it are was be as from "
        "or at".split()
    ),
    "de": frozenset(
        "der die das ein eine und ist in zu für mit von den dem des sich auf im nicht auch "
        "als wird werden".split()
    ),
}
_WORD = re.compile(r"[a-zà-öø-ÿœß]+")


def guess_lang(text: str, min_words: int = 6) -> str | None:
    """Cheap fr/en/de identification from function words; None when too short/unsure."""
    words = _WORD.findall(text.lower())
    if len(words) < min_words:
        return None
    counts = {lang: sum(w in fw for w in words) for lang, fw in _FUNCTION_WORDS.items()}
    best = max(counts, key=counts.__getitem__)
    ranked = sorted(counts.values(), reverse=True)
    return best if ranked[0] >= 2 and ranked[0] > ranked[1] else None
