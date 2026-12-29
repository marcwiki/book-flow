#import "/lib/mod.typ": *





= The Book and Book Series Object <blk_a05e5609700c>





#dropcap-par[Im Zentrum von Book-Flow steht nicht eine einzelne Datei, sondern das *Buch-Objekt* – oder, wenn mehrere Bände zusammengehören, das *Buch-Serie-Objekt*. Dieses Kapitel zeigt, wie ein solches Objekt aufgebaut ist, wie Urheber ihre Hoheit über Rollen ausüben und wie das Buch seine Kopien synchronisiert und sich selbst in verschiedene Formate verwandelt.] <blk_64ab8897ad4f>





== Book and Book Series: Shared Memory <blk_8b5bae48c61c>





#dropcap-par[A single book consists of its configuration (`config.yaml`), the source code chapters (`src_<language>/`), the images (`images/`), and the translation data (`i18n/`).] <blk_0b9fec731074>





Gehören mehrere Bände zu einer *Buch-Serie* (beispielsweise eine mehrbändige Werkausgabe oder eine Fachbuchreihe), teilen sie sich eine gemeinsame Serien-Kennung (`series_id`). Dadurch profitieren alle Bände von denselben Grundlagen: <blk_146fb12d2a7b>





- *Gemeinsames Translation Memory (TM):* Einmal übersetzte Begriffe, Eigennamen, wiederkehrende Formulierungen und Stilkonventionen stehen automatisch in allen Bänden der Serie als Treffer bereit.
- *Einheitliche Typografie & Makros:* Gestaltungsregeln und Spezialblöcke können serienweit wiederverwendet werden.
- *Konsistente Rollenstruktur:* Die Stamm-Autoren, Übersetzer und Verleger einer Serie lassen sich bändeübergreifend einbinden. <blk_01ec14cf40a0>





== The Roles in the Book and the Originator's Authority <blk_31bc47e8f25c>





Jedes Buch-Objekt führt sein eigenes Rollenverzeichnis. Die oberste Instanz ist dabei der *Urheber (Originator)*: <blk_6ccba883cf98>





1. *Urheber (Originator):* Der geistige Eigentümer des Werkes. Er legt fest, wer als Autor, Übersetzer, Lektor oder Verleger am Buch mitwirken darf – und ob ein Autor das Recht erhält, selbstständig weitere Übersetzer oder einen Verleger zu berufen (*Delegationsrecht*).
2. *Autor (Author):* Verfasst und strukturiert den Originaltext in Typst.
3. *Übersetzer (Translator):* Überträgt freigegebene Kapitel in eine oder mehrere Zielsprachen.
4. *Lektor (Editor):* Prüft Original und Übersetzungen stilistisch und inhaltlich und setzt Segmente auf *freigegeben (approved)*.
5. *Verleger (Publisher):* Verantwortet die Marktreife, Print-on-Demand-Parameter (Format, Papierstärke, Buchrücken) und verknüpft das Buch mit einem oder mehreren *Buchshop*-Objekten. <blk_d4d4d2d8c2a4>





#summary-box(title: "Role Visibility in the Application")[
  Die Berechtigungen sind direkt an das Buch-Objekt gebunden. Öffnet ein Übersetzer das Buch, bleibt die Typst-Bearbeitung des Originals verborgen; öffnet ein Autor ohne Delegationsrecht das Buch, erscheint keine Rollenverwaltung.
] <blk_1170ecd286a6>





== Distributed Copies and Delta Synchronization <blk_8154e25bccb2>





Ein Buch-Objekt existiert nicht zwingend nur an einem einzigen Ort. Ein Autor kann auf seinem Laptop im Zug an Kapitel 4 schreiben, während gleichzeitig eine Übersetzerin im Web-Studio Kapitel 1 ins Englische überträgt und ein Lektor Kapitel 2 prüft. <blk_1d81005cf35c>





To ensure that these distributed copies remain in sync, Book-Flow uses *content-based segment identifiers* and *targeted deltas*: <blk_3fcdf2286554>





- *Stabile Anker:* Jeder Absatz und jeder Satz erhält eine Kennung aus seinem eigenen Textinhalt. Fügt der Autor vorne neue Absätze ein, verrutschen dahinterliegende Übersetzungen nicht.
- *Saubere Trennung der Schreibbereiche:* Autoren verändern den Typst-Quelltext, Übersetzer die Zielsprachen-Segmente. Beim Synchronisieren (`Pull` und `Push`) werden nur die tatsächlichen Änderungen übertragen und zusammengeführt. <blk_c8c06c13b357>





// Screenshot-Platzhalter: Übersicht eines geöffneten Buch-Objekts mit rollenspezifischer Oberfläche

#figure(image("/images/book_role_perspective.png", width: 95%), caption: "Ein Buch-Objekt in der Book-Flow-Applikation: Je nach aktiver Rolle im Buch erscheinen nur die relevanten Werkzeuge.") <blk_72a1e030a6a7>





== Self-Presentation: Five Formats and a Personal Watermark <blk_847ca5b5c552>





Eine zentrale Eigenschaft des Buch-Objekts ist seine Fähigkeit zur *Selbst-Darstellung*. Weder der Buchshop noch ein externes Auslieferungssystem muss wissen, wie aus Typst-Quelltext ein fertiges Buch wird – das Buch erledigt dies selbst: <blk_61a6fdc1d413>





- *Lese-PDF & Druck-PDF (Print-on-Demand):* Hochwertiger Buchsatz inklusive automatischer Seitenzahl-Anpassung und dynamisch berechnetem Buchrücken für den Umschlag.
- *EPUB 3:* Reflowable E-Book mit sauberem Kapitel-Inhaltsverzeichnis für E-Reader.
- *HTML (Einzelseite & Multi-Page):* Sofort publizierbare Web-Ausgabe.
- *Obsidian Vault:* Verlinkte Markdown-Notizen inklusive Zettelkasten-Index für Wissensarbeiter.
- *On-Demand-Wasserzeichen:* Auf Anfrage bettet das Buch Name und Bestellnummer des jeweiligen Käufers unaufdringlich in die ausgelieferten Dateien ein. <blk_eab6a296ef69>
