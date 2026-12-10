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
  set-watermark, render-exlibris, watermark-footer,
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
  body,
) = {
  show: apply-outline-styles
  show: apply-heading-styles
  show: apply-base-styles.with(lang: lang)

  set page(
    ..(if bilingual {
      (width: 170mm, height: 240mm)
    } else {
      (paper: page-size)
    }),
    margin: (
      inside: if bilingual { 2.0cm } else { margin-inside },
      outside: if bilingual { 1.6cm } else { margin-outside },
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
}

#let chapter-counter-reset() = cl-chapter-counter.update(0)

// 1. Running text side by side
#let bilingual-pair(src, tgt) = {
  grid(
    columns: (1fr, 1fr),
    gutter: 1.5em,
    block(width: 100%)[
      #set text(hyphenate: true)
      #src
    ],
    block(width: 100%)[
      #set text(fill: luma(60), hyphenate: true)
      #tgt
    ],
  )
}

#let bilingual-head(src, tgt, numbered: auto) = {
  box(width: 100% + 12mm)[
    #grid(
      columns: (1fr, 1.2em, 1.15fr),
      box(width: 100%)[
        #set text(hyphenate: true)
        #src
      ],
      none,
      // Schiebt die rechte Überschrift inklusive Nummer exakt 3mm nach links
      pad(left: -3mm)[
        #box(width: 100%)[
          #set text(hyphenate: true)
          #context {
            let show-num = if numbered == auto {
              let prev = query(selector(heading).before(here(), inclusive: true))
              prev.len() > 0 and prev.last().has("label") and "cl-numbered" in str(prev.last().label)
            } else {
              numbered
            }

            if show-num {
              let num = cl-chapter-counter.get().first() + 1
              grid(
                columns: (auto, 1fr),
                column-gutter: 0.4em,
                [#num.],
                tgt,
              )
            } else {
              tgt
            }
          }
        ]
      ],
    )
  ]
}

// 3. Complex CallBlocks (grids, boxes, tables) stacked vertically across the full width
#let bilingual-block(tgt) = {
  block(
    width: 100%,
    stroke: (left: 2pt + luma(180)),
    inset: (left: 1em, y: 0.2em),
    tgt
  )
}
