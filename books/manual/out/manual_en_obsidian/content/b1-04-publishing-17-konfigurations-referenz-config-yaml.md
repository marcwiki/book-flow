---
title: "Konfigurations-Referenz (`config.yaml`)"
source_file: 04_publishing.typ
level: 2
role: leaf
lang: en
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-konfiguration-cl-numbered" class="numbered"><span class="number">17.</span><span class="text">Konfigurations-Referenz (`config.yaml`)</span></h2>

^h2-konfiguration-cl-numbered

<p class="first-normal wide typst-dropcap-par">Das gesamte Verhalten der Export- und Build-Pipeline wird über eine zentrale YAML-Datei gesteuert, die direkt an `bookflow-xlate` oder `bookflow-publish` übergeben wird.</p>

^p-cfg-1

- **`project.source_dir`**: Pfad zum Verzeichnis mit den Typst-Quelldateien in der Originalsprache.

^p-cfg-proj-list-1

- **`project.i18n_source_dir`**: Zielordner, in den die generierten `.properties`-Dateien für das CAT-Tool geschrieben werden.

^p-cfg-proj-list-2

- **`project.stylesheet`** (optional): Pfad zu einer eigenen CSS-Datei, falls das eingebettete Standard-Stylesheet (`styles.css`) überschrieben werden soll.

^p-cfg-proj-list-3

- **`targets`**: Liste aller Zielsprachen (`lang`), der zugehörigen Übersetzungsordner (`i18n_target_dir`) sowie der gewünschten Ausgabeziele unter `outputs` (`pdf`, `epub`, `html`, `obsidian`, `typst`).

^p-cfg-tgt-1

- **Unterstrich-Konvention (`_`)**: Layout-Makros und technische String-Argumente mit führendem Unterstrich (z. B. `_key: "book-title"`) werden beim Übersetzungsexport automatisch übersprungen.

^p-cfg-hide-1
