#import "/lib/mod.typ": *

== Tree-sitter AST, verschachtelte Fussnoten & integriertes CAT-Studio

Der Parser analysiert Typst-Manuskripte über eine echte Typst-Grammatik (`tree-sitter`) und unterstützt verschachtelte Inline-Aufrufe wie Fussnoten#footnote[Fussnoten werden automatisch als eigene Segmente extrahiert und nach der Übersetzung verlustfrei wieder eingesetzt.] direkt im Fliesstext.

Übersetzer können wahlweise klassisch über XLIFF-1.2-Dateien in externen CAT-Tools arbeiten oder direkt im Browser im integrierten *Übersetzungs-Studio (CAT)* übersetzen – inklusive Live-Treffern aus dem zentralen SQLite- und `RapidFuzz`-Translation-Memory.


== Installation und Übersetzungs-Workflow <h1:installation:cl-numbered>

#meta-teaser[Wie Übersetzer auf Windows, macOS und Linux in wenigen Minuten starten und mit OmegaT oder Poedit arbeiten.] <teaser:i18n>

#h3-cursive[Voraussetzungen und Installation] <h2:inst-prereq>

#dropcap-par[Für den Einsatz von Book-Flow auf Windows, macOS oder Linux werden nur drei Komponenten benötigt:] <p:inst-1>

- *Typst CLI*: Zum Kompilieren der Typst-Quellen in druckfertige PDF-Dokumente (`typst` im Systempfad). <p:inst-list-1>

- *Ein CAT-Tool*: Zum Beispiel das kostenlose Open-Source-Programm OmegaT, Poedit oder Weblate für die eigentliche Übersetzungsarbeit. <p:inst-list-2>

- *Book-Flow (`book-flow`)*: Das plattformübergreifende Python-Paket (ab Python 3.11), installiert per `uv tool install .` oder `pip install .`. <p:inst-list-3>

#h3-cursive[Empfohlene Verzeichnisstruktur] <h2:verzeichnisstruktur>

#dropcap-par[Da die Standard-Typst-Bibliothek (`/lib/mod.typ`) sowie das Master-Stylesheet (`styles.css`) bereits direkt in `book-flow` integriert sind, benötigt ein Buchprojekt nur folgende schlanke Ordnerstruktur:] <p:dir-1>

```
  mein-buch/
  ├── config.yaml
  ├── src_de/
  ├── i18n/
  │   ├── source/
  │   ├── target_en/
  │   └── target_ru/
  └── out/
``` <raw:dir-tree>

Die einzelnen Verzeichnisse erfüllen folgende Aufgaben: <p:dir-2>

- *`config.yaml`*: Zentrale Konfigurationsdatei für Quellpfade, Zielsprachen und Ausgabeformate. <p:dir-list-1>

- *`/lib/` (eingebettet)*: Die gemeinsame Typst-Vorlagenbibliothek wird beim Build automatisch bereitgestellt – ein manuelles Kopieren pro Buchprojekt entfällt. <p:dir-list-2>

- *`src_de/`*: Originaltexte des Buches in der Quellsprache. <p:dir-list-3>

- *`i18n/source/`*: Exportierte `.properties`-Dateien als Eingabe für das CAT-Tool. <p:dir-list-4>

- *`i18n/target_en/` und `i18n/target_ru/`*: Übersetzte `.properties`-Dateien aus dem CAT-Tool. <p:dir-list-5>

- *`out/`*: Fertig gebaute Zielformate (einsprachige und zweisprachige `.pdf`-, `.epub`-, `.html`-Ausgaben, Obsidian-Vaults sowie optional rekonstruierte `.typ`-Dateien). <p:dir-list-6>

#h3-cursive[Schnellstart für Übersetzer (`bookflow-xlate`)] <h2:schnellstart>

#dropcap-par[In fünf kurzen Schritten entsteht aus einem deutschen Typst-Dokument eine mehrsprachige Multi-Format-Publikation:] <p:quick-1>

- *Schritt 1 – Quelldatei mit Labels anlegen*: Versehe Überschriften und Absätze in `src_de/` mit eindeutigen Labels wie `= Kapitel 1 <h1:kapitel-1>`. <p:s1-1>

- *Schritt 2 – `config.yaml` anlegen*: Definiere `source_dir`, `i18n_source_dir` und die gewünschten Zielsprachen unter `targets`. <p:s2-1>

- *Schritt 3 – Texte extrahieren*: Starte `bookflow-xlate extract config.yaml`, um die `.properties`-Dateien unter `i18n/source/` zu erzeugen. <p:s3-1>

- *Schritt 4 – Im CAT-Tool übersetzen*: Bearbeite die `.properties`-Dateien in OmegaT oder Poedit und speichere die Übersetzungen unter `i18n/target_<lang>/`. <p:s4-1>

- *Schritt 5 – Alle Formate bauen*: Erzeuge mit `bookflow-xlate build config.yaml` (oder kombiniert mit `bookflow-xlate all config.yaml`) alle konfigurierten Zielsprachen und Ausgabeformate. <p:s5-1>

#h3-cursive[Tipps für die tägliche Arbeit mit OmegaT] <h2:omegat-tips>

#dropcap-par[In der täglichen Arbeit mit wachsenden Buchmanuskripten helfen folgende Hinweise, typische Stolpersteine schnell zu lösen:] <p:ts-1>

- *Nachträgliche Korrekturen im Original*: Ändert sich ein Satz im Ausgangstext, genügt ein erneuter Aufruf von `bookflow-xlate extract`. Dank der festen Labels bleiben alle unveränderten Sätze im Translation Memory als exakte Treffer erhalten. <p:ts-list-1>

- *Fehlende Übersetzung erkennen*: Erscheint im Zieldokument der Platzhalter `TRANSLATION_MISSING`, wurde der entsprechende Eintrag im CAT-Tool noch nicht übersetzt oder exportiert. <p:ts-list-2>

- *Pfade in `omegat.project` setzen*: Anstatt unter Windows durch verschachtelte Datei-Dialoge zu klicken, lassen sich `<source_dir>` und `<target_dir>` bei geschlossenem OmegaT direkt in der Datei `omegat.project` eintragen. <p:ot-paths-1>

#h3-cursive[Geschützte Tags in OmegaT einrichten] <h2:omegat-tags>

#dropcap-par[Damit Inline-Formatierungen und Code-Schnipsel in Backticks sowie interne Typst-Verweise beim Übersetzen nicht versehentlich verändert werden, sollten sie in OmegaT als benutzerdefinierte Tags geschützt werden.] <p:ot-tags-1>

Öffne dazu in OmegaT das Menü *Optionen* -> *Einstellungen* -> *Tag-Verarbeitung* und trage folgenden regulären Ausdruck in das Feld *Regulärer Ausdruck für benutzerdefinierte Tags* ein: <p:ot-tags-2>

#layout-regex-box()

Achte beim Einfügen darauf, dass sich am Anfang und am Ende der Zeile kein versehentliches Leerzeichen befindet, und aktiviere die Checkbox *Übersetzte Tags dürfen anders angeordnet sein*. Lade das Projekt anschliessend mit `F5` neu. <p:ot-tags-3>

#align-right[Stand: Dezember 2026 — Book-Flow Referenzhandbuch] <right:date>
