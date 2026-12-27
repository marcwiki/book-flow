#import "/lib/mod.typ": *

== Multi-Format-Publishing und Verlagsproduktion <h1:publishing:cl-numbered>

#meta-teaser[Von der zentralen Projekt-Konfiguration bis zur vollautomatischen Shop-Auslieferung mit Social DRM.] <teaser:publishing>

#h3-cursive[Ausgabeformate im Überblick] <h2:pub-formats>

#dropcap-par[Aus demselben strukturierten Manuskript erzeugt Book-Flow in einem einzigen Build-Durchgang bis zu vier synchronisierte Ausgabeformate:] <p:pub-fmt-1>

- *Print-PDF*: Hochpräziser Buchsatz über Typst (A5/A4, lebende Kolumnentitel, Initialen, mehrspaltige Tabellen und Randnotizen). <p:pub-fmt-list-1>

- *EPUB 3*: Standardkonforme E-Books mit Vollbild-Cover, aktivem System-Inhaltsverzeichnis (`nav.xhtml`), klickbaren Querverweisen und eingebettetem Stylesheet. <p:pub-fmt-list-2>

- *Web-HTML*: Sowohl eine durchgehende Einzelseiten-Ausgabe als auch eine kapitelweise aufgeteilte Web-Edition mit gemeinsamer Navigation. <p:pub-fmt-list-3>

- *Obsidian Knowledge Graph*: Zerlegt Bücher bis zur fünften Überschriftenebene (H1–H5) in atomare, bidirektional verlinkte Markdown-Notizen (Maps of Content & Einzelknoten) inklusive fertig konfiguriertem `.obsidian/snippets/styles.css`. <p:pub-fmt-list-4>

#h3-cursive[Zweisprachige Ausgaben (Parallel- & Synopse-Editionen)] <h2:pub-bilingual>

#dropcap-par[Für Sprachlern-Ausgaben, wissenschaftliche Editionen oder zweisprachige Fachbücher kombiniert Book-Flow die Originalsprache und eine Zielsprache vollautomatisch aus demselben Single Source of Truth – ohne doppelte Pflege von Text oder Layout:] <p:pub-bi-1>

- *Zweisprachiges Print-PDF (`pdf_bilingual`)*: Synchronisierter Parallelsatz beider Sprachen über Typst für den hochwertigen Buchdruck. <p:pub-bi-list-1>

- *Zweisprachiges EPUB 3 & Web-HTML (`epub_bilingual`, `html_bilingual`)*: Nebeneinanderliegende Parallel-Spalten, die auf schmalen Bildschirmen automatisch unterhalb eines konfigurierbaren Schwellenwerts (`bilingual_breakpoint`, Standard: `640px`) in eine zeilenweise Interlinear-Ansicht wechseln. <p:pub-bi-list-2>

- *Zweisprachiger Obsidian-Vault (`obsidian_bilingual`)*: Atomare Markdown-Notizen in der Zielsprache, ergänzt um aufklappbare Callout-Blöcke mit dem jeweiligen Originaltext zum direkten Nachschlagen. <p:pub-bi-list-3>

#h3-cursive[Konfigurations-Referenz (`config.yaml`)] <h2:konfiguration>

#dropcap-par[Das gesamte Verhalten der Export- und Build-Pipeline wird über eine zentrale YAML-Datei gesteuert, die direkt an `bookflow-xlate` oder `bookflow-publish` übergeben wird.] <p:cfg-1>

- *`project.source_dir`*: Pfad zum Verzeichnis mit den Typst-Quelldateien in der Originalsprache. <p:cfg-proj-list-1>

- *`project.i18n_source_dir`*: Zielordner, in den die generierten `.properties`-Dateien für das CAT-Tool geschrieben werden. <p:cfg-proj-list-2>

- *`project.stylesheet`* (optional): Pfad zu einer eigenen CSS-Datei, falls das eingebettete Standard-Stylesheet (`styles.css`) überschrieben werden soll. <p:cfg-proj-list-3>

- *`targets`*: Liste aller Zielsprachen (`lang`), der zugehörigen Übersetzungsordner (`i18n_target_dir`) sowie der gewünschten Ausgabeziele unter `outputs` (`pdf`, `pdf_bilingual`, `epub`, `epub_bilingual`, `html`, `html_bilingual`, `obsidian`, `obsidian_bilingual`, `typst`). <p:cfg-tgt-1>

- *`bilingual_breakpoint`* (optional): Bildschirmbreite in Pixeln (Standard: `640`), unterhalb derer zweisprachige HTML- und EPUB-Ausgaben von der Spaltenansicht auf Interlinear-Satz umschalten. <p:cfg-tgt-2>

- *`pod`* (optional): Definiert die physischen Druckspezifikationen für Print-on-Demand-Ausgaben (`trim_width_mm`, `trim_height_mm`, `bleed_mm` für den Beschnitt sowie `paper_thickness_mm` zur automatischen Berechnung der Buchrückenbreite). <p:cfg-pod-1>

- *Unterstrich-Konvention (`_`)*: Layout-Makros und technische String-Argumente mit führendem Unterstrich (z. B. `_key: "book-title"`) werden beim Übersetzungsexport automatisch übersprungen. <p:cfg-hide-1>

#h3-cursive[Layouts und Styles anpassen (Forking & Overrides)] <h2:customizing>

#dropcap-par[Da Book-Flow Buchinhalt und visuelle Gestaltung konsequent trennt, lassen sich Typografie, Seitenränder, zweisprachige Spaltenraster sowie Web- und E-Book-Styles zentral unter `source/assets/` an eigene Verlags- oder Buchreihen-Vorgaben anpassen:] <p:custom-1>

- *Print- und PDF-Typografie (`source/assets/typst/`)*: Steuert Seitenformat und Ränder (`page-setup.typ`), Schriften und Farben (`theme.typ`), zweisprachige Parallelsatz-Raster und eigene Makros (`elements.typ`, `mod.typ`) sowie dynamische Print-on-Demand-Umschläge (`pod-cover.typ`). <p:custom-list-1>

- *Web-, EPUB-3- und Obsidian-Styling (`source/assets/styles.css`)*: Ein gemeinsames Master-Stylesheet steuert HTML, EPUB 3, Obsidian-Snippets sowie die responsiven zweisprachigen Ansichten. <p:custom-list-2>

- *Projektspezifisches CSS ohne Fork*: Über den Parameter `project.stylesheet` in der jeweiligen `config.yaml` lässt sich für ein einzelnes Buch eine eigene `.css`-Datei hinterlegen, ohne das installierte Paket zu verändern. <p:custom-list-3>

- *Vollständige Anpassung per Fork*: Wer eigene Typst-Makros oder das zentrale CSS direkt weiterentwickeln möchte, erstellt einen Fork des Repositorys und installiert das Paket im Entwicklermodus (`pip install -e ".[server]"`). Änderungen an den Dateien in `source/assets/typst/` oder `source/assets/styles.css` werden beim nächsten Aufruf von `bookflow-xlate build` oder `bookflow-publish build` sofort wirksam. <p:custom-list-4>

#h3-cursive[Verleger-CLI (`bookflow-publish`) und Batch-Produktion] <h2:verleger-cli>

#dropcap-par[Während Übersetzer mit dem schlanken Werkzeug `bookflow-xlate` an einzelnen Büchern arbeiten, bietet `bookflow-publish` erweiterte Produktionsfunktionen für Verlage und Auslieferung:] <p:pub-cli-1>

#raw(
  block: true,
  "# Alle Bücher im Workspace auf einmal bauen\nbookflow-publish all --all-books\n\n# Personalisierte Käufer-Edition mit Social DRM und ZIP-Bundle erzeugen\nbookflow-publish build books/buch_1/config.yaml \\\n  --watermark \"Max Muster|ORD-2026-1042\" \\\n  --bundle --lang de",
) <raw:pub-cli-examples>

#h3-cursive[Direktvertrieb und Social DRM (Exlibris & Fingerprinting)] <h2:verlag-drm>

#dropcap-par[Für den Direktverkauf über den eigenen Verlags-Webshop enthält Book-Flow ein integriertes Social-DRM-System. Anstatt ehrliche Käufer mit restriktiven Kopierschutz-Servern zu verärgern, erhält jedes verkaufte Exemplar beim Kauf automatisch eine individuelle Kennzeichnung.] <p:verlag-drm-1>

- *Sichtbares Exlibris*: Auf der ersten Seite von PDF, EPUB und HTML erscheint ein dezenter Lizenzvermerk mit dem Namen des Käufers und der Bestellnummer. <p:verlag-drm-list-1>

- *Forensischer Fingerabdruck*: Jedes Exemplar trägt einen eindeutigen kryptografischen Prüfcode (`Fingerprint`), der eine eindeutige Zuordnung im Falle einer unerlaubten Verbreitung ermöglicht. <p:verlag-drm-list-2>

- *Auslieferungsfertige ZIP-Bundles (`--bundle`)*: Bündelt PDF, EPUB, HTML und den kompletten Obsidian-Vault der gewählten Zielsprache zusammen mit einer `manifest.json` inklusive SHA-256-Prüfsummen aller Dateien. <p:verlag-drm-list-3>

#h3-cursive[Print-on-Demand (PoD) und automatische Umschlagberechnung] <h2:pod-workflow>

#dropcap-par[Neben digitalen Formaten erzeugt Book-Flow vollautomatisch druckfertige Buchblöcke und exakt berechnete Umschlagdateien (Cover, Buchrücken und Rückseite) für Print-on-Demand-Dienstleister wie Gelato und Lulu:] <p:pod-1>

- *Dynamische Buchrücken-Berechnung*: Nach dem Satz des Buchblocks ermittelt die PoD-Engine (`gen_pod.py`) automatisch die exakte Seitenzahl, multipliziert sie mit der konfigurierten Papierstärke (`paper_thickness_mm`) und rendert über `pod-cover.typ` ein millimetergenaues Gesamt-Cover inklusive Beschnittzugabe (`bleed_mm`). <p:pod-list-1>

- *Multi-Provider-Routing (`fulfillment_service.py`)*: Über eine einheitliche Schnittstelle lassen sich Druckaufträge länderabhängig und flexibel an verschiedene Druckdienstleister wie *Gelato* (`gelato_provider.py`, z. B. für die Schweiz) oder *Lulu* (`lulu_provider.py`, z. B. für EU und weltweit) weiterleiten. <p:pod-list-2>

#h3-cursive[Automatisierter Shop-Webhook & Stripe-Integration] <h2:shop-webhook>

#dropcap-par[Für den vollautomatischen Verkauf digitaler und gedruckter Ausgaben stellt Book-Flow einen FastAPI-Webhook (`source.interfaces.webhook_server`) mit nativer Stripe-Unterstützung (`stripe_adapter.py`) bereit. Eingehende Bestellungen werden kryptografisch verifiziert und vollautomatisch abgewickelt:] <p:webhook-1>

- *Produktkatalog (`shop_catalog.yaml`)*: Verknüpft Shop-Artikelnummern (SKUs) mit den jeweiligen Buch-Konfigurationen, Zielsprachen sowie der Versandart (digitales ZIP-Bundle mit Social DRM oder physischer PoD-Druckauftrag). <p:webhook-list-1>

- *Stripe Checkout & Fulfillment*: Nach erfolgreicher Zahlung (`checkout.session.completed`) prüft der Server die Webhook-Signatur, stellt den Auftrag idempotent in die SQLite-Outbox (`workspace/orders.db`) ein und wickelt die digitale Auslieferung oder den PoD-Druckauftrag zuverlässig im Hintergrund ab. <p:webhook-list-2>

#h3-cursive[Shop-Betrieb und Outbox-Queue (`bookflow-queue`)] <h2:queue-cli>

#dropcap-par[Damit auch bei vorübergehenden Netzwerk- oder API-Störungen eines Druckdienstleisters keine Bestellung verloren geht, verwaltet Book-Flow sämtliche Auslieferungsaufträge in einer transaktionalen SQLite-Outbox (`workspace/orders.db`). Mit dem Werkzeug `bookflow-queue` lassen sich offene oder fehlgeschlagene Jobs jederzeit einsehen und gezielt neu anstoßen:] <p:queue-cli-1>

#raw(
  block: true,
  "# Fehlgeschlagene Auslieferungs- oder Druckaufträge anzeigen\nbookflow-queue list --status failed\n\n# Einzelnen Auftrag anhand seiner Job-ID sofort wiederholen\nbookflow-queue retry 42\n\n# Alle fehlgeschlagenen Aufträge auf einmal zurücksetzen\nbookflow-queue retry-all-failed",
) <raw:queue-cli-examples>

#summary-box(
  title: "Fazit für Verlage:",
)[Book-Flow verbindet traditionelle Buchsatz-Ästhetik mit moderner Software-Automatisierung – ohne Lizenzkosten, ohne Herstellerabhängigkeit und mit voller Kontrolle über alle Produktionsdaten.] <box:verlag-summary>
