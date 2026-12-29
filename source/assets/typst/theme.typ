// Layout and typography components for book projects

#import "constants.typ": axis-left, font-cursive, font-serif, is-bilingual
#import "utils.typ": initial

#let _active-axis() = if is-bilingual.get() { 0pt } else { axis-left }

// =====================================================================
// 1. INTERNAL AXIS HELPERS
// =====================================================================

/// Places a non-breaking block aligned with the central 20-mm layout axis.
#let _axis-block(above: 0pt, below: 0pt, top-pad: 0pt, body) = context {
  block(
    width: 100%,
    breakable: false,
    sticky: true,
    above: above,
    below: below,
    inset: (left: _active-axis(), top: top-pad),
    body,
  )
}


/// Emits `<meta-chapter>` metadata and renders an axis-aligned teaser block.
#let _meta-teaser-block(
  meta-dict,
  top-pad: 0pt,
  text-style: (style: "italic", font: font-cursive),
  par-style: (first-line-indent: 0mm),
  transform: it => it,
  body,
) = [
  #metadata(meta-dict)<meta-chapter>
  #_axis-block(above: 1.5em, below: 1.5em, top-pad: top-pad)[
    #set par(..par-style)
    #text(..text-style)[#transform(body)]
  ]
]

// =====================================================================
// 2. TITLE & METADATA
// =====================================================================

/// Formats the author's name on the title page.
#let title-author(body) = {
  v(30mm)
  text(font: font-cursive, size: 18pt)[#body]
}

/// Formats the main title on the title page.
#let title-main(body) = {
  v(15mm)
  text(size: 20pt)[#body]
}

/// Formats the subtitle on the title page.
#let title-sub(body) = {
  v(15mm)
  text(font: font-cursive, size: 18pt)[#body]
}

/// Formats the publisher or version information at the bottom of the title page.
#let title-publisher(body) = {
  v(30mm)
  text(size: 11pt)[#body]
}

/// Formats an additional title line on the first page.
#let title-note(body) = context {
  h(_active-axis())
  text(style: "normal", font: font-serif, size: 1.4em)[#body]
}

/// Formats an additional right-aligned title note on the first page.
#let title-note-right(body) = {
  v(10mm)
  text(style: "normal", font: font-serif, size: 1.4em)[#body]
}

// =====================================================================
// 3. LAYOUT SWITCHES & SPECIAL BOXES
// =====================================================================

/// Activates regular justified book body text with a 3-mm first-line indent.
#let layout-body-text(body) = {
  show par: set par(first-line-indent: 3mm, justify: true)
  body
}

/// Encapsulates the OmegaT tag regex as an immutable code block.
#let layout-regex-box(dummy: true) = {
  raw(
    block: true,
    lang: "regex",
    "(?:`[^`]+`|</?[a-zA-Z0-9]+>|#link\\(<[^>]+>\\)\\s*\\[[^\\]]*\\]|#meta-teaser\\[|#initial\\[|<p_id_[^>]+>\\]|\\])",
  )
}

// =====================================================================
// 4. PARAGRAPH & TEXT MACROS
// =====================================================================

/// Visual subheading below H1 in all caps (not a separate heading).
#let par-h1-subcaps(body) = context {
  set text(size: 1.6em, font: font-serif, weight: "bold")
  set par(justify: false, leading: 0.45em)
  pad(left: _active-axis(), align(left, upper(body)))
}

/// Visual subtitle directly below `h1-serif` (no separate heading).
#let par-h1-subtitle(body) = context {
  v(-5mm)
  h(_active-axis())
  text(weight: "bold", style: "normal", size: 1.4em, body)
}

/// Bold introductory paragraph under H1 (no separate heading).
#let par-h1-lead(body) = {
  text(font: font-serif, style: "normal", size: 1.3em, weight: "bold", body)
  v(3em)
}

/// Introductory informational paragraph in large cursive font (no separate heading).
#let par-h2-lead(body) = _axis-block(above: 1.5em, below: 1.5em)[
  #set align(left)
  #set par(first-line-indent: 0mm, leading: 0.3em, justify: false)
  #set text(style: "normal", font: font-cursive, size: 1.5em)
  #body
]

/// Formats an introductory guiding question.
#let question-cursive(body) = _axis-block[
  #v(0.5em)
  #set text(font: font-cursive)
  #body
  #v(0.2em)
]

/// Starts a paragraph with a 20-mm indent and a decorative initial on the first word.
#let dropcap-par(body) = {
  h(axis-left)
  show regex("^\\p{Letter}+"): it => initial(it)
  body
}

/// A variant of `dropcap-par` with a slightly reduced indent (15 mm).
#let dropcap-par-compact(body) = {
  h(-5mm)
  dropcap-par(body)
}

/// Displays a highlighted "Conclusion" or "Key Points" block with a title column on the left.
#let summary-box(title: "", _type: "info", body) = context {
  let bi = is-bilingual.get()
  v(-3mm)
  block(width: 100%, breakable: false, above: 1.5em, below: 1.5em)[
    #if bi {
      set text(size: 0.85em)
      set par(justify: true, leading: 0.65em)
      if title != "" [*#title* ]
      body
    } else {
      grid(
        columns: (axis-left - 2mm, 1fr),
        gutter: 2mm,
        align(right)[
          #set par(justify: false)
          #set text(weight: "bold", size: 0.85em)
          #title
        ],
        align(left)[
          #set text(size: 0.85em)
          #set par(justify: true, leading: 0.65em)
          #body
        ],
      )
    }
  ]
}

/// Highlights a character's line in dialogue (optionally with a 20-mm indent and an initial).
#let speaker(big-indent: false, body) = context {
  let current-indent = if big-indent { _active-axis() } else { 3mm }
  block(breakable: false, sticky: true, width: 100%)[
    #pad(left: current-indent)[
      #set text(font: font-cursive)
      #if big-indent {
        show regex("^\\p{Letter}+"): it => initial(it)
        body
      } else {
        body
      }
    ]
  ]
}


/// Sets a two-column entry with a 10-mm left label column.
#let two-column-row(label: none, gutter: -2mm, body) = {
  grid(
    columns: (10mm, 1fr),
    if label != none [#label] else [], [#body],
  )
  v(gutter)
}

/// Aligns the content to the right (e.g., for the location and date).
#let align-right(body) = {
  align(right)[#body]
}

/// Sets the small print (8 pt) without a first-line indent.
#let small-note(body) = {
  show par: set par(first-line-indent: 0mm, leading: 0.3em)
  text(size: 8pt)[#body]
}

// =====================================================================
// 5. METADATA TEASERS FOR THE TABLE OF CONTENTS (meta-*)
// =====================================================================

/// Saves a chapter teaser as metadata for the TOC and displays it indented in cursive.
#let meta-teaser(extract-text) = _meta-teaser-block(
  (extract: extract-text),
  extract-text,
)

/// Same as `meta-teaser`, but with a keyword label highlighted with a calligraphic initial.
#let meta-teaser-labeled(label: none, body) = [
  #if label != none [
    #_axis-block[
      #set par(first-line-indent: 0mm)
      #initial[#label]
    ]
  ]
  #_meta-teaser-block((label: label, extract: body), body)
]

/// Inserts an invisible teaser text intended solely for the table of contents.
#let meta-teaser-hidden(extract-text) = [
  #metadata((extract: extract-text))<meta-chapter>
]

/// Information summary in serif uppercase (Level 3), including metadata for the TOC.
#let meta-teaser-h3-caps(extract-text) = _meta-teaser-block(
  (extract: extract-text),
  top-pad: -3mm,
  text-style: (style: "normal", font: font-serif, size: 1.3em),
  par-style: (first-line-indent: 0mm, justify: false, leading: 0.4em),
  transform: upper,
  extract-text,
)

/// Info excerpt in serif uppercase (Level 4), including metadata for the TOC.
#let meta-teaser-h4-caps(extract-text) = _meta-teaser-block(
  (extract: extract-text),
  top-pad: -6mm,
  text-style: (
    style: "normal",
    font: font-serif,
    size: 1.2em,
    top-edge: "cap-height",
    bottom-edge: "baseline",
  ),
  par-style: (first-line-indent: 0mm, leading: 0.35em, justify: false),
  transform: upper,
  extract-text,
)

/// Information summary in cursive (Level 5), including metadata for the TOC.
#let meta-teaser-h5-cursive(extract-text) = _meta-teaser-block(
  (extract: extract-text),
  top-pad: -5mm,
  text-style: (style: "normal", font: font-cursive, size: 1.05em),
  par-style: (first-line-indent: 0mm, leading: 0.25em),
  extract-text,
)
