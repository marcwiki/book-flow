---
title: "Struktur auf oberster Ebene"
source_file: 02_typst_subset.typ
level: 2
role: leaf
lang: en
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-subset-top-level-cl-numbered" class="numbered"><span class="number">6.</span><span class="text">Struktur auf oberster Ebene</span></h2>

^h2-subset-top-level-cl-numbered

<p class="first-normal wide typst-dropcap-par">Um eine verlustfreie Rückübersetzung und präzise Konvertierung in alle Zielformate zu garantieren, verarbeitet Book-Flow eine klar definierte Teilmenge der Typst-Syntax. Alle Elemente ausserhalb dieses Textbereichs – etwa Layout-Direktiven – werden unverändert durchgereicht.</p>

^p-subset-1

<p class="first-normal wide typst-dropcap-par">Der Parser zerlegt jede `.typ`-Datei auf der obersten Dokumentebene in vier Knotentypen:</p>

^p-subset-top-1

- **Überschriften**: Klassische Typst-Überschriften (`=`, `==`, `===` usw.) mit Pflicht-Label am Zeilenende.

^p-subset-top-list-1

- **Absätze und Aufzählungen**: Durch Leerzeilen getrennte Textblöcke und Listeneinträge mit Pflicht-Label am Ende.

^p-subset-top-list-2

- **Eigene Funktionsaufrufe**: Makros auf oberster Ebene wie `#summary-box(title: "Merksatz:")[Inhalt] <box:1>`. Inhalte in eckigen Klammern sowie benannte Textargumente in doppelten Anführungszeichen werden exportiert; Positionsargumente und Argumente mit führendem Unterstrich (`_arg`) bleiben unangetastet.

^p-subset-top-list-3

- **Layout-Direktiven**: Anweisungen wie `#import`, `#set`, `#show` sowie Makros mit führendem Unterstrich (`#_...`) werden beim Export übersprungen und beim Build exakt an ihrer ursprünglichen Position wieder eingesetzt.

^p-subset-top-list-4
