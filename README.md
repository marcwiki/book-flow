# Book-Flow

[![CI](https://github.com/marcwiki/book-flow/actions/workflows/ci.yml/badge.svg)](https://github.com/marcwiki/book-flow/actions/workflows/ci.yml)
[![License: GPL v3](https://shields.io/badge/License-GPLv3-blue.svg)](https://gnu.org/licenses/gpl-3.0)


**Single-Source-of-Truth (SSoT) Multi-Language & Multi-Channel Book Publishing.**

Write and structure your book once — and automatically publish synchronized, multi-language editions across **Print-ready PDF**, **EPUB 3**, **Web HTML**, and **linked Obsidian Knowledge Graphs**, complete with **on-demand Social DRM watermarking** and **shop delivery bundles** for direct-to-reader sales.

---

## Why Book-Flow?

Publishers, independent authors, and translators face a common dilemma when maintaining books across multiple languages and formats:

* **Markdown converters (Quarto, Pandoc)** support multiple outputs, but translating usually means duplicating entire document trees—leading to layout drift and broken cross-references.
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
4. **Unified Styling (`styles.css`):** A single embedded master stylesheet drives Web HTML, EPUB 3, and Obsidian snippets identically.
5. **On-Demand Social DRM & Delivery Bundles:** Generates personalized buyer editions (visible Exlibris + forensic metadata/fingerprints) and SHA-256-verified ZIP delivery bundles in ~1 second at purchase time—no complex DRM server required.
6. **Configurable Bilingual Editions:** Generate parallel side-by-side HTML and EPUB 3 editions (with automatic responsive fallback to interlinear layout below a configurable breakpoint, default `640px`) as well as Obsidian vaults with collapsible original-language callouts (`html_bilingual`, `epub_bilingual`, `obsidian_bilingual`).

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
               ├──► build   ──► out/
               │                  ├── <book>_<lang>.pdf        (Print-ready PDF)
               │                  ├── <book>_<lang>.epub       (EPUB 3 with cover & nav)
               │                  ├── <book>_<lang>.html       (Single-page Web edition)
               │                  ├── <book>_<lang>_html/      (Chapter-by-chapter Web edition)
               │                  └── <book>_<lang>_obsidian/  (Linked MOCs & atomic notes)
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

## Quick Start

### 1. Verify Your Environment
```bash
bookflow-doctor
```

### 2. Build the Self-Hosted Sample Manual
Book-Flow ships with a complete multi-chapter user manual under `books/manual/`:

```bash
# Extract translatable strings into .properties files
bookflow-xlate extract books/manual/config.yaml

# Build all configured formats & languages (PDF, EPUB 3, HTML, Obsidian Vault)
bookflow-xlate all books/manual/config.yaml
```

### 3. Publisher Production & Shop Webhook
```bash
# Generate a personalized buyer edition with Social DRM and delivery ZIP bundle
bookflow-publish build books/manual/config.yaml --watermark "Jane Reader|ORD-2026-042" --bundle --lang en

# Start the automated shop webhook server (requires: pip install ".[server]")
bookflow-server
```

### Usage by Role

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

* **Online Shop Webhook (`source.interfaces.webhook_server`):** Receives order webhooks (HMAC-SHA256 verified) and builds personalized delivery bundles asynchronously:
  ```bash
  uvicorn source.interfaces.webhook_server:app --host 0.0.0.0 --port 8000
  ```

---

## Repository Structure

```text
book-flow/
├── pyproject.toml               # Package metadata, dependencies & CLI entry points
├── source/
│   ├── core/                    # Pure Python engine (linter, parser, i18n, builders, bundler)
│   ├── interfaces/              # CLI tools (translator, publisher) & FastAPI shop webhook
│   └── assets/                  # Embedded Typst library (/lib) & master stylesheet (styles.css)
└── books/
    └── manual/                  # Self-contained sample book & integration test
        ├── config.yaml
        ├── src_de/
        └── i18n/
```

## History

Book-Flow is the Python successor to [typst-xlatory](https://github.com), an earlier Haskell tool for lossless round-trip translation between Typst and CAT tools. Book-Flow expands that single-source translation concept into a full multi-channel publishing engine—adding native **EPUB 3**, **Web HTML**, **linked Obsidian Knowledge Graphs**, **Social DRM watermarking**, and **automated shop delivery bundles**.

## Roadmap

* **Additional Manual Translations:** Expand `books/manual/` into more languages (e.g., French, Russian) via community `.properties` contributions.
* **Automated Print-on-Demand (PoD) Fulfillment:** Optional `pdf_pod` and auto-spine `cover.pdf` outputs with a pluggable fulfillment client (e.g., **Gelato** or **Lulu Print API**) in `bookflow-server` for local printing and direct shipping.

## License

Book-Flow is free software: you can redistribute it and/or modify it under the terms of the **GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version (GPL-3.0-or-later)**.

See the [LICENSE](LICENSE) file for details.
