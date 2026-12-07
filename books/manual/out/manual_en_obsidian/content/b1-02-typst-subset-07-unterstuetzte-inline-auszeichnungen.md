---
title: "Unterstützte Inline-Auszeichnungen"
source_file: 02_typst_subset.typ
level: 2
role: leaf
lang: en
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-subset-inline-cl-numbered" class="numbered"><span class="number">7.</span><span class="text">Unterstützte Inline-Auszeichnungen</span></h2>

^h2-subset-inline-cl-numbered

<p class="first-normal wide typst-dropcap-par">Innerhalb von Absätzen und Überschriften erkennt der Parser folgende Inline-Elemente und übergibt sie sicher an das CAT-Tool sowie die HTML-/EPUB-/Obsidian-Builder:</p>

^p-subset-inl-1

- **Fettdruck**: Textauszeichnungen mit Sternchen (`**fett**`), auch verschachtelt mit Links.

^p-subset-inl-list-1

- **Links**: Interne Verweise und Web-Links in der Form `[[#^ziel|Linktext]]`.

^p-subset-inl-list-2

- **Inline-Code**: In Backticks eingeschlossener Quelltext (`` `...` ``) bleibt geschützt; darin enthaltene spitze Klammern werden nicht als Segment-Labels fehlinterpretiert.

^p-subset-inl-list-3
