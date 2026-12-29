#import "/lib/mod.typ": *

== Installation & Systemvoraussetzungen <h1:installation:cl-numbered>

#meta-teaser[Wie Autoren, Übersetzer, Lektoren und Verleger Book-Flow auf Windows, macOS und Linux in wenigen Minuten einrichten.] <teaser:i18n>

#h3-cursive[Pflichtkomponenten] <h2:inst-prereq>

#dropcap-par[Für den lokalen Betrieb von Book-Flow auf Windows, macOS oder Linux werden lediglich zwei Werkzeuge benötigt:] <p:inst-1>

- *Typst CLI (ab v0.12):* Wird zum Kompilieren der Manuskripte in druckfertige PDF-Dokumente benötigt. Stelle sicher, dass der Befehl `typst` im Systempfad (`PATH`) verfügbar ist. <p:inst-list-1>

- *Python (ab 3.11) & Book-Flow:* Installiere das Paket direkt aus dem Projektverzeichnis per `uv tool install .` oder klassisch über `pip install -e .` in einer virtuellen Umgebung. Anschliessend stehen dir die Befehle `bookflow-book`, `bookflow` und `bookflow-shop` systemweit zur Verfügung. <p:inst-list-3>

#h3-cursive[Empfohlene Zusatzwerkzeuge nach Arbeitsweise] <h2:inst-optional>

#dropcap-par[Book-Flow bringt bereits einen eigenen Editor, ein integriertes Übersetzungs-Studio (CAT) sowie einen PDF-Betrachter im Browser mit. Für die Arbeit im *Terminal-Cockpit (TUI)* oder mit externen CAT-Tools empfehlen sich folgende Ergänzungen:] <p:inst-opt-1>

- *Auto-Reload-PDF-Viewer für das Terminal-Cockpit (`Ctrl+P`):* Auf Windows *SumatraPDF* (`-reuse-instance`), auf macOS *Skim* (mit aktivierter Option *Dateiänderungen überprüfen*) und auf Linux *Zathura*, *Okular* oder *Evince*. <p:inst-opt-list-1>

- *Externe CAT-Tools (optional):* Wer lieber ausserhalb des integrierten Web-Studios übersetzt, kann jedes XLIFF-1.2-kompatible Programm wie *OmegaT*, *Poedit* oder *Weblate* über `bookflow-book xliff export` und `import` anbinden. <p:inst-opt-list-2>

#h3-cursive[Tipps für externe Übersetzung mit OmegaT] <h2:omegat-tips>

#dropcap-par[Damit Inline-Formatierungen (`*fett*`, `_kursiv_`), Code-Schnipsel in Backticks sowie interne Typst-Verweise beim Übersetzen in OmegaT nicht versehentlich verändert werden, sollten sie als benutzerdefinierte Tags geschützt werden:] <p:ot-tags-1>

- *Pfade in `omegat.project` setzen:* Anstatt unter Windows durch verschachtelte Datei-Dialoge zu klicken, lassen sich `<source_dir>` und `<target_dir>` bei geschlossenem OmegaT direkt in der Datei `omegat.project` eintragen. <p:ot-paths-1>

- *Geschützte Tags einrichten:* Öffne in OmegaT das Menü *Optionen* -> *Einstellungen* -> *Tag-Verarbeitung* und trage folgenden regulären Ausdruck in das Feld *Regulärer Ausdruck für benutzerdefinierte Tags* ein: <p:ot-tags-2>

#layout-regex-box()

Achte beim Einfügen darauf, dass sich am Anfang und am Ende der Zeile kein versehentliches Leerzeichen befindet, und aktiviere die Checkbox *Übersetzte Tags dürfen anders angeordnet sein*. Lade das Projekt anschliessend mit `F5` neu. <p:ot-tags-3>
