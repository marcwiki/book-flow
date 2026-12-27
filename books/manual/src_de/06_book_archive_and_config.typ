#import "/lib/mod.typ": *

== Aufbau eines `.book`-Archivs & `config.yaml`

Eine `.book`-Datei ist ein standardkonformes ZIP-Archiv, das Manuskripte, Vorlagen, Bilder, Übersetzungen, Lektoratskommentare und Governance-Metadaten in einer einzigen portablen Datei bündelt:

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
