// Headings (Levels 1 through 5) and chapter numbering helpers

#import "constants.typ": axis-left, font-cursive, font-serif, is-bilingual

#let _active-axis() = if is-bilingual.get() { 0pt } else { axis-left }


// Independent chapter counter (starts at 0; step() follows each numbered Level 2 heading)
#let cl-chapter-counter = counter("cl-chapter-counter")

// =====================================================================
// 1. SHARED HEADING & COUNTER HELPERS
// =====================================================================

/// Checks whether a heading element carries a specific flag substring in its label.
#let has-label-flag(elem, flag) = {
  elem != none and elem.has("label") and flag in str(elem.label)
}

/// Returns true if the heading element is marked with `cl-numbered`.
#let is-numbered-heading(elem) = has-label-flag(elem, "cl-numbered")

/// Formats the active chapter number at `here()` (+1, because `step()` follows the heading).
#let chapter-num-current() = str(cl-chapter-counter.get().first() + 1) + "."

/// Formats the chapter number at a specific document location `loc`.
#let chapter-num-at(loc) = str(cl-chapter-counter.at(loc).first() + 1) + "."

/// Shared 2-column grid for numbered Level 2 chapter headings aligned with `axis-left`.
#let _render-numbered-h2(text-style: (:), leading: 0.2em, body) = [
  #context {
    let num-str = chapter-num-current()
    let bi = is-bilingual.get()
    block(
      sticky: true,
      breakable: false,
      above: if bi { 2.2em } else { 3.5em },
      below: 1em,
      width: 100%,
    )[
      #if bi {
        grid(
          columns: (auto, 1fr),
          column-gutter: 0.4em,
          [#text(..text-style)[#num-str]],
          align(left)[
            #set par(leading: leading, justify: false)
            #text(..text-style)[#body]
          ],
        )
      } else {
        grid(
          columns: (axis-left - 3mm, 3mm, 1fr),
          align(right)[#text(..text-style)[#num-str]],
          none,
          align(left)[
            #set par(leading: leading, justify: false)
            #text(..text-style)[#body]
          ],
        )
      }
    ]
  }
  #cl-chapter-counter.step()
]

// =====================================================================
// 2. GLOBAL HEADING RULES
// =====================================================================

/// Controls the default appearance of all headings (Levels 1 through 5).
#let apply-heading-styles(body) = {
  set heading(
    numbering: (..args) => {
      if args.pos().len() >= 2 {
        cl-chapter-counter.display("1.")
      }
    },
  )

  show heading: it => context {
    set block(sticky: true, breakable: false)

    let ax = _active-axis()
    let is-numbered = is-numbered-heading(it)
    let active-font = if has-label-flag(it, "cl-comment") { font-cursive } else { font-serif }

    if it.level == 1 {
      block(above: 40mm, below: 3em, inset: (left: ax), width: 100%)[
        #set text(font: active-font, size: 1.4em, style: "italic")
        #it.body
      ]
    } else if it.level == 2 {
      if is-numbered {
        _render-numbered-h2(
          text-style: (font: active-font, size: 1.4em, weight: "bold"),
          leading: 0.2em,
          it.body,
        )
      } else {
        block(above: 1.5em, below: 1em, inset: (left: ax), width: 100%)[
          #set par(leading: 0.5em, justify: false)
          #align(left)[
            #text(font: active-font, size: 1.2em, weight: "bold")[#it.body]
          ]
        ]
      }
    } else if it.level == 3 {
      block(above: 1.2em, below: 0.8em, inset: (left: ax), width: 100%)[
        #set par(justify: false)
        #text(font: active-font, size: 1.2em, weight: "bold")[#it.body]
      ]
    } else if it.level == 4 {
      block(above: 1em, below: 0.6em, inset: (left: ax), width: 100%)[
        #set par(justify: false)
        #text(font: active-font, size: 1.1em, weight: "medium")[#it.body]
      ]
    } else if it.level == 5 {
      block(above: 1em, below: 0.6em, inset: (left: ax), width: 100%)[
        #set par(justify: false)
        #text(font: active-font, size: 1.0em, style: "normal")[#it.body]
      ]
    } else {
      it
    }
  }

  body
}


// =====================================================================
// 3. EXPLICIT HEADING MACROS (h1-* through h5-*)
// =====================================================================

#let _custom-heading(
  level: 1,
  numbered: false,
  inset: (top: 8pt, bottom: 8pt, left: auto, right: 8pt),
  text-style: (:),
  transform: it => it,
  body,
  ..args,
) = {
  show heading: it => context {
    let resolved-inset = (
      top: inset.at("top", default: 8pt),
      bottom: inset.at("bottom", default: 8pt),
      left: if inset.at("left", default: auto) == auto { _active-axis() } else if is-bilingual.get() { 0pt } else { inset.left },
      right: inset.at("right", default: 8pt),
    )
    if level == 2 and (numbered or is-numbered-heading(it)) {
      _render-numbered-h2(
        text-style: text-style,
        leading: 0.3em,
        transform(it.body),
      )
    } else {
      block(
        sticky: true,
        breakable: false,
        inset: resolved-inset,
        width: 100%,
      )[
        #set align(left)
        #set par(justify: false, leading: 0.3em)
        #text(..text-style)[#transform(it.body)]
      ]
    }
  }
  heading(level: level, ..args, body)
}


/// Calligraphic Level 1 heading (without numbering).
#let h1-cursive(body, ..args) = _custom-heading(
  level: 1,
  numbering: none,
  text-style: (font: font-cursive, size: 1em, weight: "bold"),
  body,
  ..args,
)

/// Serif heading (Level 1).
#let h1-serif(body, ..args) = _custom-heading(
  level: 1,
  inset: (top: 10mm, bottom: 15mm, left: axis-left, right: 8pt),
  text-style: (font: font-serif, size: 1.4em, weight: "bold"),
  body,
  ..args,
)

/// Large serif heading (Level 1) for comments or reference sections.
#let h1-serif-large(body, ..args) = _custom-heading(
  level: 1,
  inset: (top: 10mm, bottom: 15mm, left: axis-left, right: 8pt),
  text-style: (font: font-serif, size: 2.5em, weight: "bold"),
  body,
  ..args,
)

/// Level 3 heading in cursive.
#let h3-cursive(body, ..args) = _custom-heading(
  level: 3,
  text-style: (font: font-cursive, size: 1.5em, weight: "bold"),
  body,
  ..args,
)

/// Level 3 heading in all caps (remains in normal text in the table of contents).
#let h3-caps(body, ..args) = _custom-heading(
  level: 3,
  inset: (top: 8pt, bottom: 0pt, left: axis-left, right: 8pt),
  text-style: (size: 0.85em, weight: "regular"),
  transform: upper,
  body,
  ..args,
)

/// Level 4 heading in cursive.
#let h4-cursive(body, ..args) = _custom-heading(
  level: 4,
  text-style: (font: font-cursive, size: 1.3em, weight: "bold"),
  body,
  ..args,
)

/// Level 5 heading in serif font on the 20-mm axis.
#let h5-serif(body, ..args) = _custom-heading(
  level: 5,
  inset: (top: 1em, bottom: 0.6em, left: axis-left, right: 8pt),
  text-style: (font: font-serif, size: 1.0em, style: "normal"),
  body,
  ..args,
)
