#import "/lib/mod.typ": *





== Installation & System Requirements <h1:installation:cl-numbered>





#meta-teaser[How authors, translators, editors, and publishers can set up Book-Flow on Windows, macOS, and Linux in just a few minutes.] <teaser:i18n>





#h3-cursive[Required Components] <h2:inst-prereq>





#dropcap-par[To run Book-Flow locally on Windows, macOS, or Linux, you only need two tools:] <p:inst-1>





- *Typst CLI (ab v0.12):* Wird zum Kompilieren der Manuskripte in druckfertige PDF-Dokumente benötigt. Stelle sicher, dass der Befehl `typst` im Systempfad (`PATH`) verfügbar ist. <p:inst-list-1>





- *Python (ab 3.11) & Book-Flow:* Installiere das Paket direkt aus dem Projektverzeichnis per `uv tool install .` oder klassisch über `pip install -e .` in einer virtuellen Umgebung. Anschliessend stehen dir die Befehle `bookflow-book`, `bookflow` und `bookflow-shop` systemweit zur Verfügung. <p:inst-list-3>





#h3-cursive[Recommended Additional Tools by Work Method] <h2:inst-optional>





#dropcap-par[Book-Flow bringt bereits einen eigenen Editor, ein integriertes Übersetzungs-Studio (CAT) sowie einen PDF-Betrachter im Browser mit. Für die Arbeit im *Terminal-Cockpit (TUI)* oder mit externen CAT-Tools empfehlen sich folgende Ergänzungen:] <p:inst-opt-1>





- *Auto-Reload PDF Viewer for the Terminal Cockpit (`Ctrl+P`):* On Windows, *SumatraPDF* (`-reuse-instance`); on macOS, *Skim* (with the *Check for file changes* option enabled); and on Linux, *Zathura*, *Okular*, or *Evince*. <p:inst-opt-list-1>





- *External CAT tools (optional):* If you prefer to translate outside of the integrated Web Studio, you can integrate any XLIFF 1.2-compatible program—such as *OmegaT*, *Poedit*, or *Weblate*—using `bookflow-book xliff export` and `import`. <p:inst-opt-list-2>





#h3-cursive[Tips for External Translation with OmegaT] <h2:omegat-tips>





#dropcap-par[To ensure that inline formatting (`*bold*`, `_italic_`), code snippets in backticks, and internal Typst references are not accidentally altered during translation in OmegaT, they should be protected as user-defined tags:] <p:ot-tags-1>





- *Set paths in `omegat.project`:* Instead of clicking through nested file dialogs in Windows, you can enter `<source_dir>` and `<target_dir>` directly in the `omegat.project` file while OmegaT is closed. <p:ot-paths-1>





- *Set up protected tags:* In OmegaT, open the *Options* menu -> *Settings* -> *Tag Processing* and enter the following regular expression in the *Regular expression for custom tags* field: <p:ot-tags-2>





#layout-regex-box()





Achte beim Einfügen darauf, dass sich am Anfang und am Ende der Zeile kein versehentliches Leerzeichen befindet, und aktiviere die Checkbox *Übersetzte Tags dürfen anders angeordnet sein*. Lade das Projekt anschliessend mit `F5` neu. <p:ot-tags-3>
