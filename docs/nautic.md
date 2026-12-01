# Nautism: translation system for Skippers

Skippers is GMT Publishing's Swiss sailing and yachting magazine. The desk translates its copy
from French or English into French, English and German (Swiss or Germany spelling). It is the
watchmaking system with nautical data: same retrieval, prompts, editor, checks and pages,
chosen on the desk's first page.

## Data

| Source | Languages | Size | Used for | Licence |
|---|---|---|---|---|
| Skippers issues 92–101 (client PDFs) | FR ↔ DE | 8,085 aligned sentence pairs; issue 101 held out | House examples (French → German), Skippers usage terms, Compare passages | Client data, internal only |
| Skippers usage terms | FR → DE | ~500 renderings from 1,212 proposed terms | Termbase, first rank | Derived from the above |
| Swiss navigation law, Fedlex (ONI, LNI, Lake Geneva and Lake Constance rules, engines, Lake Maggiore convention) | FR ↔ DE | 3,173 sentences | Reference examples, Swiss legal and seamanship German | Not protected (Art. 5 CopA) |
| EU Recreational Craft Directive 2013/53/EU | EN, FR, DE | 1,104 sentences | Reference examples: hull, stability, engines, design categories | Reuse with attribution |
| World Sailing Case Book 2025–28 (FFVoile translation) | EN ↔ FR | 2,321 sentences | Reference examples: racing rules language | © World Sailing / FFVoile, internal reference only |
| Beneteau, Jeanneau websites | EN, FR, DE | see `data/nautic/builders` | Reference examples: boat descriptions | © builders, internal reference only |
| Wikidata, French Wikipedia nautical categories | EN, FR, DE | ~1,000 common-noun concepts | Termbase, last rank | CC0 |

Skippers prints no English edition, so nothing shows how Skippers itself writes English: English
comes from the reference texts and Wikidata, and the English style guide is not measured.

Considered and left out: yacht.de (reuse forbidden), mobilesport.ch and the Stirling EN–FR
sailing dictionary (non-commercial licences), the full French racing rules (sold by subscription
only), IATE (the bulk download needs an EU Login account; data from its API is not cleared for
commercial use).

## How each part works

- **Termbase.** Keyed on French. Ranked: Skippers usage (house rule when attested in at least 4
  sentences and half of those containing the term), reference usage, Wikidata. Skippers and
  reference terms are proposed by Claude from aligned pairs (Batch API) and kept only when the
  rendering appears in the pairs. The English-keyed termbase is the same read from its English
  side, checked against the English–French and English–German pairs.
- **Examples.** French → German: two Skippers pairs and one reference pair per sentence. Every
  other direction: three reference pairs (no Skippers English exists).
- **Style guides.** German and French measured on Skippers: Swiss German (14 ß against 5,063 ss),
  «…», "Knoten", "Seemeilen", "Fuss", "Crew", "Multihull", "Werft"; French « … », 24’000 with an
  apostrophe, "nœuds", "milles", "pieds", "spi", "grand-voile". English: GMT's English rules
  plus yachting usage.
- **DeepL.** No glossary or style list for Skippers yet: the surrounding paragraphs and up to five
  term instructions from the nautical termbase.
- **Prompts.** The watchmaking prompts with the publication and subject swapped (Skippers,
  nautical, yachting journalist); the watchmaking prompts are unchanged byte for byte.

## Commands

```
uv run trad-gmt nautic collect [skippers wikidata-nautic fedlex eulaw casebook builders]
uv run trad-gmt nautic terms submit | collect             # Skippers usage (Claude batch)
uv run trad-gmt nautic reference-terms submit | collect   # reference usage (Claude batch)
uv run trad-gmt nautic export --push                      # bundle → private Hub dataset
```

The Skippers PDFs are read from `~/Downloads/wetransfer_skippers_2026-09-29_0712`. Everything
lands in `data/nautic/` (gitignored) and `webapp/data/bundle-nautic.json.gz`. Deploying needs the
nautism bundle on the Hub before the push, as for watchmaking.

## Not measured yet

No quality measurement in any nautism direction. The fair first test is French → German on the
held-out Skippers issue 101, against Skippers' own German: the Compare page loads those passages
by default.
