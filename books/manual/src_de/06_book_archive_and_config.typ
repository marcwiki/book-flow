#import "/lib/mod.typ": *

= Teil II: Technische Referenz & Server-Betrieb <sec_tech_reference>

#dropcap-par[Die folgenden Kapitel richten sich an Systemadministratoren, Setzer und Entwickler, die Book-Flow auf einem eigenen Server betreiben, eigene Typst-Layouts gestalten oder die Kommandozeilen-Werkzeuge automatisieren möchten. <p_tech_ref_intro>]

== Aufbau eines `.book`-Archivs & `config.yaml`

#dropcap-par[Eine `.book`-Datei ist ein standardkonformes ZIP-Archiv, das Manuskripte, Vorlagen, Bilder, Übersetzungen, Lektoratskommentare und Governance-Metadaten in einer einzigen portablen Datei bündelt:]

- `manifest.json`: Buch-ID, Version, Zeitstempel, Datei-Prüfsummen (`SHA-256`) sowie abonnierte Peer-Nodes für den dezentralen Delta-Abgleich.

- `config.yaml`: Zentrale Buch- und Shop-Konfiguration (Buchtitel, Ausgangssprache, Zielsprachen, Preis in Rappen/Cent, Währung, Print-on-Demand-Masse sowie SRX-Segmentierungsregeln).

- `typst/src_<lang>/`: Die Kapitel-Quelldateien inklusive `main.typ` in der Ausgangssprache.

- `typst/lib/`: Gemeinsame Typst-Makro-Bibliothek (`/lib/mod.typ`) und CSS-Stylesheets für EPUB/HTML.

- `typst/images/`: Alle eingebetteten Abbildungen und Cover-Grafiken.

- `i18n/target_<lang>/`: Standardisierte XLIFF-1.2-Dateien (`*.xlf`) pro Kapitel und Zielsprache inklusive Freigabestatus (`translated` / `approved`).

- `review/comments.json`: Normalisierte Lektorats-Kommentare für Originaltext und Übersetzungen.

- `governance/team.json` & `governance/revoked.json`: Rollen- und Sprachberechtigungen aller Beteiligten sowie Widerrufsliste für ausgeschiedene Mitglieder.

#h3-cursive[Packen und Entpacken (`pack` & `unpack`)]

Für die Integration in bestehende Git-Repositories oder Build-Pipelines stehen zwei Gegenstücke zur Verfügung:

- *Buchordner in ein `.book`-Paket packen:* `bookflow-book pack books/manual --out out/manual.book`

- *`.book`-Paket wieder in einen Projektordner entpacken (nur `originator` & `publisher`):* `bookflow-book unpack out/manual.book --out books/manual`

#summary-box(
  title: "Hinweis zur Zugriffskontrolle:",
)[Der Befehl `unpack` prüft vor dem Entpacken die Rolle des ausführenden Akteurs in `governance/team.json`. In einer künftigen Ausbaustufe (`v2.1`) wird dieser Schutz durch Empfänger-Verschlüsselung zusätzlich auf Dateisystemebene abgesichert.]

== Begleitdateien im Arbeitsordner: `.queue` und buchübergreifendes TM

#dropcap-par[Neben der eigentlichen `.book`-Datei legt Book-Flow im Arbeitsverzeichnis bei Bedarf zwei begleitende Artefakte an, die für den dezentralen Austausch und die Wiederverwendung von Übersetzungen sorgen:]

- *Outbox- & Sync-Warteschlange (`<buch>.queue/`):* Sobald ein Teammitglied Änderungen per *Commit & Sync* freigibt, erzeugt `LivingBook` kompakte Delta-Pakete (`delta_<id>.zip`) und legt sie in einer eigenen Warteschlange pro Empfänger-Node ab. Ist ein Peer gerade offline, bleiben die Deltas lokal in `<buch>.queue/` gepuffert und werden beim nächsten Verbindungsaufbau automatisch zugestellt und danach bereinigt.

- *Buchübergreifendes Translation Memory (`*.tm.sqlite3`):* Alle übersetzten Sätze werden in einer lokalen SQLite-Datenbank gespeichert – getrennt nach buchspezifischen Segmenten (`book_translations`) und einem allgemeinen Sprachpaarspeicher (`tm_entries`).

#h3-cursive[Wie das buchübergreifende Translation Memory arbeitet]

Wenn du eine Buchreihe oder mehrere Handbücher im selben Arbeitsordner pflegst, greifen alle Bücher auf dieselbe TM-Datenbank zu (oder importieren bestehende `.tm.sqlite3`-Dateien):

- *100-%-Exact-Matches über Buchgrenzen hinweg:* Wiederkehrende UI-Begriffe, Rechtshinweise, Sicherheitswarnungen oder Fachbegriffe aus Band 1 erscheinen beim Öffnen von Band 2 im *Translator Studio* automatisch als sofort übernehmbare 100-%-Treffer.

- *Fuzzy-Matches für ähnliche Sätze:* Wurde ein Satz leicht abgewandelt (z. B. neuer Produktname oder geänderte Versionsnummer), schlägt das TM automatisch die ähnlichsten bisherigen Übersetzungen inklusive Ähnlichkeitswert vor.

- *Autarke Weitergabe im `.book`-Paket:* Beim Speichern exportiert das *Translator Studio* die fertigen Übersetzungen zusätzlich als standardisierte XLIFF-1.2-Dateien direkt in das `.book`-Archiv (`i18n/target_<lang>/*.xlf`). So kann jedes Teammitglied das Buch auf einem anderen Rechner öffnen, ohne dass die `.tm.sqlite3`-Datei zwingend mitkopiert werden muss.

