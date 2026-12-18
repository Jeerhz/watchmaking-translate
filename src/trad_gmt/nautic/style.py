"""House style for nautism (Skippers): German and French measured on the magazine's own editions.

Counts in brackets are occurrences in Skippers issues 92–101 (8,085 aligned French–German
sentence pairs). Skippers' German is standard German, not Swiss German, with a few expressions
usual in Switzerland ("eindrücklich", "lancieren", "an der Regatta"), printed in Swiss-style
spelling: 14 ß against 5,063 "ss" words, «…» quotes (936, one „…“), thousands with a space
("24 000 Seemeilen", 38) and prices "CHF 1950.–". The desk has no Swiss / Germany option for
nautism: ``SKIPPERS_DE`` is its only German. Its French
uses « … » (905), thousands with an apostrophe ("24’000 milles", 112), a decimal comma and
"CHF 1’950.-". Skippers has no English edition: the English guide is GMT's English house style
with standard yachting usage, not measured.

The German rules on apostrophes, boat names, numbers, units, inclusive forms, placings, Jacht,
Genfersee and the gender of boats and events were added in December 2026, after comparing the
desk's drafts with Skippers' German on issues 99–100 (``trad_gmt.nautic.review``); their counts
are on issues 92–100. A second review of the full systems (draft + editor) added the voice rules
on French imagery and the historic present, "Romandie" and the IMOCA (feminine, boat and class).
A German review of the deployed desk on issue 101 (December 2026) limited the inclusive forms
to what Skippers prints (groups, not roles or pronouns), moved "Velo" to Skippers' own words and
added temperatures and telephone numbers; judging the editor's edits on DeepL drafts then showed
it inserting pair forms and making named multihulls masculine ("des Allegra"). A last round
judged both systems MQM-style and added appositions, pronoun reference, evaluative additions and
"Mehrrümpfer" / "Einrümpfer" (counted with skippers.ch), and the editor's checks of Claude's own
drafts (DeepL off) added "corps mort" / "Mooring" and "édition" → "Ausgabe". The first
translator's ratings (20 passages, December 2026) added no strengthening or
weakening, repeated words, quotations inside a clause, awards ("gekürt"), the gender of English
names with a German head noun ("die SailGP Championship"), "Class40" and watch straps; where they
went against what Skippers prints ("Südpolarmeer", "Luvboje", semicolons) Skippers was kept.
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
- Deutschen Journalismus schreiben, kein übersetztes Französisch: lange französische Sätze
  teilen; französische Bilder und Floskeln so wiedergeben, wie ein deutschsprachiger Journalist
  es sagen würde ("un capital solide pour la suite" → "ein starkes Fundament für die Zukunft",
  nicht "ein solides Kapital"; "au-delà du résultat brut" → "wichtiger als das Ergebnis
  selbst", nicht "über das nackte Ergebnis hinaus"). Jede Information bleibt erhalten.
- Grammatik, an der Übersetzungen oft scheitern: die Apposition steht im Fall ihres
  Bezugsworts ("nach Dominica, einer blühenden Insel"; "gründete das Gitana Team, einen
  Rennstall"; "Nicht zu vergessen seine Regatta, den Multihull Cup"). Ein Pronomen nur, wenn
  sein Bezug eindeutig ist: nach einem Satz über eine andere Person den Namen wiederholen.
- Nichts hinzufügen, was die Vorlage nicht sagt, und nichts verstärken oder abschwächen: keine
  Wertung ("édition fondatrice" → "erste Ausgabe", nicht "wegweisende Premiere"), keine
  Verstärker ("haute lisibilité" → "gut ablesbar", nicht "besonders gut ablesbar"; "un vrai
  changement d’échelle" → "eine neue Grössenordnung", nicht "eine ganz neue Dimension"), kein
  ausgemaltes Bild ("depuis son plus jeune âge" → "von klein auf", nicht "schon als kleiner
  Junge"), kein Weichmacher, wo die Vorlage etwas behauptet ("véritable Coupe du monde de
  football de la voile" → "eine regelrechte Fussball-WM des Segelsports", nicht "quasi die
  Fussball-WM").
- Dasselbe Wort oder dieselbe Präposition nicht kurz hintereinander wiederholen ("strebt bis
  zum Ende des Jahrzehnts bis zu 20 Teams an" → "will bis Ende des Jahrzehnts auf bis zu 20
  Teams wachsen"; "lauert auf Platz 5 auf einen Podestplatz" → "lauert als Fünfter auf einen
  Podestplatz").
- Ein Zitat, das die Vorlage in einen Nebensatz einbaut ("Elle raconte qu’avant «il fallait
  sans cesse écoper»"), entweder in indirekter Rede wiedergeben ("Früher, erzählt sie, habe man
  ständig Wasser schöpfen müssen") oder als ganzen Satz zitieren ("Sie erzählt: «Früher musste
  man ständig Wasser schöpfen.»"); ein Anführungszeichen nie mitten in einem Satz öffnen.
- Französisches historisches Präsens (Rückblicke, Porträts, Chroniken) im Präteritum
  erzählen, wie Skippers: "Alex Schneiter devient ingénieur" → "Alex Schneiter wurde
  Ingenieur"; "Tudor Team Alinghi décide de repartir de zéro" → "entschied sich, von null
  anzufangen". Zitate und Gegenwärtiges bleiben im Präsens.

Typografie
- Gedankenstrich mit Leerzeichen " – " (305, kein Geviertstrich). Dezimalkomma (12,40 m).
- Typografischer Apostroph ’ (297, gerade ' nur 6): America’s Cup, Bol d’Or, Europ’sails.
- Boots- und Jachtnamen ohne Anführungszeichen (0 von 107): "die Raven", "Wild Lady von Michael
  Palm", nicht «Raven». Auch Magazin- und Klassennamen nicht in «».
- Zahlen: eins bis zwölf im Fliesstext ausgeschrieben, ab 13 in Ziffern ("20 Jahre später",
  "40 Teams", "15 Jahre zuvor": 596 gegen 79); mit Einheit immer Ziffern ("8 Knoten").
  Ordnungszahlen in Ziffern: "die 50. Saison", "der 38. America’s Cup".
- Einheiten im Fliesstext ausgeschrieben: "Meter" (129, "m" 12), "Quadratmeter" (49, "m²" 7),
  "Tonnen" (32, "t" 2), "Kilo" (11, "kg" 3), "Euro" (17, "€" 1): "3,3 Tonnen bei
  72 Quadratmetern Segelfläche". Abkürzungen nur in Datenkästen.

Nautische Konventionen (wie Skippers sie schreibt)
- Einheiten: "Knoten" ausgeschrieben (151, selten "kn"), "Seemeilen" (75), "Fuss" (72):
  "ein 50-Fuss-Katamaran"; "Meter" im Fliesstext meist ausgeschrieben (99 gegen 23 "m"),
  in Datenangaben "m"; Leistung in "PS" (23).
- Skippers verwendet die im Schweizer Segelsport üblichen Lehnwörter: "Crew" (98, kaum
  "Mannschaft"), "Skipper" (88), "Foiler" (29), "Foil" (67 von 71 Sätzen mit "foil", nie
  "Foilingschwert"), "Spi" (13 von 17 Sätzen mit "spi"), "Gennaker", "Code 0", "Genua" (26),
  "Grosssegel" (21), "One-Design" (10).
- "multicoque": meist der genaue Typ, "Katamaran" (16) oder "Trimaran" (6), sonst
  "Mehrrümpfer" (208 mit skippers.ch, "Mehrrumpfboot" 69, "Multihull" 97). "monocoque" →
  "Einrümpfer" (176, "Einrumpfboot" 80).
- "Jacht" vor "Yacht" (159 gegen 99): "Segeljacht", "Superjacht", "Luxusjacht"; Namen wie
  "European Yacht of the Year" oder "Yacht Club" bleiben.
- Personengruppen geschlechtergerecht, wie Skippers schreibt: "Seglerinnen und Segler" (75,
  "die Segler" 14), "Leserinnen und Leser", "Teilnehmende" (57, "Teilnehmer" 21),
  "Regattasegelnde" (24 "-segelnde"); Einzelpersonen nach ihrem Geschlecht ("die Skipperin",
  "die Seglerin"). Nur dort, wo der Text eine Gruppe von Menschen nennt, und sparsam: Rollen
  und Funktionen im Plural bleiben wie bei Skippers ("sieben Skipper" 18, "Skipperinnen und
  Skipper" 6; "die Eigner", "die Steuerleute"), keine Doppelformen bei Pronomen und
  unbestimmten Wörtern ("jede und jeder", "sie oder er": 0 bei Skippers), höchstens eine
  Paarform pro Satz. Eine fehlende Paarform ist kein Fehler: im Lektorat nicht nachträglich
  einfügen, schon gar nicht in eine Aufzählung mit anderen Personenbezeichnungen ("Eigner und
  Segler" bleibt).
- Platzierungen mit "Platz" (97, "Rang" 30): "auf Platz 6", "den 4. Platz".
- "le Léman" / "lac Léman" → "Genfersee" (66); Veranstaltungsnamen behalten "Léman":
  "Bol d’Or du Léman", "5 Jours du Léman", "Translémanique en Solitaire".
- "Suisse romande" → meist "Romandie" (10, "Westschweiz" 6).
- "chantier" → "Werft" (98); "régate" → "Regatta"; "équipage" → "Crew"; "barreur" →
  "Steuermann"; "au près" → "am Wind"; "en solitaire" → "einhand".
- "corps mort" (fest verankerte Boje zum Festmachen) → "Mooringboje" oder "Boje" (Skippers:
  "Boje" 7, "Mooring…" 4); Skippers schreibt auch "Ankerboje" (10), das sonst die Boje über
  einem Anker meint, daher nicht erste Wahl. "Mooring" immer mit oo (157, "Muring" 0).
- "édition" einer Regatta oder Veranstaltung → meist "Ausgabe" (69, "Austragung" 17, "Auflage"
  12): "die 38. Ausgabe des America’s Cup".
- Geschlecht der Boote wie in der Szene: Katamarane und Trimarane männlich wie "der
  Katamaran" ("dem Lagoon", "des Outremer", "dem D35", "der GC32", "der Lagoon Eighty 2"),
  Einrumpfjachten weiblich wie "die Jacht" ("die Swan 80", "die Dufour", "die Wauquiez 55");
  "die Surprise" (39) neben "der Surprise" (36), im Zweifel weiblich. Auch die IMOCA ist
  weiblich, als Boot und als Klasse: "auf einer IMOCA", "die IMOCA Mirabaud", "die
  IMOCA-Klasse", "in der IMOCA-Klasse". Der Name eines einzelnen Bootes ist meist weiblich,
  auch bei Mehrrumpfbooten ("die Gitana" 17, "den Gitana" 0; "die Spindrift" 10, "den" 0;
  "der Heimathafen der Allegra"); männlich bleibt der Typ ("der Katamaran", "dem Lagoon"). Im
  Lektorat das Geschlecht eines Bootsnamens nicht ändern, den der Text durchgehend gleich
  behandelt.
- Regatten und Serien: "die Bol d’Or" ("an der Bol d’Or", nie "am Bol d’Or"), "der SailGP"
  ("im SailGP" 22, nie "die SailGP"), "der America’s Cup", "die Jules Verne Trophy". Ein
  englischer Name mit deutschem Grundwort hat dessen Geschlecht: "die Rolex SailGP
  Championship" (die Meisterschaft, auch wenn es "der SailGP" heisst), "die Series", "das
  Golden Globe Race".
- Auszeichnungen: "désigné … de l’année" / "of the Year" → "zum … gekürt" (45) oder "als …
  ausgezeichnet", nicht "gewählt".
- "Class40" zusammengeschrieben (92, "Class 40" 64), auch wenn die Vorlage "Class 40" schreibt.
- Uhren (Anzeigen in Skippers): "montée sur bracelet Oyster" → "an einem Oyster-Armband" oder
  "mit Oyster-Armband", nie "sitzt an einem Armband".
- Boots-, Klassen-, Team-, Club-, Regatta- und Sponsorennamen exakt wie in der Vorlage.
"""

# Skippers' German, the only German of the nautism desk (no Swiss / Germany option): its
# translators write standard German, with a few expressions usual in Switzerland, in the
# magazine's Swiss-style spelling.
SKIPPERS_DE = """
Sprache (Skippers-Deutsch, gemessen an den deutschen Ausgaben)
- Standarddeutsch, kein Schweizerdeutsch: "Finale" (35, "der Final" 3), "innerhalb" (16, nie
  "innert"), "Veranstaltung" (31) neben "Anlass" (19), "Platz" (110) vor "Rang" (36),
  "Millionen" ausgeschrieben (18, nie "Mio."). Keine Helvetismen wie "parkieren", "innert",
  "allfällig", "Natel", "zügeln".
- Einige in der Schweiz übliche Ausdrücke gehören trotzdem zu Skippers: "eindrücklich" (23,
  "beeindruckend" 15), "lancieren" (29), "an der" bei Veranstaltungen ("an der Bol d’Or", "an
  der Regatta": 25, "bei der" 1), "Occasion" für Gebrauchtboote (5), "Velo" (10, "Fahrrad"
  0), Preise in Franken.

Rechtschreibung (wie Skippers druckt)
- Kein ß, immer ss (gross 576, groß 4; schliesslich, Grosssegel, ausserdem).
- Anführungszeichen «…» (936, „…“ 1; innen ‹…›).
- Tausender mit Leerzeichen: 24 000 Seemeilen; vierstellige Zahlen ohne: 1950. Dezimalkomma.
  Preise "CHF 1950.–", "CHF 16 800.–".
- Temperaturen wie in der Vorlage, "26 Grad" (11) oder "26 °C" (3): beides ist Skippers.
- Schweizer Telefonnummern in Zweiergruppen: "078 615 04 98", "+41 22 123 45 67".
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
