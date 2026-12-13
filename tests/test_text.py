from trad_gmt.text import normalize, split_sentences


def test_split_protects_abbreviations() -> None:
    text = "Rythme cardiaque (p.ex. pouls). La montre subit un choc. Voir z.B. Uhr."
    assert split_sentences(text) == [
        "Rythme cardiaque (p.ex. pouls).",
        "La montre subit un choc.",
        "Voir z.B. Uhr.",
    ]


def test_split_keeps_french_quotes_and_decimals() -> None:
    text = "« Il dit. » Puis g vaut 9.80665 m/s². Fin."
    assert split_sentences(text) == ["« Il dit. »", "Puis g vaut 9.80665 m/s².", "Fin."]


def test_normalize_spaces() -> None:
    assert normalize("  montre : cadran  ") == "montre : cadran"


def test_split_sentences_keeps_german_ordinals() -> None:
    text = "Nach einem starken 11. Rang an der Mini-Transat 2013 fasste er einen Entschluss. Er segelte."
    assert split_sentences(text, "de") == [
        "Nach einem starken 11. Rang an der Mini-Transat 2013 fasste er einen Entschluss.",
        "Er segelte.",
    ]
    assert split_sentences("Vom 2. bis 9. Mai kreuzten Boote. Am 11. November kam er an.", "de") == [
        "Vom 2. bis 9. Mai kreuzten Boote.",
        "Am 11. November kam er an.",
    ]
    # a number that ends the sentence: the next word opens one
    assert split_sentences("Er segelte auf dem Nomad 40. Wie schon 2019 gewann er.", "de") == [
        "Er segelte auf dem Nomad 40.",
        "Wie schon 2019 gewann er.",
    ]
    # only German: other languages split as before
    assert split_sentences("Il finit 11. Rang est un mot.", "fr") == ["Il finit 11.", "Rang est un mot."]
