---
title: "Schnellstart für Übersetzer (`bookflow-xlate`)"
source_file: 03_i18n_workflow.typ
level: 2
role: leaf
lang: en
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-schnellstart-cl-numbered" class="numbered"><span class="number">13.</span><span class="text">Schnellstart für Übersetzer (`bookflow-xlate`)</span></h2>

^h2-schnellstart-cl-numbered

<p class="first-normal wide typst-dropcap-par">In fünf kurzen Schritten entsteht aus einem deutschen Typst-Dokument eine mehrsprachige Multi-Format-Publikation:</p>

^p-quick-1

- **Schritt 1 – Quelldatei mit Labels anlegen**: Versehe Überschriften und Absätze in `src_de/` mit eindeutigen Labels wie `= Kapitel 1 <h1:kapitel-1>`.

^p-s1-1

- **Schritt 2 – `config.yaml` anlegen**: Definiere `source_dir`, `i18n_source_dir` und die gewünschten Zielsprachen unter `targets`.

^p-s2-1

- **Schritt 3 – Texte extrahieren**: Starte `bookflow-xlate extract config.yaml`, um die `.properties`-Dateien unter `i18n/source/` zu erzeugen.

^p-s3-1

- **Schritt 4 – Im CAT-Tool übersetzen**: Bearbeite die `.properties`-Dateien in OmegaT oder Poedit und speichere die Übersetzungen unter `i18n/target_<lang>/`.

^p-s4-1

- **Schritt 5 – Alle Formate bauen**: Erzeuge mit `bookflow-xlate build config.yaml` (oder kombiniert mit `bookflow-xlate all config.yaml`) alle konfigurierten Zielsprachen und Ausgabeformate.

^p-s5-1
