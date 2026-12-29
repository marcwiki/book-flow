#import "/lib/mod.typ": *





#show: book-template.with(lang: "ru")

#show: layout-frontmatter





#include "00_0_first_page.typ"





#pagebreak()





#show: layout-body-text

#meta-set(_key: "book-title")[Book-Flow] <meta-title>

#show: layout-mainmatter





#include "00_1_toc.typ"





#pagebreak()





#include "01_vision.typ"

#include "02_book_and_series.typ"

#include "03_role_author.typ"

#include "04_role_translator.typ"

#include "05_originator_and_publisher.typ"





#pagebreak()

= Teil II: Technische Referenz & Server-Betrieb <sec_tech_reference>





#dropcap-par[Die folgenden Kapitel richten sich an Systemadministratoren, Setzer und Entwickler, die Book-Flow auf einem eigenen Server betreiben, eigene Typst-Layouts gestalten oder die Kommandozeilen-Werkzeuge automatisieren möchten. <p_tech_ref_intro>] <blk_649c6cdef70d>





#include "06_book_archive_and_config.typ"

#include "07_typst_subset.typ"

#include "08_installation.typ"

#include "09_publishing.typ"
