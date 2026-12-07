---
title: "Typst für die Übersetzung strukturieren"
source_file: 02_typst_subset.typ
level: 2
role: leaf
lang: de
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-best-practices-cl-numbered" class="numbered"><span class="number">9.</span><span class="text">Typst für die Übersetzung strukturieren</span></h2>

^h2-best-practices-cl-numbered

<p class="first-normal wide typst-dropcap-par">Damit der Roundtrip zwischen Typst und dem CAT-Tool auch bei grösseren Buchprojekten zuverlässig funktioniert, haben sich einige Grundregeln für das Schreiben der Quelldateien bewährt:</p>

^p-bp-1

- **Eindeutige Labels nutzen**: Jede Überschrift, jeder Absatz und jede übersetzbare Funktion wird mit einem eindeutigen Label in spitzen Klammern abgeschlossen, beispielsweise `<p:einleitung-1>` oder `<box:merksatz-2>`. Der integrierte Linter prüft vor jedem Lauf, ob alle übersetzbaren Blöcke ein gültiges Label tragen.

^p-labels-1

- **Information Hiding anwenden**: Komplexe Layout-Anweisungen wie `#set par(...)`, `#show ...` oder verschachtelte `#block(...)`-Container gehören nicht direkt in den Fliesstext, sondern als benannte Makros in die zentrale Vorlagenbibliothek (`/lib/mod.typ`).

^p-ih-1

- **Eigene Typst-Funktionen gestalten**: Infoboxen oder Fazit-Blöcke mit Haupttext in eckigen Klammern und benannten String-Argumenten werden automatisch in getrennte Übersetzungssegmente zerlegt.

^p-fn-1

- **Layout-Umschalter per `#show`**: Seitenränder und Layout-Wechsel werden ausschliesslich über `#show:` aktiviert, damit Kapitel nicht in Container-Klammern verschachtelt werden.

^p-show-1
