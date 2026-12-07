---
title: "Wichtige Regeln für Autoren"
source_file: 02_typst_subset.typ
level: 2
role: leaf
lang: en
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-subset-rules-cl-numbered" class="numbered"><span class="number">8.</span><span class="text">Wichtige Regeln für Autoren</span></h2>

^h2-subset-rules-cl-numbered

<p class="first-normal wide typst-dropcap-par">Damit der AST-Parser jedes Segment sauber trennen kann, gelten beim Schreiben zwei einfache Grundregeln:</p>

^p-subset-rules-1

- **Flache Dokumentstruktur**: Kapitel oder mehrere Absätze dürfen nicht in äussere Container-Klammern (`[...]`) eingeschlossen werden. Layout-Wechsel erfolgen ausschliesslich über `#show:`-Anweisungen.

^p-subset-rules-list-1

- **Labels am Blockende**: Ein Segment-Label wie `<p:absatz-1>` muss immer ganz am Ende eines Absatzes oder Funktionsaufrufs stehen und darf keine Leerzeichen, Backticks oder weitere spitze Klammern enthalten.

^p-subset-rules-list-2
