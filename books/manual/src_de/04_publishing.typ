#import "/lib/mod.typ": *

#h1-serif[Multi-Format-Publishing und Verlagsproduktion] <h1:publishing>

#meta-teaser[Von der zentralen Projekt-Konfiguration bis zur vollautomatischen Shop-Auslieferung mit Social DRM.] <teaser:publishing>

== Ausgabeformate im Überblick <h2:pub-formats:cl-numbered>

#dropcap-par[Aus demselben strukturierten Manuskript erzeugt Book-Flow in einem einzigen Build-Durchgang bis zu vier synchronisierte Ausgabeformate:] <p:pub-fmt-1>

- *Print-PDF*: Hochpräziser Buchsatz über Typst (A5/A4, lebende Kolumnentitel, Initialen, mehrspaltige Tabellen und Randnotizen). <p:pub-fmt-list-1>

- *EPUB 3*: Standardkonforme E-Books mit Vollbild-Cover, aktivem System-Inhaltsverzeichnis (`nav.xhtml`), klickbaren Querverweisen und eingebettetem Stylesheet. <p:pub-fmt-list-2>

- *Web-HTML*: Sowohl eine durchgehende Einzelseiten-Ausgabe als auch eine kapitelweise aufgeteilte Web-Edition mit gemeinsamer Navigation. <p:pub-fmt-list-3>

- *Obsidian Knowledge Graph*: Zerlegt Bücher bis zur fünften Überschriftenebene (H1–H5) in atomare, bidirektional verlinkte Markdown-Notizen (Maps of Content & Einzelknoten) inklusive fertig konfiguriertem `.obsidian/snippets/styles.css`. <p:pub-fmt-list-4>

== Konfigurations-Referenz (`config.yaml`) <h2:konfiguration:cl-numbered>

#dropcap-par[Das gesamte Verhalten der Export- und Build-Pipeline wird über eine zentrale YAML-Datei gesteuert, die direkt an `bookflow-xlate` oder `bookflow-publish` übergeben wird.] <p:cfg-1>

- *`project.source_dir`*: Pfad zum Verzeichnis mit den Typst-Quelldateien in der Originalsprache. <p:cfg-proj-list-1>

- *`project.i18n_source_dir`*: Zielordner, in den die generierten `.properties`-Dateien für das CAT-Tool geschrieben werden. <p:cfg-proj-list-2>

- *`project.stylesheet`* (optional): Pfad zu einer eigenen CSS-Datei, falls das eingebettete Standard-Stylesheet (`styles.css`) überschrieben werden soll. <p:cfg-proj-list-3>

- *`targets`*: Liste aller Zielsprachen (`lang`), der zugehörigen Übersetzungsordner (`i18n_target_dir`) sowie der gewünschten Ausgabeziele unter `outputs` (`pdf`, `epub`, `html`, `obsidian`, `typst`). <p:cfg-tgt-1>

- *Unterstrich-Konvention (`_`)*: Layout-Makros und technische String-Argumente mit führendem Unterstrich (z. B. `_key: "book-title"`) werden beim Übersetzungsexport automatisch übersprungen. <p:cfg-hide-1>

== Verleger-CLI (`bookflow-publish`) und Batch-Produktion <h2:verleger-cli:cl-numbered>

#dropcap-par[Während Übersetzer mit dem schlanken Werkzeug `bookflow-xlate` an einzelnen Büchern arbeiten, bietet `bookflow-publish` erweiterte Produktionsfunktionen für Verlage und Auslieferung:] <p:pub-cli-1>

#raw(
  block: true,
  "# Alle Bücher im Workspace auf einmal bauen\nbookflow-publish all --all-books\n\n# Personalisierte Käufer-Edition mit Social DRM und ZIP-Bundle erzeugen\nbookflow-publish build books/buch_1/config.yaml \\\n  --watermark \"Max Muster|ORD-2026-1042\" \\\n  --bundle --lang de",
) <raw:pub-cli-examples>

== Direktvertrieb und Social DRM (Exlibris & Fingerprinting) <h2:verlag-drm:cl-numbered>

#dropcap-par[Für den Direktverkauf über den eigenen Verlags-Webshop enthält Book-Flow ein integriertes Social-DRM-System. Anstatt ehrliche Käufer mit restriktiven Kopierschutz-Servern zu verärgern, erhält jedes verkaufte Exemplar beim Kauf automatisch eine individuelle Kennzeichnung.] <p:verlag-drm-1>

- *Sichtbares Exlibris*: Auf der ersten Seite von PDF, EPUB und HTML erscheint ein dezenter Lizenzvermerk mit dem Namen des Käufers und der Bestellnummer. <p:verlag-drm-list-1>

- *Forensischer Fingerabdruck*: Jedes Exemplar trägt einen eindeutigen kryptografischen Prüfcode (`Fingerprint`), der eine eindeutige Zuordnung im Falle einer unerlaubten Verbreitung ermöglicht. <p:verlag-drm-list-2>

- *Auslieferungsfertige ZIP-Bundles (`--bundle`)*: Bündelt PDF, EPUB, HTML und den kompletten Obsidian-Vault der gewählten Zielsprache zusammen mit einer `manifest.json` inklusive SHA-256-Prüfsummen aller Dateien. <p:verlag-drm-list-3>

== Automatisierter Shop-Webhook <h2:shop-webhook:cl-numbered>

#dropcap-par[Für den vollautomatischen Verkauf ohne manuelle Zwischenschritte stellt Book-Flow einen FastAPI-Webhook (`source.interfaces.webhook_server`) bereit. Eingehende Bestellungen aus Online-Shops (z. B. Shopify, WooCommerce oder Stripe) werden per HMAC-SHA256-Signatur verifiziert, lösen im Hintergrund den personalisierten Build aus und stellen das fertige ZIP-Bundle in rund einer Sekunde zur Auslieferung bereit.] <p:webhook-1>

#summary-box(
  title: "Fazit für Verlage:",
)[Book-Flow verbindet traditionelle Buchsatz-Ästhetik mit moderner Software-Automatisierung – ohne Lizenzkosten, ohne Herstellerabhängigkeit und mit voller Kontrolle über alle Produktionsdaten.] <box:verlag-summary>
