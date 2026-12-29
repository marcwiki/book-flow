#import "/lib/mod.typ": *

= Übersetzer & Lektor: Mehrsprachigkeit mit Serien-Gedächtnis

#dropcap-par[Sobald du in der *Book-Flow-Applikation* ein Buch- oder Serien-Objekt öffnest und darin die Rolle *Übersetzer* (oder *Lektor*) innehast, passt sich dein Arbeitsplatz sofort an: Die Bearbeitung des Typst-Quelltexts bleibt ausgeblendet, und die Oberfläche führt dich direkt in die freigegebenen Kapitel deiner Zielsprache.]

== Das gemeinsame Gedächtnis der Buch-Serie (Translation Memory)

#dropcap-par[In Book-Flow wird kein Satz zweimal übersetzt. Jedes Buch – und über die gemeinsame Serien-Kennung (`series_id`) sogar eine ganze *Buch-Serie* – ist mit einer zentralen Übersetzungsdatenbank verbunden:]

- *Exakte Treffer (100 % Match):* Wurde ein Satz oder Fachbegriff bereits an anderer Stelle im Buch oder in einem früheren Band der Serie übersetzt, wird die Übersetzung automatisch übernommen.

- *Ähnliche Formulierungen (Fuzzy Matches):* Während du ein Segment anklickst, durchsucht die eingebaute Ähnlichkeitssuche (*SQLite FTS5 + RapidFuzz*) das gesamte Serien-Gedächtnis und zeigt dir die besten Vergleichstreffer inklusive prozentualer Übereinstimmung an.

- *Verschachtelte Inhalte ohne Tag-Salat:* Fussnoten (`#footnote[...]`) oder hervorgehobene Kästen werden automatisch als eigene, saubere Sub-Segmente herausgelöst und nach der Übersetzung verlustfrei wieder an exakt der richtigen Stelle im Satz eingesetzt.

#summary-box(title: "Schutz vor verrutschten Übersetzungen", _type: "info")[
  Da jedes Segment über seinen eigenen Textinhalt identifiziert wird, bleiben alle bisherigen Übersetzungen erhalten, selbst wenn der Autor vorne neue Absätze einfügt oder Kapitel umstellt.
]

== Startklar in Sekunden: Einladung & First-Run-Assistent

#dropcap-par[Wenn dich ein Urheber oder Verleger zur Übersetzung einlädt, erhältst du per E-Mail eine persönliche `.book`-Kopie, die bereits auf deinen Namen, deine E-Mail-Adresse und deine Zielsprache zugeschnitten ist:]

1. *Öffnen:* Starte `bookflow-book gui mein_buch_fuer_uebersetzer.book` (oder `bookflow-book translator ...`).

2. *Einmalige Sync-Einrichtung:* Beim allerersten Öffnen fragt ein kurzer Assistent nach dem gemeinsamen Sync-Ordner oder der Server-Adresse der einladenden Person. Danach ist deine Kopie dauerhaft verbunden.

3. *Satz für Satz übersetzen:* Im Reiter *Translator Studio (CAT)* wählst du das Kapitel, übersetzt Segment für Segment mit Unterstützung durch dein lokales Translation Memory (`Ctrl+S` zum Speichern) und sendest deine fertige Arbeit per *Commit & Sync* zurück.

== Zwei Wege zu übersetzen: Integriertes CAT-Studio oder externes XLIFF-Tool

#dropcap-par[Book-Flow zwingt Übersetzern kein einzelnes Werkzeug auf, sondern unterstützt zwei gleichwertige Arbeitsweisen:]

1. *Integriertes CAT-Studio (GUI & Terminal):*
   Du arbeitest direkt in Book-Flow. Oben steht der Originalsatz, darunter dein Eingabefeld und die prozentualen Fuzzy-Treffer aus dem Translation Memory zur Übernahme per Klick. Jede Speicherung aktualisiert sofort die eingebettete zweisprachige XLIFF-Datei (`i18n/target_<sprache>/`) in deiner `.book`-Kopie.
   
2. *Externes CAT-Werkzeug (z. B. OmegaT) über XLIFF 1.2:*
   Da Book-Flow intern direkt standardisierte `.xlf`-Dateien im `.book`-Archiv führt, kannst du diese bei grossen Projekten auch in deinem gewohnten CAT-Programm bearbeiten und anschliessend per *Commit & Sync* zurückspielen.

- *XLIFF-1.2-Dateien für OmegaT aus dem `.book`-Paket exportieren*: 

`bookflow-book xliff export manual.book --target-lang en --out ./omegat_en/`

- *Übersetzte XLIFF-Dateien wieder ins `.book`-Paket zurückspielen*: 

`bookflow-book xliff import manual.book ./omegat_en/ --target-lang en`

Wenn sich im Original etwas geändert hat, genügt es, die XLIFF-1.2-Dateien nochmals zu exportieren, die neuen oder geänderten Inhalte zu übersetzen, und dann die übersetzten XLIFF-Dateien wieder zurückzuspielen.



== Die Perspektive des Lektors (Prüfen & Freigeben)

#dropcap-par[Der *Lektor* bildet die Brücke zwischen Autor, Übersetzern und Verleger. Je nach Zuweisung im Buch-Objekt prüft er entweder das Originalmanuskript oder die fertigen Zielsprachen:]

- *Korrekturhinweise abhaken:* Lektoren hinterlassen ihre Änderungsvorschläge direkt am Absatz oder Übersetzungssegment. Nach der Einarbeitung durch Autor oder Übersetzer wird der Hinweis als erledigt markiert (und lässt sich bei Bedarf jederzeit wieder öffnen).

- *Kollisionsfreies Arbeiten:* Weil Autoren im Originaltext und Übersetzer sowie Lektoren in den Sprach-Segmenten arbeiten, blockieren sich die Rollen gegenseitig nicht – Änderungen fliessen bei jeder Synchronisation sauber zusammen.
