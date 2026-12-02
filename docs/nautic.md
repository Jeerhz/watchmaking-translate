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

## Review against Skippers' German (December 2026)

`uv run trad-gmt nautic review …` translates Skippers passages with the local desk and compares
them with what Skippers printed. The review bundle keeps issues 99–101 out of the examples, so a
passage never finds its own published German there; the local desk reads it when started with
`BUNDLE_NAUTIC=<path>`.

```
uv run trad-gmt nautic review bundle
(webapp) BUNDLE_NAUTIC=$PWD/../data/nautic/review/bundle-nautic.json.gz npx next start -p 3457
uv run trad-gmt nautic review translate                    # Claude's draft and DeepL, issues 99–100
uv run trad-gmt nautic review analyse | report             # Claude sorts the differences
uv run trad-gmt nautic review translate --name test101-after --issue 101 --n 40 --url http://localhost:3456
uv run trad-gmt nautic review score --name test101-after --issue 101
```

First round, 30 passages of issues 99–100: most differences were Skippers' own free
rewriting, which a translation should not copy. Each recurring difference was counted on issues
92–100 before it became a rule:

- termbase (`trad_gmt.nautic.house`, priority 0): foil → Foil (67 of 71 sentences; the reference
  texts' "Foilingschwert" removed), spi → Spi (13 of 17), Coupe de l’America → America’s Cup,
  Trophée Jules Verne → Jules Verne Trophy, Mini Transat → Mini-Transat, catboat → Catboat
  (Wikidata's "Catboot" removed). House terms may now keep the French spelling (Skipper,
  Cockpit, Gennaker…): 42 such Skippers terms are back in the termbase;
- German style guide (`trad_gmt.nautic.style`): typographic apostrophe, boat names without
  quotation marks, numbers from 13 in figures, units written out in running text (Meter,
  Quadratmeter, Tonnen, Kilo, Euro), inclusive forms (Seglerinnen und Segler, Teilnehmende),
  "Platz" for placings, "Jacht", Genfersee, the gender of multihulls (masculine) and monohulls
  (feminine), "die Bol d’Or", "der SailGP". The old claim "Multihull, never Mehrrumpfboot" was
  wrong (6 against 5) and is corrected.

DeepL's own drafts also print Swiss-German conventions Skippers does not use (12.40 m with a
point, 20’000, «Boat names»); in the default system the Claude editor corrects them from the
style guide.

## Measured so far

French → German on 26 passages of the held-out issue 101, chrF against Skippers' German, before
the review's fixes: Claude's draft 56.0, DeepL alone 55.1. The same run after the fixes is still
to do (`test101-after` above). chrF rewards closeness to one translation, and Skippers rewrites
freely: the editorial team's ratings on the Compare page remain the real test.
