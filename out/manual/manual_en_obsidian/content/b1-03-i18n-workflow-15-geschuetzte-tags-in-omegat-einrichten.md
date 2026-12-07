---
title: "Geschützte Tags in OmegaT einrichten"
source_file: 03_i18n_workflow.typ
level: 2
role: leaf
lang: en
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-omegat-tags-cl-numbered" class="numbered"><span class="number">15.</span><span class="text">Geschützte Tags in OmegaT einrichten</span></h2>

^h2-omegat-tags-cl-numbered

<p class="first-normal wide typst-dropcap-par">Damit Inline-Formatierungen und Code-Schnipsel in Backticks sowie interne Typst-Verweise beim Übersetzen nicht versehentlich verändert werden, sollten sie in OmegaT als benutzerdefinierte Tags geschützt werden.</p>

^p-ot-tags-1

Öffne dazu in OmegaT das Menü **Optionen** -> **Einstellungen** -> **Tag-Verarbeitung** und trage folgenden regulären Ausdruck in das Feld **Regulärer Ausdruck für benutzerdefinierte Tags** ein:

^p-ot-tags-2

Achte beim Einfügen darauf, dass sich am Anfang und am Ende der Zeile kein versehentliches Leerzeichen befindet, und aktiviere die Checkbox **Übersetzte Tags dürfen anders angeordnet sein**. Lade das Projekt anschliessend mit `F5` neu.

^p-ot-tags-3

<p class="align-right typst-align-right">Stand: Dezember 2026 — Book-Flow Referenzhandbuch</p>

^right-date
