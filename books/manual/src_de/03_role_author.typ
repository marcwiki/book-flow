#import "/lib/mod.typ": *

= Der Autor: Schreiben im Web-Studio & Offline in der Desktop-App

#dropcap-par[Als Autor möchtest du dich voll auf deinen Text, deine Argumente und deine Dramaturgie konzentrieren – nicht auf Seitenumbrüche, Formatvorlagen oder kryptische Auszeichnungscodes. Wenn du in der *Book-Flow-Applikation* ein Buch- oder Serien-Objekt öffnest und darin die Rolle *Autor* innehast, blendet die Oberfläche automatisch alle fremden Werkzeuge (wie Shop-Preise oder fremde Zielsprachen) aus und zeigt dir genau deinen Schreib-Arbeitsplatz.]

== Ein Studio für Desktop und Terminal

#dropcap-par[Egal ob du am Schreibtisch oder unterwegs im Zug schreibst – du öffnest einfach deine `.book`-Datei mit *Book-Flow Studio* (`bookflow-book gui mein_buch.book`) oder direkt im Terminal (`bookflow-book author mein_buch.book`):]

- *Grafisches Studio (Desktop & Browser):* Bietet dir einen übersichtlichen Split-Screen mit Dateibaum (`+ Neu` für neue Kapitel oder eigene Stylesheets), Typst-Editor mit Syntax-Hervorhebung und sofortiger PDF-Vorschau (`Preview PDF`). Über den Sprachumschalter (`EN | DE | RU`) wechselst du die Oberfläche jederzeit in deine bevorzugte Sprache.

- *Terminal-Cockpit (TUI):* Für konzentriertes, blitzschnelles Schreiben ohne Maus – komplett offline, mit denselben Tastenkürzeln (`Ctrl+S` zum Speichern, `Ctrl+P` für die PDF-Vorschau). Für die PDF-Vorschau wird unter Windows automatisch *SumatraPDF* gestartet, unter MacOS *Skim* und unter Linux *Zathura, Okular, oder Evince*. Dazu müssen die entsprechenden Programme einfach auf dem System installiert sein.

#summary-box(title: "Ein Erlebnis ohne Medienbruch", _type: "info")[
  Beide Oberflächen greifen auf exakt dieselbe `.book`-Datei und dieselbe Typst-Satzmaschine zu. Jede Vorschau, die du als Autor erzeugst, trägt automatisch ein dezentes internes Wasserzeichen mit deiner Kennung (`actor_id`), damit Entwürfe jederzeit eindeutig zuordenbar bleiben.
]

== Der Split-Screen-Arbeitsplatz im Alltag

#dropcap-par[Nach dem Öffnen eines Kapitels teilt sich dein Bildschirm in zwei synchronisierte Hälften:]

1. *Kapitel-Navigation (links):* Zeigt alle `.typ`-Dateien deines Buches (`main.typ`, Vorwort, Kapitel). Ein gelber Punkt markiert ungespeicherte Änderungen.

2. *Typst-Quelltext-Editor (Mitte):* Hebt Überschriften, Auszeichnungen (`*fett*`, `_kursiv_`), Aufzählungen und Makros farblich hervor.

3. *Live-PDF-Vorschau (rechts):* Sobald du CTRL+S drückst, kompiliert das Buch-Objekt im Hintergrund seine Vorschau und mit CTRL-J zeigt es dir exakt die Seite auf der du gerade bist.

#figure(
  image("/images/author_split_screen.png", width: 95%),
  caption: [Der Autoren-Arbeitsplatz: Links der strukturierte Typst-Quelltext, rechts die unmittelbar gesetzte Buchseite.],
)

== Synchronisation der PDF-Vorschau mit dem Editor

#dropcap-par[Bei langen Kapiteln verliert man leicht die Orientierung zwischen Manuskript und dem fertigen Umbruch. Deshalb sind Editor und PDF-Vorschau miteinander verbunden:]

Klicke auf den Button "PDF-Seite" (oder drücke `Ctrl+J`). Die PDF-Vorschau scrollt sofort exakt auf die entsprechende Seite.

== Schreibkomfort: Farben und Schriften anpassen

#dropcap-par[Jeder schreibt anders – und abends braucht das Auge andere Kontraste als am helllichten Tag. Über die Schaltfläche *Aa Darstellung* oben rechts passt du deinen Arbeitsplatz jederzeit live an:]

- *Farbschemata:* Wechsle mit einem Klick zwischen *Hell* (klares Papier), *Sepia* (warme, augenschonende Cremetöne für lange Schreibphasen) und *Dunkel* (kontrastreicher Dark Mode).

- *Schriftarten & Schriftgrössen:* Wähle deine bevorzugte Schreibschrift (z. B. *JetBrains Mono*, *Fira Code* oder System-Monospace) und stelle die Schriftgrösse stufenlos ein.

Deine Einstellungen bleiben automatisch im Browser bzw. in der Desktop-App gespeichert.

#figure(
  image("/images/author_appearance.png", width: 70%),
  caption: [Individuelle Anpassung von Farbschema (Hell, Sepia, Dunkel) und Schriftgrösse über das Darstellungs-Menü.],
)

== Schreiben ohne technische IDs (Label-freies Typst)

#dropcap-par[Damit dein Buch später problemlos übersetzt und in EPUB, HTML oder Obsidian umgewandelt werden kann, brauchst du keine technischen Kennungen einzutippen. Schreibe einfach natürlichen Text:]

- Überschriften beginnen mit `=`, `==` oder `===`.

- Absätze werden durch eine Leerzeile getrennt.

- Fussnoten setzt du direkt an Ort und Stelle mit `#footnote[Dein Fussnotentext]`.

- Hervorgehobene Kästen (wie Tipps oder Zusammenfassungen) fügst du mit `#summary-box(title: "Titel")[Inhalt]` ein.

Beim Speichern (`Ctrl+S`) prüft der eingebaute *Tree-sitter-Linter* dein Manuskript auf Syntaxfehler (etwa vergessene Klammern) und vergibt im Hintergrund unsichtbare, inhaltsbasierte Kennungen für die Übersetzung. So bleibt dein Quelltext sauber und lesbar wie ein Notizbuch#footnote[Falls du doch einmal einen festen Anker für Querverweise innerhalb des Buches benötigst, kannst du jederzeit ein eigenes Label wie `<kapitel:einfuehrung>` an eine Überschrift anfügen.].

== Offline schreiben und Kopien synchronisieren

#dropcap-par[Da deine `.book`-Datei alle Kapitel, Bilder und Layout-Vorlagen in sich trägt, arbeitest du im Flugzeug oder im Schreib-Retreat völlig unabhängig vom Internet:]

- *Speichern (`Ctrl+S`):* Prüft dein Kapitel mit dem eingebauten *Tree-sitter-Linter* auf Syntaxfehler und sichert deinen Stand in der `.book`-Datei.

- *Commit & Sync:* Sobald du wieder verbunden bist, fasst ein Klick auf *Commit & Sync* alle deine Änderungen als kompaktes Delta-Paket zusammen, legt es in die Ausgangswarteschlange (`Outbox`) für deine verbundenen Team-Kopien und holt gleichzeitig neue Übersetzungen oder Lektorats-Änderungen ab.
