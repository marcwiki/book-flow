#import "/lib/mod.typ": *

#set-watermark(buyer: "Max Muster", order: "ORD-2026-99", hash: "4182976776E9")

#show: book-template.with(lang: "en")
#show: layout-frontmatter

#title-author[Marc Günthardt] <title:author>

#title-main[Book-Flow] <title:main>

#title-sub[Single-Source-of-Truth Multi-Format- & Multi-Language-Publishing für Typst-Bücher] <title:sub>

#title-note-right[Handbuch & Referenzprojekt] <title:note>

#title-publisher[Version 1.0.0 — Open-Source-Dokumentation] <title:pub>

#pagebreak()

#show: layout-body-text
#meta-set(_key: "book-title")[Book-Flow]
#show: layout-mainmatter
#layout-main-toc(h1-font: font-serif)

#pagebreak()

#include "01_overview.typ"
#include "02_typst_subset.typ"
#include "03_i18n_workflow.typ"
#include "04_publishing.typ"
