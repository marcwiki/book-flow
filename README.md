# Book-Flow

[![CI](https://github.com/marcwiki/book-flow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/marcwiki/book-flow/actions/workflows/ci.yml)
[![License: GPL v3](https://shields.io/badge/License-GPLv3-blue.svg)](https://gnu.org/licenses/gpl-3.0)

## Architecture Overview

Book-Flow is a single-source multi-format publishing, translation memory, and fulfillment engine:

1. **Core Publishing & Tree-sitter AST (`source/core/`):** Parses label-free Typst manuscripts via `tree-sitter-language-pack` (including nested `#footnote[...]` and inline calls), validates syntax, segments sentences via configurable SRX rules, and compiles **PDF**, **Print-on-Demand PDF + dynamic cover**, **EPUB 3**, **HTML**, and **Obsidian Vaults**.
2. **Persistence & Fulfillment (`source/services/`):**
   - `data/bookflow.db`: Central SQLite database storing the Translation Memory (`tm_entries` with `FTS5` + `RapidFuzz`), chapter segments (`book_segments`, `book_translations`), user accounts (`users`), granular book roles (`book_permissions`), and buyer bookshelves (`library_items`).
   - `workspace/orders.db`: Persistent SQLite outbox queue for Stripe webhooks, 1-second on-demand Typst watermarking, email delivery, and Gelato/Lulu Print-on-Demand routing.
3. **API & Webhooks (`source/interfaces/`):** FastAPI server exposing `/api/auth`, `/api/library`, `/api/studio`, `/webhooks/stripe`, and signed `/pod-files/...` endpoints.
4. **Studio & Desktop Client (`studio-ui/`):** SvelteKit + TypeScript SPA featuring CodeMirror 6 (Typst syntax highlighting), PDF.js live preview with bidirectional 1-click sync, an integrated CAT translation editor, and a **Tauri v2** native desktop wrapper for offline authoring.

---

## Why Book-Flow?

Publishers, independent authors, and translators face a common dilemma when maintaining books across multiple languages and formats:

* **Markdown converters (Quarto, Pandoc)** support multiple outputs, but translating or aligning bilingual texts usually means duplicating entire document trees—leading to layout drift and broken cross-references.
* **Documentation engines (mdBook, Docusaurus)** handle translations well, but lack real book typography, print pagination, and EPUB 3 packaging.
* **Manual workflows** make keeping Print, E-Book, Web, and Knowledge Base editions in sync across languages slow and error-prone.

**Book-Flow solves this with a semantic Single Source of Truth:**

1. **Zero-Drift Multi-Language Workflow:** Every translatable heading, paragraph, and callout carries a stable `<label>`. Text is extracted into standard `.properties` files for CAT tools (OmegaT, Weblate, Poedit) while layout, numbering, and cross-references remain 100% locked to the source.
2. **Broad Script & Language Support:** Built for left-to-right (LTR) scripts (Latin, Cyrillic, Greek, etc.) with clean UTF-8/BOM translation pipelines and typographic precision.
3. **All Major Reading & Knowledge Formats:**
   * **Print / PDF:** High-precision book typesetting (A5/A4, running headers, dropcaps, multi-column rows).
   * **EPUB 3:** Validated e-books with full-bleed cover, native reader navigation, and consistent styling.
   * **Web HTML:** Both single-page editions and chapter-by-chapter websites.
   * **Obsidian Knowledge Graph:** Splits books down to H5 into atomic, bidirectionally linked Markdown notes (MOCs & Leaves) sharing the exact same visual styling.
4. **Native Bilingual Editions (`*_bilingual`):** Automatically pair any target translation with the source language without duplicating content:
   * **`pdf_bilingual`:** Synchronized side-by-side print typesetting powered by Typst.
   * **`html_bilingual` & `epub_bilingual`:** Side-by-side parallel reading layouts that adapt responsively to an interlinear layout on smaller screens (`bilingual_breakpoint`, default `640px`).
   * **`obsidian_bilingual`:** Atomic knowledge vault notes enriched with collapsible original-language callouts for seamless reference and language learning.
5. **Unified Styling (`styles.css`):** A single embedded master stylesheet drives Web HTML, EPUB 3, Obsidian snippets, and bilingual parallel grids identically.
6. **On-Demand Social DRM & Delivery Bundles:** Generates personalized buyer editions (visible Exlibris + forensic metadata/fingerprints) and SHA-256-verified ZIP delivery bundles in ~1 second at purchase time—no complex DRM server required.
7. **All-in-One Print-on-Demand & Direct Sales (`pdf_pod`):** Built for small publishers and independent authors (up to ~20 titles) who want maximum author/publisher margins without marketplace commissions:
   * **Dynamic Full-Wrap Covers:** Automatically compiles `pdf_pod` (and `pdf_pod_bilingual`) interiors padded to an even page count alongside a matching `_cover.pdf` whose spine width is calculated from the exact page count.
   * **Pluggable Shop & Hybrid PoD Routing:** Ships with a **Stripe Checkout** webhook adapter (`/webhooks/stripe`) and a country-aware print router that sends **Swiss (`CH`)** orders to **Gelato** (local Swiss printing, zero customs friction) and **EU / UK / US / worldwide** orders to **Lulu Print API**—serving staged PDFs via time-limited HMAC-signed URLs without external S3 storage.

---

## How It Works

```text
books/manual/src_<lang>/*.typ   (Semantic Single Source of Truth)
               │
               ▼
       [ Book-Flow Engine ]
               │
               ├──► extract ──► i18n/*.properties  (CAT-Tool Translation Workflow)
               │
               ├──► build   ──► out/<book>/
               │                  ├── <book>_<lang>.pdf                  (Print-ready PDF)
               │                  ├── <book>_<src>-<lang>.pdf            (Parallel Bilingual PDF)
               │                  ├── <book>_<lang>.epub                 (EPUB 3 with cover & nav)
               │                  ├── <book>_<src>-<lang>.epub           (Parallel Bilingual EPUB 3)
               │                  ├── <book>_<lang>_html/                (Web HTML edition)
               │                  ├── <book>_<src>-<lang>_html/          (Parallel Bilingual Web HTML)
               │                  ├── <book>_<lang>_obsidian/            (Linked MOCs & atomic notes)
               │                  └── <book>_<src>-<lang>_obsidian/      (Vault with collapsible source callouts)
               │
               └──► bundle  ──► workspace/bundles/bundle_<order_id>_<lang>.zip
```

---

## Installation

### Prerequisites
* **Python 3.11+**
* **Typst CLI** (`typst` on your system `PATH`):
  * **Windows:** `winget install --id Typst.Typst`
  * **macOS:** `brew install typst`
  * **Linux:** `cargo install --locked typst-cli` (or via your distribution's package manager)

### Install Book-Flow (Windows, macOS & Linux)

**Recommended (via `uv`):**
```bash
uv tool install .
```

**Alternative (via `pip`):**
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
pip install .
```

*(For server/shop webhook support, install with `pip install ".[server]"`.)*

---

## Quick Start & Environments

### Prerequisites
- **Python 3.12+** with virtual environment (`.venv`)
- **Typst CLI** (`typst` available on `PATH`)
- **Node.js 20+** (for `studio-ui/`)
- **Rust (`rustup`) + C++ Build Tools** (only needed when building/running the Tauri v2 desktop app)

### 1. Create an Initial Publisher / Admin Account
```bash
.venv\Scripts\python -m source.scripts.create_user marc@bookflow.local Test1234 publisher
```

### 2. Run the CLI Build & Translation Pipeline
```bash
# Extract segments to SQLite TM & export XLIFF 1.2 files
.venv\Scripts\bookflow tm-extract --config books/manual/config.yaml

# Build all configured formats (PDF, EPUB, HTML, Obsidian, PoD)
.venv\Scripts\bookflow all --config books/manual/config.yaml
```

### 3. Start the Web Studio (Development Mode)
Run the FastAPI backend and Vite dev server in two terminals:

**Terminal 1 (Backend with auto-reload, from repo root):**
```bash
.venv\Scripts\uvicorn source.interfaces.webhook_server:app --reload --port 8000
```

**Terminal 2 (Frontend with HMR, from `studio-ui/`):**
```bash
cd studio-ui
npm run dev
```
Open `http://localhost:5173` in your browser (API docs available at `http://127.0.0`).

### 4. Start All-in-One Production Mode (Single Server)
Build the frontend once so FastAPI serves the static SPA directly alongside the API and webhooks:
```bash
cd studio-ui
npm run build
cd ..
.venv\Scripts\bookflow-server
```
Everything is now served at `http://127.0.0.1:8000`.

### 5. Run or Package the Tauri v2 Desktop App (Offline Authoring)
From `studio-ui/`:
```powershell
# Launch native desktop app in dev mode (supports online server login + offline local book folders)
npx.cmd tauri dev

# Build standalone desktop installer (.msi / .exe / .dmg)
npx.cmd tauri build
```

### 6. Run the Test Suite
```bash
.venv\Scripts\pytest -v
```

## Usage by Role

* **Translators (`bookflow-xlate`):** Focused linting, string extraction, and fast local builds for a single book:
  ```bash
  bookflow-xlate extract path/to/config.yaml
  bookflow-xlate build path/to/config.yaml
  ```

* **Publishers (`bookflow-publish`):** Batch production across multiple books, personalized Social DRM watermarks, and shop-ready ZIP bundles (`manifest.json` + SHA-256 checksums):
  ```bash
  # Single book with Social DRM watermark and delivery ZIP
  bookflow-publish all books/book_1/config.yaml --watermark "Jane Reader|ORD-2026-042" --bundle --lang en

  # Batch-build all books in a workspace
  bookflow-publish all --all-books --bundle --lang en
  ```

* **Shop Operators (`bookflow-queue`):** Inspect the SQLite fulfillment outbox (`workspace/orders.db`) and retry failed background delivery or print jobs:
  ```bash
  # List all failed fulfillment jobs
  bookflow-queue list --status failed

  # Retry a specific job by ID
  bookflow-queue retry 42

  # Reset all failed jobs for immediate retry
  bookflow-queue retry-all-failed
  ```

* **Online Shop Webhook (`source.interfaces.webhook_server`):** Receives order webhooks (HMAC-SHA256 verified) and builds personalized delivery bundles asynchronously:
  ```bash
  uvicorn source.interfaces.webhook_server:app --host 0.0.0.0 --port 8000
  ```

---

## Customizing Layouts & Styles (Forking & Overrides)

Book-Flow separates book content from visual presentation via two central asset locations under `source/assets/`:

* **Print & PDF Typography (`source/assets/typst/`):** Controls page geometry (`page-setup.typ`), typography (`theme.typ`), bilingual side-by-side grids and custom macros (`elements.typ`, `mod.typ`), and dynamic Print-on-Demand covers (`pod-cover.typ`).
* **Web, EPUB 3 & Obsidian Styling (`source/assets/styles.css`):** A single master stylesheet driving HTML, EPUB 3, Obsidian snippets, and responsive bilingual layouts.

### How to Customize

1. **Per-Book CSS Override (No Fork Required):** Set `project.stylesheet` in your book's `config.yaml` to point to a custom `.css` file for that specific book.
2. **Full Layout & Typst Customization (Via Fork):**
   ```bash
   git clone https://github.com<your-username>/book-flow.git
   cd book-flow
   pip install -e ".[server]"
   ```
   Edit the files in `source/assets/typst/` or `source/assets/styles.css` directly—changes take effect immediately on the next `bookflow-xlate build` or `bookflow-publish build` run without reinstalling the package.

---

## Repository Structure

```text
book-flow/
├── pyproject.toml                   # Package metadata, dependencies & CLI entry points
├── dockerfile                       # Container image definition
├── docker-compose.yml               # Multi-container orchestration for server deployment
├── .env.example                     # Environment variable template for Stripe, Gelato, Lulu & SMTP
├── shop_catalog.example.yaml        # Sample Stripe product -> Book-Flow edition mapping
├── source/
│   ├── core/                        # Pure Python engine (parser, i18n, generators, fulfillment)
│   │   ├── parser.py                # Semantic Typst AST/element parser
│   │   ├── i18n_props.py            # .properties extraction & translation injection
│   │   ├── gen_typst.py             # Typst & Print PDF generator
│   │   ├── gen_pod.py               # Print-on-Demand interior & dynamic-spine cover generator
│   │   ├── gen_epub.py              # EPUB 3 & bilingual EPUB generator
│   │   ├── gen_html.py              # Single/multi-page HTML & bilingual HTML generator
│   │   ├── gen_obsidian.py          # Obsidian Knowledge Graph & bilingual vault generator
│   │   ├── build_bundle.py          # Social DRM watermarking & SHA-256 ZIP bundler
│   │   ├── delivery.py              # Buyer bundle & email delivery preparation
│   │   ├── fulfillment.py           # Core order fulfillment logic
│   │   ├── runner.py                # Build orchestration & pipeline runner
│   │   └── builders/                # Format-specific build pipelines (EPUB, HTML, Obsidian, Typst)
│   ├── interfaces/                  # CLI tools, FastAPI webhook server & pluggable adapters
│   │   ├── cli_doctor.py            # Environment & dependency checker (bookflow-doctor)
│   │   ├── cli_translator.py        # Translator CLI (bookflow-xlate)
│   │   ├── cli_publisher.py         # Publisher batch & DRM CLI (bookflow-publish)
│   │   ├── cli_queue.py             # Outbox queue inspector & retry CLI (bookflow-queue)
│   │   ├── pod_ports.py             # ShopAdapter & PrintProvider protocols + signed PDF URLs
│   │   ├── shops/
│   │   │   └── stripe_adapter.py    # Stripe Checkout webhook signature & order parser
│   │   ├── printers/
│   │   │   ├── gelato_provider.py   # Gelato Order API v4 client (local CH fulfillment)
│   │   │   └── lulu_provider.py     # Lulu Print API OAuth2 client (EU/worldwide fulfillment)
│   │   └── webhook_server.py        # FastAPI server (/webhooks/stripe, /webhooks/shop-order)
│   ├── services/                    # Persistence, locking & background fulfillment workers
│   │   ├── db.py                    # SQLite database initialization & connection handling
│   │   ├── file_lock.py             # Cross-process file locking for concurrent builds
│   │   ├── fulfillment_service.py   # Country-aware PoD routing & fulfillment orchestration
│   │   └── job_queue.py             # SQLite outbox queue with retry & backoff support
│   ├── scripts/
│   │   └── build_pages.py           # Static site / GitHub Pages showcase builder
│   └── assets/                      # Embedded Typst library & unified master stylesheet
│       ├── typst/                   # Core Typst layout modules (mod.typ, theme.typ, etc.)
│       │   ├── pod-cover.typ        # Dynamic full-wrap cover template (Back + Spine + Front)
│       │   └── ...
│       └── styles.css               # Shared CSS for HTML, EPUB 3, Obsidian & bilingual grids
├── books/
│   └── manual/                      # Self-contained sample book & integration test
│       ├── config.yaml              # Book & output format configuration
│       ├── src_de/                  # German Typst source chapters (*.typ)
│       └── i18n/                    # CAT-tool translation files
│           ├── source/              # Extracted source strings (*.properties)
│           ├── target_en/           # English translations (*_en_US.properties)
│           └── target_ru/           # Russian translations (*_ru_RU.properties)
└── tests/
    └── test_smoke.py                # Automated end-to-end integration tests
```

---

## Configuration (`config.yaml`)

Each book is configured via a declarative `config.yaml` that defines the source language, translation directories, and target output formats—including parallel bilingual editions (`pdf_bilingual`, `epub_bilingual`, `html_bilingual`, and `obsidian_bilingual`):

```yaml
targets:
  - lang: "de"
    outputs:
      pdf: "../../out/manual/manual_de.pdf"
      epub: "../../out/manual/manual_de.epub"
      html: "../../out/manual/manual_de_html"
      obsidian: "../../out/manual/manual_de_obsidian"

  - lang: "en"
    i18n_target_dir: "i18n/target_en"
    bilingual_breakpoint: 640   # Switch from side-by-side to interlinear below 640px
    outputs:
      typst: "../../out/manual/manual_en_typst"
      pdf: "../../out/manual/manual_en.pdf"
      pdf_bilingual: "../../out/manual/manual_de-en.pdf"
      epub: "../../out/manual/manual_en.epub"
      epub_bilingual: "../../out/manual/manual_de-en.epub"
      html: "../../out/manual/manual_en_html"
      html_bilingual: "../../out/manual/manual_de-en_html"
      obsidian: "../../out/manual/manual_en_obsidian"
      obsidian_bilingual: "../../out/manual/manual_de-en_obsidian"
```

---

## Docker Deployment (Shop Webhook & Production Server)

Book-Flow includes a `dockerfile` and `docker-compose.yml` with both Python and the Typst CLI pre-installed for isolated production builds and automated shop fulfillment:

```bash
# Build and start the webhook server in the background
docker compose up -d --build

# Check service logs
docker compose logs -f
```
---

## All-in-One Print-on-Demand Setup (Stripe + Gelato / Lulu)

For small publishers and indie authors selling directly via **Stripe Checkout** or **Stripe Payment Links**, Book-Flow runs as a single self-hosted container with SQLite order idempotency (`workspace/orders.db`) and signed PDF ingestion (`/pod-files/`):

1. **Configure environment variables:**
   ```bash
   cp .env.example .env
   # Fill in STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, GELATO_API_KEY, LULU_CLIENT_KEY/SECRET, and SMTP_*
   ```

2. **Map your Stripe product IDs in `workspace/shop_catalog.yaml`:**
   ```bash
   cp shop_catalog.example.yaml workspace/shop_catalog.yaml
   ```
   ```yaml
   routing:
     default_provider: "lulu"
     country_overrides:
       CH: "gelato"   # Local printing & domestic post in Switzerland

   products:
     prod_YourStripeProductId:
       book_id: "manual"
       lang: "de"          # Use "de-en" for bilingual editions
       fulfillment: "both" # "print" | "digital" | "both"
       lulu_pod_package_id: "0583X0827BWSTDPB060UW444MXX"
       gelato_product_uid: "book_pf_a5_pt_100-gsm-uncoated_cl_4-4_bt_glued-left_ct_matt-lamination"
   ```

3. **Start the server:**
   ```bash
   docker compose up -d --build
   ```

4. **Monitor or retry fulfillment jobs (optional):
   ```bash
   bookflow-queue list --status failed
   bookflow-queue retry-all-failed
   ```
       
## History

Book-Flow is the Python successor to [typst-xlatory](https://github.com/marcwiki/typst-xlatory), an earlier Haskell tool for lossless round-trip translation between Typst and CAT tools. Book-Flow expands that single-source translation concept into a full multi-channel publishing engine—adding native **EPUB 3**, **Web HTML**, **parallel bilingual editions**, **linked Obsidian Knowledge Graphs**, **Social DRM watermarking**, and **automated shop delivery bundles**.

## Roadmap

* **Additional Manual Translations:** Expand `books/manual/` into more languages (e.g., French, Spanish) via community `.properties` contributions.
* **Additional Shop Adapters:** Add plug-and-play `ShopAdapter` implementations for **WooCommerce** and **Shopify** alongside the existing Stripe Checkout adapter.

## License

Book-Flow is free software: you can redistribute it and/or modify it under the terms of the **GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version (GPL-3.0-or-later)**.

See the [LICENSE](LICENSE) file for details.
