// Central entry point to the template library for multilingual book projects

#import "constants.typ": *
#import "utils.typ": *
#import "theme.typ": *
#import "page-setup.typ": (
  layout-cover,
  layout-frontmatter,
  layout-title-page,
  layout-mainmatter,
  make-header,
  set-watermark,
  render-exlibris,
  watermark-footer,
  set-pod,
  finalize-pod-pages,
)
#import "elements.typ": apply-base-styles, intro-cursive
#import "headings.typ": *
#import "outline.typ": (
  apply-outline-styles,
  layout-sub-toc,
  layout-main-toc,
  layout-commentary-toc,
)

/// Applies the entire book layout to a document.
#let book-template(
  lang: "de",
  bilingual: false,
  pod: false,
  body,
) = {
  is-bilingual.update(bilingual)
  if pod {
    set-pod()
  }
  show: apply-outline-styles
  show: apply-heading-styles
  show: apply-base-styles.with(lang: lang)

  set page(
    ..(if bilingual {
      (width: bilingual-page-width, height: bilingual-page-height)
    } else {
      (paper: page-size)
    }),
    margin: (
      inside: if bilingual { bilingual-margin-inside } else { margin-inside },
      outside: if bilingual { bilingual-margin-outside } else { margin-outside },
      top: margin-y,
      bottom: margin-y,
    ),
    header: context { make-header() },
    footer: context {
      let page-num = counter(page).get().first()
      set text(size: 8.5pt, fill: rgb("#444444"))
      if calc.odd(page-num) {
        align(right)[#page-num]
      } else {
        align(left)[#page-num]
      }
    },
  )

  body
  if pod {
    finalize-pod-pages()
  }
}



#let chapter-counter-reset() = cl-chapter-counter.update(0)

// 1. Running text side by side
// 1. Running text side by side
#let bilingual-pair(src, tgt) = {
  grid(
    columns: (1fr, 1fr),
    gutter: 1.5em,
    block(width: 100%)[
      #set text(hyphenate: true)
      #show raw: set text(size: 0.9em, hyphenate: true)
      #src
    ],
    block(width: 100%)[
      #set text(fill: luma(60), hyphenate: true)
      #show raw: set text(size: 0.9em, hyphenate: true)
      #tgt
    ],
  )
}

// 2. Bilingual headings with synchronized chapter numbering
#let bilingual-head(src, tgt, numbered: auto) = {
  grid(
    columns: (1fr, 1fr),
    gutter: 1.5em,
    block(width: 100%)[
      #set text(hyphenate: true, size: 0.95em)
      #show raw: set text(hyphenate: true)
      #src
    ],
    block(width: 100%)[
      #set text(hyphenate: true, size: 0.95em)
      #show raw: set text(hyphenate: true)
      #context {
        let show-num = if numbered == auto {
          let prev = query(selector(heading).before(here(), inclusive: true))
          prev.len() > 0 and is-numbered-heading(prev.last())
        } else {
          numbered
        }

        if show-num {
          grid(
            columns: (auto, 1fr),
            column-gutter: 0.4em,
            [#chapter-num-current()],
            tgt,
          )
        } else {
          tgt
        }
      }
    ],
  )
}

// 3. Complex CallBlocks (grids, boxes, tables) stacked vertically across the full width
#let bilingual-block(tgt) = {
  block(
    width: 100%,
    stroke: (left: 2pt + luma(180)),
    inset: (left: 1em, y: 0.2em),
    tgt,
  )
}
