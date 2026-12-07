---
title: "Tipps für die tägliche Arbeit mit OmegaT"
source_file: 03_i18n_workflow.typ
level: 2
role: leaf
lang: de
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-omegat-tips-cl-numbered" class="numbered"><span class="number">14.</span><span class="text">Tipps für die tägliche Arbeit mit OmegaT</span></h2>

^h2-omegat-tips-cl-numbered

<p class="first-normal wide typst-dropcap-par">In der täglichen Arbeit mit wachsenden Buchmanuskripten helfen folgende Hinweise, typische Stolpersteine schnell zu lösen:</p>

^p-ts-1

- **Nachträgliche Korrekturen im Original**: Ändert sich ein Satz im Ausgangstext, genügt ein erneuter Aufruf von `bookflow-xlate extract`. Dank der festen Labels bleiben alle unveränderten Sätze im Translation Memory als exakte Treffer erhalten.

^p-ts-list-1

- **Fehlende Übersetzung erkennen**: Erscheint im Zieldokument der Platzhalter `TRANSLATION_MISSING`, wurde der entsprechende Eintrag im CAT-Tool noch nicht übersetzt oder exportiert.

^p-ts-list-2

- **Pfade in `omegat.project` setzen**: Anstatt unter Windows durch verschachtelte Datei-Dialoge zu klicken, lassen sich `<source_dir>` und `<target_dir>` bei geschlossenem OmegaT direkt in der Datei `omegat.project` eintragen.

^p-ot-paths-1
