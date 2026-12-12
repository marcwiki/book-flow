// Page layouts for cover, title page, frontmatter, mainmatter, headers, and watermarks

#import "constants.typ": font-cursive, page-size
#import "headings.typ": chapter-num-at, is-numbered-heading
#import "utils.typ": meta-str

// Global state for personalized store instances (default: none)
#let watermark-state = state("watermark", none)

// Global state for Print-on-Demand interior builds (default: false)
#let pod-state = state("pod", false)

/// Ensures an even total page count for duplex PoD printing.
#let finalize-pod-pages() = context {
  if calc.odd(here().page()) {
      pagebreak()
      box(height: 1pt)
  }
}

/// Enables the Social DRM watermark (injected at the top of main.typ).
#let set-watermark(buyer: "", order: "", hash: "") = {
  watermark-state.update((buyer: buyer, order: order, hash: hash))
  set document(
    author: buyer,
    keywords: ("License:" + hash, "Order:" + order),
  )
}

/// Subtle footer stamp for personalized editions.
#let watermark-footer() = context {
  let wm = watermark-state.get()
  if wm != none {
    text(size: 6.5pt, fill: luma(165))[
      Lizenz #wm.hash · #wm.buyer (#wm.order)
    ]
  }
}

/// Visible Exlibris box (e.g., for the colophon or title page).
#let render-exlibris(label-title: "Exlibris", label-text: "Licensed to") = context {
  let wm = watermark-state.get()
  if wm != none {
    v(1fr)
    block(
      width: 100%,
      inset: 10pt,
      stroke: 0.5pt + luma(160),
      radius: 2pt,
      fill: luma(248),
    )[
      #set text(size: 8.5pt, fill: luma(80))
      *#label-title*\
      #label-text *#wm.buyer* (`#wm.order` · `#wm.hash`)
    ]
  }
}

#let layout-cover(_image-path: none) = context {
  if not pod-state.get() {
    page(
      paper: page-size,
      margin: 0cm,
      header: none,
      footer: none,
      background: image(
        _image-path,
        width: 100%,
        height: 100%,
        fit: "cover",
      ),
    )[]
  }
}


/// Layout for cover pages or legal notice pages without header and footer.
#let layout-frontmatter(body) = {
  set page(
    paper: page-size,
    margin: (inside: 18mm, outside: 11mm, top: 12mm, bottom: 14mm),
    header: none,
    footer: none,
  )
  show par: set par(
    first-line-indent: 0mm,
    leading: 0.3em,
    spacing: 0.5em,
    justify: false,
  )
  body
}

/// Layout for the main title page with a wide white space on the right.
#let layout-title-page(body) = {
  set page(
    paper: page-size,
    margin: (right: 50mm),
    header: none,
    footer: none,
  )
  show par: set par(first-line-indent: 0pt, justify: false)
  body
}

/// Generates dynamic column headings in the header (suppressed on chapter title pages).
#let make-header() = {
  let current-page = here().page()
  let headings-on-page = query(
    heading.where(level: 1).or(heading.where(level: 2)),
  ).filter(it => it.location().page() == current-page)

  if headings-on-page.len() > 0 {
    return none
  }

  let page-num = counter(page).at(here()).first()
  if calc.even(page-num) {
    let elements = query(heading.where(level: 1).before(here()))
    if elements.len() > 0 {
      text(9pt, font: font-cursive, fill: rgb("#003366"), elements.last().body)
    }
    text(9pt, fill: rgb("#444444"), "  " + meta-str("book-title"))
  } else {
    let elements = query(heading.where(level: 2).before(here()))
    if elements.len() > 0 {
      let last-heading = elements.last()
      let num-string = if is-numbered-heading(last-heading) {
        chapter-num-at(last-heading.location()) + " "
      } else {
        ""
      }

      align(
        right,
        text(9pt, fill: rgb("#003366"))[
          #show linebreak: [ ]
          #show v: none
          #num-string#last-heading.body
        ],
      )
    }
  }
}

/// Standard layout for the main body of the book (A5, adhesive binding).
#let layout-mainmatter(body) = context {
  let inner-margin = if pod-state.get() { 22mm } else { 20mm }
  set page(
    paper: page-size,
    margin: (inside: inner-margin, outside: 14mm, top: 18mm, bottom: 18mm),
    header: context make-header(),
    footer: context {
      let page-num = counter(page).get().first()
      set text(size: 8.5pt, fill: luma(68))
      if calc.odd(page-num) {
        grid(
          columns: (1fr, auto),
          align: (left, right),
          watermark-footer(),
          [#page-num],
        )
      } else {
        grid(
          columns: (auto, 1fr),
          align: (left, right),
          [#page-num],
          watermark-footer(),
        )
      }
    },
  )
  body
}

/// Enables PoD interior rules (suppresses single-page PDF cover, widens gutter, pads trailing blank page).
#let set-pod() = {
  pod-state.update(true)
}

