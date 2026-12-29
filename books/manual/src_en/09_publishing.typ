#import "/lib/mod.typ": *





== Multi-Format-Publishing, PoD & BookShop <h1:publishing:cl-numbered>





#meta-teaser[How print PDFs, EPUB-3 e-books, web editions, Obsidian vaults, and personalized store deliveries are generated from a `.book` file.] <teaser:publishing>





#h3-cursive[Overview of Output Formats] <h2:pub-formats>





#dropcap-par[From the same structured manuscript, Book-Flow generates up to four synchronized output formats in a single build run:] <p:pub-fmt-1>





- *Print PDF*: High-precision typesetting via Typst (A5/A4, live column headers, initials, multi-column tables, and margin notes). <p:pub-fmt-list-1>





- *EPUB 3*: Standards-compliant e-books with full-screen covers, an active system table of contents (`nav.xhtml`), clickable cross-references, and an embedded stylesheet. <p:pub-fmt-list-2>





- *Web HTML*: Both a continuous, single-page version and a web edition divided into chapters with shared navigation. <p:pub-fmt-list-3>





- *Obsidian Knowledge Graph*: Breaks down books into atomic, bidirectionally linked Markdown notes (Maps of Content & individual nodes) down to the fifth heading level (H1–H5), including a preconfigured `.obsidian/snippets/styles.css` file. <p:pub-fmt-list-4>





#h3-cursive[Bilingual Editions (Parallel and Synopsis Editions)] <h2:pub-bilingual>





#dropcap-par[For language learning materials, scholarly editions, or bilingual reference books, Book-Flow automatically combines the source language and a target language from the same single source of truth—without the need to maintain the text or layout twice:] <p:pub-bi-1>





- *Bilingual Print PDF (`pdf_bilingual`)*: Synchronized parallel typesetting of both languages using Typst for high-quality book printing. <p:pub-bi-list-1>





- *Bilingual EPUB 3 & Web HTML (`epub_bilingual`, `html_bilingual`)*: Side-by-side parallel columns that automatically switch to a line-by-line interlinear view on narrow screens below a configurable threshold (`bilingual_breakpoint`, default: `640px`). <p:pub-bi-list-2>





- *Bilingual Obsidian Vault (`obsidian_bilingual`)*: Standalone Markdown notes in the target language, supplemented by expandable callout blocks containing the corresponding original text for direct reference. <p:pub-bi-list-3>





#h3-cursive[Customizing Layouts and Styles (Embedded & Overrides)] <h2:customizing>





#dropcap-par[Each `.book` archive already contains its own template library under `typst/lib/` (`mod.typ`, `theme.typ`, `page-setup.typ`, `pod-cover.typ`) as well as the master stylesheet (`styles.css`):] <p:custom-1>





- *Edit directly in the `.book` package:* As the `originator` or `publisher`, you can edit `typst/lib/*.typ` directly in *Author Studio*—any changes take effect immediately across all target languages and formats. <p:custom-list-1>





- *Eigenes Stylesheet per `config.yaml`:* Über den Parameter `project.stylesheet` lässt sich für ein einzelnes Buch eine eigene `.css`-Datei hinterlegen, ohne die zentralen Paket-Vorlagen zu verändern. Die zentrale Vorlage wiederum lässt sich über `unpack` und anschliessendes `pack` durch *Originator* oder *Publisher* sowie über einen Fork des Projekts anpassen. <p:custom-list-2>





#h3-cursive[Social DRM (Exlibris & forensic fingerprinting)] <h2:verlag-drm>





#dropcap-par[Instead of frustrating honest buyers with restrictive copy-protection servers, Book-Flow assigns a unique identifier to every copy it delivers:.] <p:verlag-drm-1>





- *Visible bookplate*: A discreet license notice containing the purchaser's name and order number appears on the first page of PDF, EPUB, and HTML files. <p:verlag-drm-list-1>





- *Forensic Fingerprint*: Each copy bears a unique cryptographic checksum (`Fingerprint`) that enables it to be uniquely identified in the event of unauthorized distribution. <p:verlag-drm-list-2>





- *ZIP bundles ready for distribution (`--bundle`)*: Bundles PDF, EPUB, HTML, and the complete Obsidian vault for the selected target language, along with a `manifest.json` file containing SHA-256 checksums for all files. <p:verlag-drm-list-3>





#h3-cursive[Print-on-Demand (PoD) and Automatic Cover Calculation] <h2:pod-workflow>





#dropcap-par[In addition to digital formats, Book-Flow automatically generates print-ready book blocks and precisely calculated cover files (front cover, spine, and back cover) for print-on-demand service providers such as Gelato and Lulu:] <p:pod-1>





- *Dynamic Book Spine Calculation*: After the book block is typeset, the PoD engine (`gen_pod.py`) automatically determines the exact number of pages, multiplies it by the configured paper thickness (`paper_thickness_mm`), and uses `pod-cover.typ` to render a complete cover accurate to the millimeter, including bleed (`bleed_mm`). <p:pod-list-1>





- *Multi-provider routing (`fulfillment_service.py`):* Using a unified interface, print jobs can be flexibly routed to different print service providers—such as *Gelato* (e.g., for Switzerland) or *Lulu* (e.g., for the EU and worldwide)—based on the country. <p:pod-list-2>





#h3-cursive[Decoupled BookShop & Outbox Queue (`bookflow-shop`)] <h2:shop-webhook>





#dropcap-par[For the direct sale of digital and printed editions, Book-Flow provides the standalone web store `bookflow-shop`, which is fed directly from a directory of shared `.book` files:] <p:webhook-1>





- *Automatic catalog from `.book` packages:* As soon as a publisher places a finished `.book` archive in the shop's catalog folder, `bookflow-shop` reads the titles, available languages, prices, and currency directly from the embedded `config.yaml` file—without the need for a separate catalog database. <p:webhook-list-1>





- *Stripe Checkout & TWINT:* Buyers select a book, format (digital or print-on-demand), and language, then pay securely via Stripe (including credit/debit cards and TWINT). <p:webhook-list-2>





- *Transaktionale Outbox & Queue-CLI (`bookflow-queue`):* Nach erfolgreicher Zahlung stellt der Webhook den Auftrag idempotent in die lokale SQLite-Outbox (`bookshop.sqlite3`) ein. Mit `bookflow-queue list --status failed` und `bookflow-queue retry <job_id>` lassen sich fehlgeschlagene Druck- oder Versandjobs jederzeit einsehen und neu anstossen. <p:webhook-list-3>





#summary-box(title: "Conclusion for publishers:")[Book-Flow combines traditional typesetting aesthetics with decentralized `.book` production and fully automated delivery to online stores—with no licensing fees, no dependence on a specific vendor, and full control over all production data.] <box:verlag-summary>





#align-right[As of December 2026 — Book-Flow Reference Manual] <right:date>




