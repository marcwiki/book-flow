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

- *Unterstrich-Konvention (`_`)*: Layout-Makros und technische String-Argumente mit führendem Unterstrich (z. B. `_key: "book-title"`) werden beim Übersetzungsexport automatisch übersprungen. <p:cfg-hide-1>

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

- *`pod`* (optional): Definiert die physischen Druckspezifikationen für Print-on-Demand-Ausgaben (`trim_width_mm`, `trim_height_mm`, `bleed_mm` für den Beschnitt sowie `paper_thickness_mm` zur automatischen Berechnung der Buchrückenbreite). <p:cfg-pod-1>

#h3-cursive[Print-on-Demand (PoD) und automatische Umschlagberechnung] <h2:pod-workflow>

#dropcap-par[Neben digitalen Formaten erzeugt Book-Flow vollautomatisch druckfertige Buchblöcke und exakt berechnete Umschlagdateien (Cover, Buchrücken und Rückseite) für Print-on-Demand-Dienstleister wie Gelato und Lulu:] <p:pod-1>

- *Dynamische Buchrücken-Berechnung*: Nach dem Satz des Buchblocks ermittelt die PoD-Engine (`gen_pod.py`) automatisch die exakte Seitenzahl, multipliziert sie mit der konfigurierten Papierstärke (`paper_thickness_mm`) und rendert über `pod-cover.typ` ein millimetergenaues Gesamt-Cover inklusive Beschnittzugabe (`bleed_mm`). <p:pod-list-1>

- *Multi-Provider-Routing (`pod_router.py`)*: Über eine einheitliche Schnittstelle lassen sich Druckaufträge flexibel an verschiedene Druckdienstleister wie *Gelato* (`gelato_provider.py`) oder *Lulu* (`lulu_provider.py`) weiterleiten. <p:pod-list-2>

#h3-cursive[Automatisierter Shop-Webhook & Stripe-Integration] <h2:shop-webhook>

#dropcap-par[Für den vollautomatischen Verkauf digitaler und gedruckter Ausgaben stellt Book-Flow einen FastAPI-Webhook (`source.interfaces.webhook_server`) mit nativer Stripe-Unterstützung (`stripe_adapter.py`) bereit. Eingehende Bestellungen werden kryptografisch verifiziert und vollautomatisch abgewickelt:] <p:webhook-1>

- *Produktkatalog (`shop_catalog.yaml`)*: Verknüpft Shop-Artikelnummern (SKUs) mit den jeweiligen Buch-Konfigurationen, Zielsprachen sowie der Versandart (digitales ZIP-Bundle mit Social DRM oder physischer PoD-Druckauftrag). <p:webhook-list-1>

- *Stripe Checkout & Fulfillment*: Nach erfolgreicher Zahlung (`checkout.session.completed`) prüft der Server die Webhook-Signatur, erzeugt bei digitalen Produkten das personalisierte ZIP-Bundle und übermittelt bei Print-Bestellungen den Druckauftrag mitsamt Lieferadresse direkt an den hinterlegten PoD-Provider. <p:webhook-list-2>


#summary-box(
  title: "Fazit für Verlage:",
)[Book-Flow verbindet traditionelle Buchsatz-Ästhetik mit moderner Software-Automatisierung – ohne Lizenzkosten, ohne Herstellerabhängigkeit und mit voller Kontrolle über alle Produktionsdaten.] <box:verlag-summary>
