"""House style for nautism (Skippers): German and French measured on the magazine's own editions.

Counts in brackets are occurrences in Skippers issues 92–101 (8,085 aligned French–German
sentence pairs). Skippers prints Swiss German: 14 ß against 5,063 "ss" words, «…» quotes (936,
one „…“), thousands with a space ("24 000 Seemeilen", 38) and prices "CHF 1950.–"; its French
uses « … » (905), thousands with an apostrophe ("24’000 milles", 112), a decimal comma and
"CHF 1’950.-". Skippers has no English edition: the English guide is GMT's English house style
with standard yachting usage, not measured.
"""

STYLE_EN = """\
House style — Skippers in English (sailing and yachting magazine of GMT Publishing)

Voice
- Polished, knowledgeable magazine English for sailors, racing fans and yacht owners. Write as a
  native yachting journalist would, not as a translator: recast heavy French syntax, split very
  long sentences — but never drop information.
- Keep the register of the source: race reports stay vivid and precise, boat tests technical,
  spec boxes terse and in list form ("LOA: 12.40 m; Beam: 4.10 m; Displacement: 7.2 t").
- Headings and titles in sentence case unless they are proper names.

Spelling and typography
- British spelling: metre, harbour, colour, centre, manoeuvre, programme, -ise verbs.
- Curly quotes “…” for quotations (‘…’ inside them) and the curly apostrophe ’. French
  guillemets « » become “ ”.
- Spaced en dash " – " for parenthetical dashes (not em dashes). Remove French spaces before
  : ; ! ?
- Numbers: thousands with a comma, decimals with a point (24,000 nautical miles; 12.40 m).
  Prices "CHF 1,950", "€395,000".

Nautical conventions
- Units as in the source: knots, nautical miles (written out in running text), metres, feet
  ("a 50-footer", "a 41 ft one-design"), tonnes; "ch"/"CV" → hp.
- A boat is "she"; a class or model name used as a noun may be "it".
- Use the exact sailing word: upwind / close-hauled, reaching, downwind, tack, gybe, bear away,
  head up, port, starboard, windward, leeward, mark, leg, start line, finish line, corrected time,
  multihull, monohull, one-design, foiling, skipper, crew, helm / helmsman, trimmer, bowman.
- Boat, class, team, club, race and sponsor names stay exactly as in the source; boat names are
  not translated and keep their capitals.
"""

STYLE_DE = """\
Hausstil — Skippers Deutsch (Segel- und Yachtmagazin)

Stimme
- Lebendiges, sachkundiges Magazindeutsch für Seglerinnen, Segler und Yachteigner. Natürlich
  formulieren wie ein deutschsprachiger Segeljournalist: französische Satzgefüge umbauen,
  Nominalstil vermeiden, aber keine Information weglassen.
- Register der Vorlage beibehalten: Regattaberichte lebendig, Bootstests technisch,
  Datenkästen knapp und als Liste ("Länge: 12,40 m; Breite: 4,10 m").

Typografie
- Gedankenstrich mit Leerzeichen " – " (305, kein Geviertstrich). Dezimalkomma (12,40 m).

Nautische Konventionen (wie Skippers sie schreibt)
- Einheiten: "Knoten" ausgeschrieben (151, selten "kn"), "Seemeilen" (75), "Fuss" (72):
  "ein 50-Fuss-Katamaran"; "Meter" im Fliesstext meist ausgeschrieben (99 gegen 23 "m"),
  in Datenangaben "m"; Leistung in "PS" (23).
- Skippers verwendet die im Schweizer Segelsport üblichen Lehnwörter: "Crew" (98, kaum
  "Mannschaft"), "Skipper" (88), "Multihull" (13, nie "Mehrrumpfboot"), "Foiler" (29),
  "Spi" (16) neben "Spinnaker", "Gennaker", "Code 0", "Genua" (26), "Grosssegel" (21).
- "chantier" → "Werft" (98); "régate" → "Regatta"; "équipage" → "Crew"; "barreur" →
  "Steuermann"; "au près" → "am Wind"; "en solitaire" → "einhand".
- Bootsklassen und -namen behalten ihr Geschlecht aus der Szene: "die Surprise" (39) und
  "der Surprise" (36) kommen beide vor; im Zweifel weiblich.
- Boots-, Klassen-, Team-, Club-, Regatta- und Sponsorennamen exakt wie in der Vorlage.
"""

# Skippers' own German (default); the Germany variant is for clients who ask for it.
SWISS_DE = """
Rechtschreibung (Skippers-Hausstil: Schweizer Deutsch)
- Kein ß, immer ss (gross, schliesslich, Grosssegel, ausserdem).
- Anführungszeichen «…» (innen ‹…›).
- Tausender mit Leerzeichen: 24 000 Seemeilen; vierstellige Zahlen ohne: 1950.
  Preise "CHF 1950.–", "CHF 16 800.–".
"""

STYLE_FR = """\
Style maison — Skippers en français (magazine suisse de voile et de yachting)

Voix
- Français de magazine vivant et précis, pour régatiers, plaisanciers et propriétaires de
  yachts, tel qu’un journaliste nautique de Suisse romande l’écrirait : reformuler les
  tournures anglaises, éviter les calques, mais ne rien omettre.
- Garder le registre de la source : comptes rendus de régate vivants, essais techniques,
  fiches techniques brèves et en liste (« Longueur : 12,40 m ; Largeur : 4,10 m »).

Typographie (mesurée sur Skippers)
- Guillemets « … » (905 ; presque jamais “ ” ni ").
- Milliers avec une apostrophe : 24’000 milles, 100’000 € HT (112 ; rarement une espace).
  Virgule décimale : 12,40 m. Prix : « CHF 1’950.- », « 40’000 CHF », « 395’000 € ».
- Tiret demi-cadratin entouré d’espaces « – » (360, jamais le cadratin).

Conventions nautiques (telles que Skippers les écrit)
- Unités : « nœuds » (68), « milles » (75), « pieds » (76 : « un 50 pieds », « des monotypes
  de 41 pieds »), « m », « ch » pour les chevaux (59).
- Vocabulaire maison : « grand-voile » (avec trait d’union), « génois », « foc », « spi »
  (18, jamais « spinnaker »), « gennaker », « code 0 », « multicoque », « monocoque »,
  « chantier » (pour une marque de bateaux), « skipper », « barreur », « équipage »,
  « au près », « au portant », « foiler ».
- Les anglicismes de la voile s’emploient comme dans Skippers (skipper, foil, foiler, match
  race) ; « one-design » → « monotype ».
- Noms de bateaux, de classes, d’équipes, de clubs, de régates et de sponsors inchangés.
"""

STYLE_DE_FROM_EN = (
    STYLE_DE
    + """- From English: "upwind" → "am Wind"; "downwind" → "vor dem Wind" / "raumschots" nach
  Kurs; "tack" → "Wende"; "gybe" → "Halse"; "crew" → "Crew"; "boatyard" / "builder" → "Werft";
  "nautical miles" → "Seemeilen"; "knots" → "Knoten"; "feet" → "Fuss".
"""
)
