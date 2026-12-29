#import "/lib/mod.typ": *





= Part II: Technical Reference & Server Operations <sec_tech_reference>





#dropcap-par[The following chapters are intended for system administrators, typesetters, and developers who run Book-Flow on their own server, design their own Typst layouts, or want to automate the command-line tools. <p_tech_ref_intro>] <blk_649c6cdef70d>





== Setting up a `.book` archive & `config.yaml` <blk_2fef9abd682a>





#dropcap-par[A `.book` file is a standards-compliant ZIP archive that bundles manuscripts, templates, images, translations, editorial comments, and governance metadata into a single portable file:] <blk_e7b5effb41bf>





- `manifest.json`: Book ID, version, timestamp, file checksums (`SHA-256`), and subscribed peer nodes for decentralized delta synchronization. <blk_de9760c721e2>





- `config.yaml`: Central book and store configuration (book titles, source language, target languages, price in rappen/cents, currency, print-on-demand dimensions, and SRX segmentation rules). <blk_0bb6280e302f>





- `typst/src_<lang>/`: The chapter source files, including `main.typ`, in the source language. <blk_7ca776ad3b3d>





- `typst/lib/`: Shared Typst macro library (`/lib/mod.typ`) and CSS stylesheets for EPUB/HTML. <blk_776843a527e3>





- `typst/images/`: All embedded images and cover graphics. <blk_642e9c8e9303>





- `i18n/target_<lang>/`: Standardized XLIFF 1.2 files (`*.xlf`) for each chapter and target language, including approval status (`translated` / `approved`). <blk_c0a7b3ce4c6b>





- `review/comments.json`: Standardized proofreading comments for the original text and translations. <blk_33bad6ff135f>





- `governance/team.json` & `governance/revoked.json`: Role and language permissions for all participants, as well as a list of revoked permissions for members who have left. <blk_cd9d4dacc17f>





#h3-cursive[Packing and Unpacking (`pack` & `unpack`)] <blk_476dc7c97f41>





Two options are available for integration into existing Git repositories or build pipelines: <blk_6dd0483c936d>





- *Buchordner in ein `.book`-Paket packen:* `bookflow-book pack books/manual --out out/manual.book` <blk_7b1b7082c118>





- *Unpack the `.book` package back into a project folder (only `originator` & `publisher`):* `bookflow-book unpack out/manual.book --out books/manual` <blk_cdcfa8f1f973>





#summary-box(title: "Note on Access Control:")[Der Befehl `unpack` prüft vor dem Entpacken die Rolle des ausführenden Akteurs in `governance/team.json`. In einer künftigen Ausbaustufe (`v2.1`) wird dieser Schutz durch Empfänger-Verschlüsselung zusätzlich auf Dateisystemebene abgesichert.] <blk_2d460d0c2ebd>





== Supporting files in the working folder: `.queue` and a cross-book TM <blk_7f0e2bec0ac1>





#dropcap-par[In addition to the actual `.book` file, Book-Flow creates two accompanying artifacts in the working directory as needed, which facilitate the decentralized exchange and reuse of translations:] <blk_f9456eabeb73>





- *Outbox- & Sync-Warteschlange (`<buch>.queue/`):* Sobald ein Teammitglied Änderungen per *Commit & Sync* freigibt, erzeugt `LivingBook` kompakte Delta-Pakete (`delta_<id>.zip`) und legt sie in einer eigenen Warteschlange pro Empfänger-Node ab. Ist ein Peer gerade offline, bleiben die Deltas lokal in `<buch>.queue/` gepuffert und werden beim nächsten Verbindungsaufbau automatisch zugestellt und danach bereinigt. <blk_c7238a6c15fc>





- *Cross-book translation memory (`*.tm.sqlite3`):* All translated sentences are stored in a local SQLite database—separated into book-specific segments (`book_translations`) and a general language pair store (`tm_entries`). <blk_4464cd7b6d8e>





#h3-cursive[How the cross-book translation memory works] <blk_58976ca593bb>





If you maintain a book series or multiple manuals in the same working folder, all books will access the same TM database (or import existing `.tm.sqlite3` files): <blk_55427bc77b4c>





- *100-%-Exact-Matches über Buchgrenzen hinweg:* Wiederkehrende UI-Begriffe, Rechtshinweise, Sicherheitswarnungen oder Fachbegriffe aus Band 1 erscheinen beim Öffnen von Band 2 im *Translator Studio* automatisch als sofort übernehmbare 100-%-Treffer.
- *Fuzzy-Matches für ähnliche Sätze:* Wurde ein Satz leicht abgewandelt (z. B. neuer Produktname oder geänderte Versionsnummer), schlägt das TM automatisch die ähnlichsten bisherigen Übersetzungen inklusive Ähnlichkeitswert vor.
- *Autarke Weitergabe im `.book`-Paket:* Beim Speichern exportiert das *Translator Studio* die fertigen Übersetzungen zusätzlich als standardisierte XLIFF-1.2-Dateien direkt in das `.book`-Archiv (`i18n/target_<lang>/*.xlf`). So kann jedes Teammitglied das Buch auf einem anderen Rechner öffnen, ohne dass die `.tm.sqlite3`-Datei zwingend mitkopiert werden muss. <blk_2a47c3cb3b5b>




