#import "/lib/mod.typ": *

== Multi-Format-Publishing, PoD & BookShop <h1:publishing:cl-numbered>

#meta-teaser[Wie aus einer `.book`-Datei synchronisierte Print-PDFs, EPUB-3-E-Books, Web-Editionen, Obsidian-Vaults und personalisierte Shop-Auslieferungen entstehen.] <teaser:publishing>

#h3-cursive[Ausgabeformate im Überblick] <h2:pub-formats>

#dropcap-par[Aus demselben strukturierten Manuskript erzeugt Book-Flow in einem einzigen Build-Durchgang bis zu vier synchronisierte Ausgabeformate:] <p:pub-fmt-1>

- *Print-PDF:* Hochpräziser Buchsatz über Typst (A5/A4, lebende Kolumnentitel, Initialen, mehrspaltige Tabellen und Randnotizen). <p:pub-fmt-list-1>

- *EPUB 3:* Standardkonforme E-Books mit Vollbild-Cover, aktivem System-Inhaltsverzeichnis (`nav.xhtml`), klickbaren Querverweisen und eingebettetem Stylesheet. <p:pub-fmt-list-2>

- *Web-HTML:* Sowohl eine durchgehende Einzelseiten-Ausgabe (`manual_<lang>.html`) als auch eine kapitelweise aufgeteilte Web-Edition (`manual_<lang>_html/`) mit gemeinsamer Navigation. <p:pub-fmt-list-3>

- *Obsidian Knowledge Graph:* Zerlegt Bücher bis zur fünften Überschriftenebene (H1–H5) in atomare, bidirektional verlinkte Markdown-Notizen (Maps of Content & Einzelknoten) inklusive fertig konfiguriertem `.obsidian/snippets/styles.css`. <p:pub-fmt-list-4>

#h3-cursive[Zweisprachige Ausgaben (Parallel- & Synopse-Editionen)] <h2:pub-bilingual>

#dropcap-par[Für Sprachlern-Ausgaben, wissenschaftliche Editionen oder zweisprachige Fachbücher kombiniert Book-Flow die Originalsprache und eine Zielsprache vollautomatisch aus derselben `.book`-Quelle:] <p:pub-bi-1>

- *Zweisprachiges Print-PDF (`pdf_bilingual`):* Synchronisierter Parallelsatz beider Sprachen über Typst für den hochwertigen Buchdruck. <p:pub-bi-list-1>

- *Zweisprachiges EPUB 3 & Web-HTML (`epub_bilingual`, `html_bilingual`):* Nebeneinanderliegende Parallel-Spalten, die auf schmalen Bildschirmen automatisch unterhalb eines konfigurierbaren Schwellenwerts (`bilingual_breakpoint`, Standard: `640px`) in eine zeilenweise Interlinear-Ansicht wechseln. <p:pub-bi-list-2>

- *Zweisprachiger Obsidian-Vault (`obsidian_bilingual`):* Atomare Markdown-Notizen in der Zielsprache, ergänzt um aufklappbare Callout-Blöcke mit dem jeweiligen Originaltext zum direkten Nachschlagen. <p:pub-bi-list-3>

#h3-cursive[Layouts und Styles anpassen (Embedded & Overrides)] <h2:customizing>

#dropcap-par[Jedes `.book`-Archiv enthält bereits seine eigene Vorlagen-Bibliothek unter `typst/lib/` (`mod.typ`, `theme.typ`, `page-setup.typ`, `pod-cover.typ`) sowie das Master-Stylesheet (`styles.css`):] <p:custom-1>

- *Direkt im `.book`-Paket anpassen:* Als `originator` oder `publisher` bearbeitest du `typst/lib/*.typ` direkt im *Author Studio* – jede Änderung wirkt sich sofort auf alle Zielsprachen und Formate aus. <p:custom-list-1>

- *Eigenes Stylesheet per `config.yaml`:* Über den Parameter `project.stylesheet` lässt sich für ein einzelnes Buch eine eigene `.css`-Datei hinterlegen, ohne die zentralen Paket-Vorlagen zu verändern. Die zentrale Vorlage wiederum lässt sich über `unpack` und anschliessendes `pack` durch *Originator* oder *Publisher* sowie über einen Fork des Projekts anpassen. <p:custom-list-2>

#h3-cursive[Social DRM (Exlibris & forensischer Fingerabdruck)] <h2:verlag-drm>

#dropcap-par[Statt ehrliche Käufer mit restriktiven Kopierschutz-Servern zu verärgern, versieht Book-Flow jedes ausgelieferte Exemplar mit einer individuellen Kennzeichnung:] <p:verlag-drm-1>

- *Sichtbares Exlibris:* Auf der ersten Seite von PDF, EPUB und HTML erscheint ein dezenter Lizenzvermerk mit dem Namen des Käufers und der Bestellnummer. <p:verlag-drm-list-1>

- *Forensischer Fingerabdruck:* Jedes Exemplar trägt einen kryptografischen Prüfcode (`Fingerprint`), der eine eindeutige Zuordnung im Falle einer unerlaubten Verbreitung ermöglicht. <p:verlag-drm-list-2>

- *Auslieferungsfertige ZIP-Bundles:* Bündelt PDF, EPUB, HTML und den kompletten Obsidian-Vault der gewählten Zielsprache zusammen mit einer `manifest.json` inklusive SHA-256-Prüfsummen aller Dateien. <p:verlag-drm-list-3>

#h3-cursive[Print-on-Demand (PoD) und automatische Umschlagberechnung] <h2:pod-workflow>

#dropcap-par[Neben digitalen Formaten erzeugt Book-Flow vollautomatisch druckfertige Buchblöcke und exakt berechnete Umschlagdateien (Cover, Buchrücken und Rückseite) für Print-on-Demand-Dienstleister wie Gelato und Lulu:] <p:pod-1>

- *Dynamische Buchrücken-Berechnung:* Nach dem Satz des Buchblocks ermittelt die PoD-Engine (`gen_pod.py`) automatisch die exakte Seitenzahl, multipliziert sie mit der konfigurierten Papierstärke (`paper_thickness_mm` in `config.yaml`) und rendert über `pod-cover.typ` ein millimetergenaues Gesamt-Cover inklusive Beschnittzugabe (`bleed_mm`). <p:pod-list-1>

- *Multi-Provider-Routing (`fulfillment_service.py`):* Über eine einheitliche Schnittstelle lassen sich Druckaufträge länderabhängig und flexibel an verschiedene Druckdienstleister wie *Gelato* (z. B. für die Schweiz) oder *Lulu* (z. B. für EU und weltweit) weiterleiten. <p:pod-list-2>

#h3-cursive[Entkoppelter BookShop & Outbox-Warteschlange (`bookflow-shop`)] <h2:shop-webhook>

#dropcap-par[Für den Direktverkauf digitaler und gedruckter Ausgaben stellt Book-Flow den eigenständigen Webshop `bookflow-shop` bereit, der direkt aus einem Verzeichnis freigegebener `.book`-Dateien gespeist wird:] <p:webhook-1>

- *Automatischer Katalog aus `.book`-Paketen:* Sobald ein Verlag ein fertiges `.book`-Archiv in den Shop-Katalogordner legt, liest `bookflow-shop` Titel, verfügbare Sprachen, Preise und Währung direkt aus der eingebetteten `config.yaml` aus – ohne separate Katalog-Datenbank. <p:webhook-list-1>

- *Stripe Checkout & TWINT:* Käufer wählen Buch, Ausgabeformat (Digital oder Print-on-Demand) und Sprache aus und bezahlen sicher über Stripe (inklusive Karte und TWINT). <p:webhook-list-2>

- *Transaktionale Outbox & Queue-CLI (`bookflow-queue`):* Nach erfolgreicher Zahlung stellt der Webhook den Auftrag idempotent in die lokale SQLite-Outbox (`bookshop.sqlite3`) ein. Mit `bookflow-queue list --status failed` und `bookflow-queue retry <job_id>` lassen sich fehlgeschlagene Druck- oder Versandjobs jederzeit einsehen und neu anstossen. <p:webhook-list-3>

#summary-box(
  title: "Fazit für Verlage:",
)[Book-Flow verbindet traditionelle Buchsatz-Ästhetik mit dezentraler `.book`-Produktion und vollautomatischer Shop-Auslieferung – ohne Lizenzkosten, ohne Herstellerabhängigkeit und mit voller Kontrolle über alle Produktionsdaten.] <box:verlag-summary>

#align-right[Stand: Dezember 2026 — Book-Flow Referenzhandbuch] <right:date>

