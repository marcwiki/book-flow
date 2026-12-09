#import "/lib/mod.typ": *

#show: book-template.with(lang: "de")
#show: layout-frontmatter

#include "01_first_page.typ"

#pagebreak()

#show: layout-body-text
#meta-set(_key: "book-title")[Book-Flow] <meta-title>
#show: layout-mainmatter

#include "02_toc.typ"

#pagebreak()

#include "03_overview.typ"
#include "04_typst_subset.typ"
#include "05_i18n_workflow.typ"
#include "06_publishing.typ"
