#import "/lib/mod.typ": *

= Übersetzer & Lektor: Mehrsprachigkeit mit Serien-Gedächtnis

Sobald du in der *Book-Flow-Applikation* ein Buch- oder Serien-Objekt öffnest und darin die Rolle **Übersetzer** (oder **Lektor**) innehast, passt sich dein Arbeitsplatz sofort an: Die Bearbeitung des Typst-Quelltexts bleibt ausgeblendet, und die Oberfläche führt dich direkt in die freigegebenen Kapitel deiner Zielsprache.

== Das gemeinsame Gedächtnis der Buch-Serie (Translation Memory)

In Book-Flow wird kein Satz zweimal übersetzt. Jedes Buch – und über die gemeinsame Serien-Kennung (`series_id`) sogar eine ganze **Buch-Serie** – ist mit einer zentralen Übersetzungsdatenbank verbunden:

- *Exakte Treffer (100 % Match):* Wurde ein Satz oder Fachbegriff bereits an anderer Stelle im Buch oder in einem früheren Band der Serie übersetzt, wird die Übersetzung automatisch übernommen.
- *Ähnliche Formulierungen (Fuzzy Matches):* Während du ein Segment anklickst, durchsucht die eingebaute Ähnlichkeitssuche (*SQLite FTS5 + RapidFuzz*) das gesamte Serien-Gedächtnis und zeigt dir die besten Vergleichstreffer inklusive prozentualer Übereinstimmung an.
- *Verschachtelte Inhalte ohne Tag-Salat:* Fussnoten (`#footnote[...]`) oder hervorgehobene Kästen werden automatisch als eigene, saubere Sub-Segmente herausgelöst und nach der Übersetzung verlustfrei wieder an exakt der richtigen Stelle im Satz eingesetzt.

#summary-box(title: "Schutz vor verrutschten Übersetzungen", _type: "info")[
  Da jedes Segment über seinen eigenen Textinhalt identifiziert wird, bleiben alle bisherigen Übersetzungen erhalten, selbst wenn der Autor vorne neue Absätze einfügt oder Kapitel umstellt.
]

== Zwei Wege zu übersetzen: Browser-CAT oder XLIFF 1.2

Book-Flow zwingt Übersetzern kein einzelnes Werkzeug auf, sondern bietet zwei gleichwertige Arbeitsweisen:

1. *Integriertes CAT-Studio im Browser:*
   Du arbeitest direkt in der Book-Flow-Applikation. Links steht der Originalsatz, rechts dein Eingabefeld, darunter die Fuzzy-Treffer aus dem Translation Memory. Mit `Ctrl+Enter` bestätigst du ein Segment und springst sofort zum nächsten unübersetzten Satz; mit `Alt+1` bis `Alt+5` übernimmst du einen TM-Vorschlag per Tastendruck.
2. *Externes CAT-Werkzeug (z. B. OmegaT) über XLIFF 1.2:*
   Für grosse Buchprojekte mit tausenden Segmenten exportiert Book-Flow standardisierte `.xlf`-Dateien (`bookflow-xlate extract`). Du übersetzt in deiner gewohnten Desktop-Umgebung und spielst die fertigen Dateien per `bookflow-xlate import` nahtlos in das gemeinsame Serien-Gedächtnis zurück.

// Screenshot-Platzhalter: CAT-Editor im Browser mit Fuzzy-Matches und Fortschrittsbalken
#figure(
  image("/images/translator_cat_studio.png", width: 95%),
  caption: [Das integrierte Übersetzungs-Studio: Quellsatz, Zieltext, Fortschrittsanzeige und prozentuale Fuzzy-Treffer aus dem Serien-TM.],
)

== Die Perspektive des Lektors (Prüfen & Freigeben)

Der **Lektor** bildet die Brücke zwischen Autor, Übersetzern und Verleger. Je nach Zuweisung im Buch-Objekt prüft er entweder das Originalmanuskript oder die fertigen Zielsprachen:

- *Status-Führung:* Übersetzte Entwürfe (`draft`) werden nach der stilistischen und fachlichen Prüfung auf *freigegeben (`approved`)* gesetzt.
- *Kollisionsfreies Arbeiten:* Weil Autoren im Originaltext und Übersetzer sowie Lektoren in den Sprach-Segmenten arbeiten, blockieren sich die Rollen gegenseitig nicht – Änderungen fliessen bei jeder Synchronisation sauber zusammen.
