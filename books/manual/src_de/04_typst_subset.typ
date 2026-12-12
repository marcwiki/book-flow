#import "/lib/mod.typ": *

== Unterstützter Typst-Sprachumfang <h1:typst-subset:cl-numbered>

#meta-teaser[Welche Typst-Konstrukte Book-Flow verlustfrei parst, übersetzt und in alle Zielformate überträgt.] <teaser:subset>

#h3-cursive[Struktur auf oberster Ebene] <h2:subset-top-level>

#dropcap-par[Um eine verlustfreie Rückübersetzung und präzise Konvertierung in alle Zielformate zu garantieren, verarbeitet Book-Flow eine klar definierte Teilmenge der Typst-Syntax. Alle Elemente ausserhalb dieses Textbereichs – etwa Layout-Direktiven – werden unverändert durchgereicht.] <p:subset-1>

#dropcap-par[Der Parser zerlegt jede `.typ`-Datei auf der obersten Dokumentebene in vier Knotentypen:] <p:subset-top-1>

- *Überschriften*: Klassische Typst-Überschriften (`=`, `==`, `===` usw.) mit Pflicht-Label am Zeilenende. <p:subset-top-list-1>

- *Absätze und Aufzählungen*: Durch Leerzeilen getrennte Textblöcke und Listeneinträge mit Pflicht-Label am Ende. <p:subset-top-list-2>

- *Eigene Funktionsaufrufe*: Makros auf oberster Ebene wie `#summary-box(title: "Merksatz:")[Inhalt] <box:1>`. Inhalte in eckigen Klammern sowie benannte Textargumente in doppelten Anführungszeichen werden exportiert; Positionsargumente und Argumente mit führendem Unterstrich (`_arg`) bleiben unangetastet. <p:subset-top-list-3>

- *Layout-Direktiven*: Anweisungen wie `#import`, `#set`, `#show` sowie Makros mit führendem Unterstrich (`#_...`) werden beim Export übersprungen und beim Build exakt an ihrer ursprünglichen Position wieder eingesetzt. <p:subset-top-list-4>

#h3-cursive[Unterstützte Inline-Auszeichnungen] <h2:subset-inline>

#dropcap-par[Innerhalb von Absätzen und Überschriften erkennt der Parser folgende Inline-Elemente und übergibt sie sicher an das CAT-Tool sowie die HTML-/EPUB-/Obsidian-Builder:] <p:subset-inl-1>

- *Fettdruck*: Textauszeichnungen mit Sternchen (`*fett*`), auch verschachtelt mit Links. <p:subset-inl-list-1>

- *Links*: Interne Verweise und Web-Links in der Form `#link(<ziel>)[Linktext]`. <p:subset-inl-list-2>

- *Inline-Code*: In Backticks eingeschlossener Quelltext (`` `...` ``) bleibt geschützt; darin enthaltene spitze Klammern werden nicht als Segment-Labels fehlinterpretiert. <p:subset-inl-list-3>

#h3-cursive[Wichtige Regeln für Autoren] <h2:subset-rules>

#dropcap-par[Damit der AST-Parser jedes Segment sauber trennen kann, gelten beim Schreiben zwei einfache Grundregeln:] <p:subset-rules-1>

- *Flache Dokumentstruktur*: Kapitel oder mehrere Absätze dürfen nicht in äussere Container-Klammern (`[...]`) eingeschlossen werden. Layout-Wechsel erfolgen ausschliesslich über `#show:`-Anweisungen. <p:subset-rules-list-1>

- *Labels am Blockende*: Ein Segment-Label wie `<p:absatz-1>` muss immer ganz am Ende eines Absatzes oder Funktionsaufrufs stehen und darf keine Leerzeichen, Backticks oder weitere spitze Klammern enthalten. <p:subset-rules-list-2>

- *Strukturelle Labels mit führendem Unterstrich (`_`)*: Labels wie `<_outline_toc>` unterdrücken den Export in die `.properties`-Datei und sorgen dafür, dass der Typst-Reconstructor den gesamten Aufruf inklusive unquotierter Typst-Argumente (z. B. `h1-font: font-serif`) unverändert in die Zieldatei durchreicht. Bei Inhaltsverzeichnis-Makros (`#layout-main-toc`, `#layout-sub-toc` usw.) vergibt der Parser ein solches `_outline_`-Label automatisch, falls keines angegeben wird. <p:subset-rules-list-3>



#h3-cursive[Typst für die Übersetzung strukturieren] <h2:best-practices>

#dropcap-par[Damit der Roundtrip zwischen Typst und dem CAT-Tool auch bei grösseren Buchprojekten zuverlässig funktioniert, haben sich einige Grundregeln für das Schreiben der Quelldateien bewährt:] <p:bp-1>

- *Eindeutige Labels nutzen*: Jede Überschrift, jeder Absatz und jede übersetzbare Funktion wird mit einem eindeutigen Label in spitzen Klammern abgeschlossen, beispielsweise `<p:einleitung-1>` oder `<box:merksatz-2>`. Der integrierte Linter prüft vor jedem Lauf, ob alle übersetzbaren Blöcke ein gültiges Label tragen. <p:labels-1>

- *Information Hiding anwenden*: Komplexe Layout-Anweisungen wie `#set par(...)`, `#show ...` oder verschachtelte `#block(...)`-Container gehören nicht direkt in den Fliesstext, sondern als benannte Makros in die zentrale Vorlagenbibliothek (`/lib/mod.typ`). <p:ih-1>

- *Eigene Typst-Funktionen gestalten*: Infoboxen oder Fazit-Blöcke mit Haupttext in eckigen Klammern und benannten String-Argumenten werden automatisch in getrennte Übersetzungssegmente zerlegt. <p:fn-1>

- *Layout-Umschalter per `#show`*: Seitenränder und Layout-Wechsel werden ausschliesslich über `#show:` aktiviert, damit Kapitel nicht in Container-Klammern verschachtelt werden. <p:show-1>

#h3-cursive[Live-Demonstration der Layout-Komponenten] <h2:live-demo>

#dropcap-par[Die folgende Übersicht zeigt das Zusammenspiel von zweispaltigen Zeilen und Dialog-Makros im mehrsprachigen Satz:] <p:demo-1>

#two-column-row(
  label: [*Autor*],
)[Schreibt den deutschen Ausgangstext einmalig mit festen Labels.] <row:demo-1>

#two-column-row(
  label: [*Book-Flow*],
)[Extrahiert alle Segmente verlustfrei in `.properties`-Dateien und baut daraus PDF, EPUB, HTML und Obsidian-Vault.] <row:demo-2>

#v(5mm)

#speaker(big-indent: true)[Autor:] <spk:author>

#dropcap-par[Ich habe gerade im dritten Kapitel einen neuen Absatz eingefügt. Muss ich jetzt alle Übersetzungen neu ordnen?] <p:dlg-1>

#speaker(big-indent: true)[Übersetzer:] <spk:translator>

#dropcap-par[Nein, dank der festen Labels bleiben alle bestehenden Sätze im Translation Memory erhalten.] <p:dlg-2>

#small-note[Hinweis: Alle gezeigten Blöcke stammen direkt aus der eingebetteten Vorlagen-Bibliothek unter `/lib/mod.typ`.] <note:demo>

#summary-box(
  title: "Merksatz:",
)[Stabile Labels und ausgelagerte Makros sorgen dafür, dass Übersetzer im CAT-Tool ausschliesslich reinen Inhalt bearbeiten, während das Buchlayout zentral gesteuert bleibt.] <box:bp-summary>
