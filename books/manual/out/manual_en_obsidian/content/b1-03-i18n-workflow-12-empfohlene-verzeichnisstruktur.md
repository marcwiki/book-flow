---
title: "Empfohlene Verzeichnisstruktur"
source_file: 03_i18n_workflow.typ
level: 2
role: leaf
lang: en
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-verzeichnisstruktur-cl-numbered" class="numbered"><span class="number">12.</span><span class="text">Empfohlene Verzeichnisstruktur</span></h2>

^h2-verzeichnisstruktur-cl-numbered

<p class="first-normal wide typst-dropcap-par">Da die Standard-Typst-Bibliothek (`/lib/mod.typ`) sowie das Master-Stylesheet (`styles.css`) bereits direkt in `book-flow` integriert sind, benötigt ein Buchprojekt nur folgende schlanke Ordnerstruktur:</p>

^p-dir-1

> [!raw]

^raw-dir-tree

Die einzelnen Verzeichnisse erfüllen folgende Aufgaben:

^p-dir-2

- **`config.yaml`**: Zentrale Konfigurationsdatei für Quellpfade, Zielsprachen und Ausgabeformate.

^p-dir-list-1

- **`/lib/` (eingebettet)**: Die gemeinsame Typst-Vorlagenbibliothek wird beim Build automatisch bereitgestellt – ein manuelles Kopieren pro Buchprojekt entfällt.

^p-dir-list-2

- **`src_de/`**: Originaltexte des Buches in der Quellsprache.

^p-dir-list-3

- **`i18n/source/`**: Exportierte `.properties`-Dateien als Eingabe für das CAT-Tool.

^p-dir-list-4

- **`i18n/target_en/` und `i18n/target_ru/`**: Übersetzte `.properties`-Dateien aus dem CAT-Tool.

^p-dir-list-5

- **`out/`**: Fertig gebaute Zielformate (`.pdf`, `.epub`, `.html`, Obsidian-Vault sowie optional rekonstruierte `.typ`-Dateien).

^p-dir-list-6
