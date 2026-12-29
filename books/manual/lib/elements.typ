// Basic text and paragraph formatting, as well as chapter introductions

#import "constants.typ": (
  axis-left,
  color-primary,
  font-cursive,
  font-serif,
  is-bilingual,
  text-base-size,
)

/// Applies the global typography and paragraph rules to the document.
#let apply-base-styles(lang: "de", body) = {
  set text(
    font: font-serif,
    lang: lang,
    size: text-base-size,
    fill: color-primary,
  )

  set par(
    first-line-indent: 1.5em,
    justify: true,
  )

  body
}

/// Formats a calligraphic introductory text flush with the central layout axis.
#let intro-cursive(body) = context {
  let ax = if is-bilingual.get() { 0pt } else { axis-left }
  block(
    width: 100%,
    inset: (
      top: 10pt,
      bottom: 12pt,
      left: ax,
      right: 15pt,
    ),
  )[
    #set text(
      font: font-cursive,
      size: 1.15em,
    )
    #set par(leading: 0.85em, justify: false)
    #body
  ]
}
