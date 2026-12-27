# Book-Flow

[![CI](https://github.com/marcwiki/book-flow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/marcwiki/book-flow/actions/workflows/ci.yml)
[![License: GPL v3](https://shields.io/badge/License-GPLv3-blue.svg)](https://gnu.org/licenses/gpl-3.0)

**Write, translate, collaborate, and publish multi-format books from a single portable .book file.**

Book-Flow replaces fragmented publishing tools with one self-contained archive (your-book.book) that carries your manuscript, layout templates, images, team permissions, and translations together. Authors, publishers, and translators each work on their own copy—online or offline—and synchronize changes automatically.

## Why Book-Flow?

- **One Portable File (.book):** Everything belonging to a book lives inside a single .book archive. Send a copy by email or share it via a folder/server—no cloud lock-in or complex setup required.
- **Role-Based Collaboration & Delegation:** Every team member has a 1:1 personal .book copy tied to their email identity and role (originator, author, publisher, editor, translator). Originators and authorized publishers can invite translators for specific languages with one click.
- **Zero-Drift Multi-Format Publishing:** Maintain your manuscript once and compile publication-ready editions automatically:
  - **Print & Digital PDF:** High-precision book typesetting (A5/A4, running headers, dropcaps, multi-column layouts).
  - **Print-on-Demand (pdf_pod):** Print-ready interiors paired with dynamic full-wrap covers whose spine width adapts automatically to the exact page count.
  - **EPUB 3 & Web HTML:** Validated e-books and responsive single- or multi-page websites.
  - **Obsidian Knowledge Vaults:** Atomic, bidirectionally linked Markdown notes sharing your book's visual styling.
  - **Native Bilingual Editions (*_bilingual):** Side-by-side parallel print, EPUB, HTML, and Obsidian editions generated without duplicating content.
- **Built-In Direct BookShop & Social DRM:** Sell directly via Stripe Checkout with automatic buyer Exlibris watermarking (~1 second on demand) and country-aware Print-on-Demand routing (Gelato for Switzerland, Lulu worldwide).

## Quick Start (3 Minutes)


1. Prerequisites

- **Python 3.11+**
- **Typst CLI** (typst available on your PATH):
  - **Windows:** winget install --id Typst.Typst
  - **macOS:** brew install typst
  - **Linux:** cargo install --locked typst-cli (or your distribution's package manager)

2. Install Book-Flow

```bash
git clone https://github.com/marcwiki/book-flow.git
cd book-flow
python -m venv .venv

# Activate virtual environment:
# Windows: .venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
```

### Install with Desktop GUI & Terminal UI support:
pip install -e ".[desktop,tui]"

Add server if you also want to run the BookShop and webhook server: 

```bash
pip install -e ".[desktop,tui,server]".
```

3. Open the Visual Studio

Create your first book or open the included sample manual (books/manual):
```bash
# Pack the sample manual_ into a portable .book archive
bookflow-book pack books/manual_ --out out/manual_.book

# Launch the graphical Book-Flow Studio (Author, Translator & Governance in one window)
bookflow-book gui out/manual_.book
```

## Workflows by Role

Book-Flow offers both a graphical desktop/web studio (bookflow-book gui) and fast keyboard-driven terminal cockpits (author, translator, governance).

### For Authors: Create & Write Your Book

Start a brand-new book from scratch—complete with default layout templates, chapter structure, and your originator permissions:

```bash
bookflow-book new "Alpine Guide" --author "Marc" --email "marc@publisher.ch" --lang de
```

1. **Open Author Studio:**

```bash
bookflow-book gui out/alpine_guide.book
# Or in the terminal:
bookflow-book author out/alpine_guide.book
```

2. **Write & Customize Layout:** Edit chapters (typst/src_<lang>/*.typ), layout modules (typst/lib/*.typ), or stylesheets (typst/lib/*.css), or add new files via + **Neu**.
 
3. **Live PDF Preview:** Click **Preview PDF** (or press Ctrl+P in TUI) to compile and refresh your PDF preview immediately.

4. **Share Updates:** Click **Commit & Sync** to package your changes and distribute them to connected team members.

### For Publishers: 

Invite Team Members & Produce Editions

As an originator or publisher with delegation rights, you manage team roles, hand out .book copies, and render final deliverables.

#### Invite a Translator or Co-Publisher:

1. **In Book-Flow Studio**, open the **Berechtigungen (Governance)** tab, enter the person's name, email, role (publisher or translator), and allowed languages (e.g. en), and click **Einladen & .book exportieren**.
- Or via CLI:
```bash
bookflow-book invite out/alpine_guide.book \
  --name "Publisher X" \
  --email "publisherx@uk.co" \
  --roles publisher \
  --langs en \
  --delegate \
  --my-endpoint "\\NAS\bookflow"
```  

2. **Send the Exported .book File:** Email the generated out/invites/alpine_guide_for_....book file to your collaborator.
3. **Render Final Formats:**
```bash
bookflow-book render out/alpine_guide.book --lang de --out-dir out/deliverables
bookflow-book render out/alpine_guide.book --lang en --out-dir out/deliverables
```

### For Translators: 

Translate Your Received .book Copy

When you receive a .book file by email:

1. **Open Your .book File:**
```bash
bookflow-book gui alpine_guide_for_translator.book
# Or in the terminal:
bookflow-book translator alpine_guide_for_translator.book
```

2. **One-Time First-Run Sync Setup:** On first launch, a setup dialog prompts for the shared sync folder or server URL of the person who invited you. Once entered, your .book copy automatically connects and pulls updates.

3. **Translate Sentence by Sentence:** 

* Switch to the **Translator Studio (CAT)** tab.

* Select a chapter and translate segment by segment—fuzzy matches from your local SQLite Translation Memory appear automatically for one-click insertion.

* Click **Save Segment (Ctrl+S)** to update the bundled bilingual XLIFF (i18n/target_<lang>/), and click **Commit & Sync** to send your translation back to the publisher.

## Direct BookShop & Print-on-Demand

Run the built-in BookShop alongside the webhook and sync server to sell directly to readers:

* **Storefront & Customer Library:** Scans `.book` archives, displays editions, records orders, and generates watermarked buyer PDFs on demand.
* **Stripe & Hybrid Print-on-Demand:** Validates Stripe webhooks (`/webhooks/stripe`), emails digital bundles, and routes print orders to **Gelato** (Switzerland) or **Lulu Print API** (international).

```bash
# Start standalone BookShop UI
bookflow-shop --books-dir out/ --port 8081

# Start FastAPI webhook, peer-sync & production shop server
bookflow-server
```
## Administrator & Developer Reference

### Local Workspace Artifacts (`.queue` & Cross-Book `.tm.sqlite3`)

Alongside a portable `.book` archive, Book-Flow maintains two lightweight local companion artifacts in the working directory:
* **`<book>.queue/` (Decentralized Outbox Queue)**: When you run Commit & Sync, LivingBook packages only changed files into signed/hashed delta ZIPs (delta_<id>.zip) queued per subscribed peer node. Offline peers receive their queued deltas automatically on the next sync without data loss.
* **`*.tm.sqlite3` (Cross-Book Translation Memory)**: Every translated segment is stored in a local SQLite database split into per-book segment states (book_translations) and a shared cross-book language-pair memory (tm_entries).
  * **Series & Multi-Book Reuse**: Translating multiple volumes or manuals in the same workspace automatically surfaces 100% exact matches and fuzzy matches across all books.
  * **Zero-Dependency Portability:** Whenever segments are saved in Translator Studio, Book-Flow also updates the bundled XLIFF 1.2 files (`i18n/target_<lang>/*.xlf`) inside the .book archive—so any collaborator can open the .book standalone without needing your local `.tm.sqlite3` file.

### CLI Commands

* `bookflow-book new "<title>"` — Create a new `.book` archive with originator rights.
* `bookflow-book pack <dir>` — Pack an existing book folder into a `.book` archive.
* `bookflow-book unpack out/manual.book --out books/manual` — Unpack a `.book`-package into a directory (only `originator` & `publisher`)
* `bookflow-book gui <file.book>` — Open the graphical Studio (Author, Translator, Governance).
* `bookflow-book author <file.book>` — Open the terminal Author cockpit.
* `bookflow-book translator <file.book>` — Open the terminal CAT Translator cockpit.
* `bookflow-book governance <file.book>` — Open the terminal Governance & Peer Sync cockpit.
* `bookflow-book invite <file.book>` — Invite a member/peer and export a personal `.book` copy.
* `bookflow-book sync <file.book>` — Pull incoming deltas and push outgoing updates.
* `bookflow-book render <file.book>` — Compile final PDFs and deliverables from a `.book`.
* `bookflow-book status <file.book>` — Inspect manifest, team roles, and queue counts.
* `bookflow-shop` — Start the standalone NiceGUI BookShop.
* `bookflow-server` — Start the FastAPI webhook, sync, and shop server.
* `bookflow-doctor` — Check Python, Typst CLI, and environment health.
* `bookflow-queue` — Inspect and retry fulfillment jobs in `workspace/orders.db`.

### Docker & Caddy Deployment

1. Copy `.env.example` to `.env` and fill in your Stripe, Gelato, Lulu, and SMTP keys.
2. Copy `shop_catalog.example.yaml` to `workspace/shop_catalog.yaml` and map your product IDs.
3. Build and start the container stack:

       docker compose up -d --build

### Repository Layout

* `pyproject.toml`, `Dockerfile`, `docker-compose.yml`, `Caddyfile` — Packaging and container deployment.
* `source/core/` — Core `.book` engine (`living_book.py`, `book/`), Tree-sitter Typst parser, and format builders (PDF, PoD, EPUB, HTML, Obsidian).
* `source/services/` — Framework-agnostic presenters (`AuthorSession`, `TranslatorSession`, `GovernanceSession`, `ShopSession`), SQLite TM, and fulfillment workers.
* `source/interfaces/` — CLIs (`cli_book.py`, `cli_shop.py`), FastAPI server (`webhook_server.py`), NiceGUI (`gui/`), Textual (`tui/`), and Stripe/Gelato/Lulu adapters.
* `source/assets/` — Embedded Typst templates and unified CSS stylesheet.
* `books/manual_/` & `tests/` — Sample book and automated pytest suite.

---

## License

Licensed under the **GNU General Public License v3.0 or later (GPL-3.0-or-later)**. See [LICENSE](LICENSE) for details.
