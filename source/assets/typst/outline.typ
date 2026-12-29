// Tables of contents with embedded chapter teasers and section overviews

#import "constants.typ": axis-left, font-cursive, font-serif, is-bilingual
#import "headings.typ": chapter-num-at, is-numbered-heading
#import "utils.typ": initial, meta-str

// State flags for context-specific TOC overrides
#let _override-teaser-left-inset = state("override-teaser-left-inset", none)
#let _in-main-toc = state("in-main-toc", false)

// =====================================================================
// 1. PUBLIC TOC LAYOUT MACROS
// =====================================================================

/// Renders the main table of contents (up to `before`) with Level 1 entries
/// in `h1-font` without page numbers, and compact regular Level 3 entries.
#let layout-main-toc(before: none, h1-font: font-cursive) = {
  let target-selector = if before != none {
    heading.where(level: 1).or(heading.where(level: 2)).or(heading.where(level: 3)).before(before)
  } else {
    heading.where(level: 1).or(heading.where(level: 2)).or(heading.where(level: 3))
  }

  _in-main-toc.update(true)
  [
    #show outline.entry.where(level: 1): it => context {
      let suffix = meta-str("outline-h1")
      block(
        width: 100%,
        above: 1.2em,
        below: 0.4em,
        inset: (left: 0.5em, right: 0.5em, bottom: 0.3em),
        stroke: (bottom: 0.4pt + gray.lighten(55%)),
        link(
          it.element.location(),
          {
            set par(first-line-indent: 0mm, leading: 0.35em, justify: false)
            grid(
              columns: (1.8em, 1fr),
              column-gutter: 0.4em,
              align(left)[#text(weight: "bold", size: 1.05em)[#it.prefix()]],
              align(left)[
                #text(
                  font: h1-font,
                  size: if h1-font == font-cursive { 1.25em } else { 1.05em },
                  weight: "bold",
                )[#it.body()]
                #if suffix != "" [
                  #h(0.4em)
                  #text(size: 0.9em, style: "italic")[#suffix]
                ]
              ],
            )
          },
        ),
      )
    }

    #outline(title: none, target: target-selector)
  ]
  _in-main-toc.update(false)
}

/// Renders the commentary table of contents starting after `after`.
#let layout-commentary-toc(after, teaser-inset: 8mm) = {
  _override-teaser-left-inset.update(teaser-inset)
  outline(
    title: none,
    target: heading.where(level: 2).after(after, inclusive: false),
  )
  _override-teaser-left-inset.update(none)
}

/// Creates a local subdirectory for levels 3 through 5 between two labels.
#let layout-sub-toc(after-label, before-label) = context {
  let left-pad = if is-bilingual.get() { 0pt } else { axis-left - 1em }
  pad(left: left-pad, right: 0mm, top: 0mm)[
    #set par(leading: 0.3em)
    #show outline.entry: set block(above: 0.8em, below: 0.8em)

    #outline(
      title: none,
      target: heading
        .where(level: 3)
        .or(heading.where(level: 4))
        .or(heading.where(level: 5))
        .after(after-label)
        .before(before-label),
    )
  ]
}


// =====================================================================
// 2. QUERY & POSITION HELPERS
// =====================================================================

/// Identifies a subsequent `<meta-chapter>` teaser belonging to `heading-pos`.
#let _find-associated-teaser(heading-pos) = {
  let teasers = query(selector(<meta-chapter>).after(heading-pos))
  let next-headings = query(selector(heading).after(heading-pos, inclusive: false))

  let teaser = teasers.at(0, default: none)
  let next-h = next-headings.at(0, default: none)

  if teaser == none {
    return none
  }

  let belongs-here = (
    next-h == none
      or teaser.location().page() < next-h.location().page()
      or (
        teaser.location().page() == next-h.location().page()
          and teaser.location().position().y < next-h.location().position().y
      )
  )

  if belongs-here { teaser.value } else { none }
}

/// Returns true when `elem` is located at or after the `comment-start` metadata label.
#let _is-in-comment-section(elem, heading-pos) = {
  let comment-name = meta-str("comment-start")
  if comment-name == "" {
    return false
  }
  let comment-lbl = label(comment-name)
  let markers = query(selector(comment-lbl).before(heading-pos))
  markers.len() > 0 or (elem.has("label") and elem.label == comment-lbl)
}

// =====================================================================
// 3. GLOBAL OUTLINE STYLING
// =====================================================================

/// Formats entries in all tables of contents and displays associated chapter teasers.
#let apply-outline-styles(body) = {
  show outline: set text(font: font-serif)
  show outline.entry: set block(above: 0.35em, below: 0.35em)
  show outline.entry: it => {
    show linebreak: [ ]
    let left-inset = 0.5em
    let is-numbered = is-numbered-heading(it.element)

    context {
      let heading-pos = it.element.location()
      let teaser-data = _find-associated-teaser(heading-pos)
      let in-main = _in-main-toc.get()

      let next-headings = query(selector(heading).after(heading-pos, inclusive: false))
      let has-sub-heading = (
        next-headings.len() > 0 and next-headings.first().level > it.level
      )

      let custom-inset = _override-teaser-left-inset.get()
      let teaser-left-inset = if custom-inset != none {
        custom-inset
      } else if _is-in-comment-section(it.element, heading-pos) {
        0.5em
      } else {
        8mm
      }

      let chapter-number = if is-numbered { chapter-num-at(heading-pos) } else { none }
      let suffix = if teaser-data != none { teaser-data.at("suffix", default: none) } else { none }

      block(
        width: 100%,
        breakable: false,
        {
          // 1. Entry row formatting
          if it.level == 1 {
            block(
              width: 100%,
              above: 1.2em,
              below: 0.4em,
              inset: (left: left-inset, right: 0.5em, bottom: 0.3em),
              stroke: (bottom: 0.4pt + gray.lighten(55%)),
              link(
                heading-pos,
                {
                  set text(weight: "bold", size: 1.05em)
                  set par(first-line-indent: 0mm, leading: 0.35em, justify: false)
                  grid(
                    columns: (1.8em, 1fr, auto),
                    column-gutter: 0.4em,
                    align(left)[#chapter-number],
                    align(left)[#it.body()],
                    align(right + bottom)[#if not has-sub-heading { it.page() }],
                  )
                },
              ),
            )
          } else if it.level == 2 {
            block(
              width: 100%,
              above: 0.35em,
              below: 0.35em,
              inset: (left: left-inset, right: 0.5em),
              link(
                heading-pos,
                {
                  set par(first-line-indent: 0mm, leading: 0.35em, justify: false)
                  grid(
                    columns: (1.8em, 1fr, auto),
                    column-gutter: 0.4em,
                    align(left)[#text(weight: "bold", size: 1.05em)[#chapter-number]],
                    align(left)[
                      #text(font: font-cursive, size: 1.25em, weight: "bold")[#it.body()]
                      #if suffix != none and suffix != "" [
                        #h(0.4em)
                        #text(size: 0.9em, style: "italic")[#suffix]
                      ]
                      #if not has-sub-heading {
                        box(width: 1fr, repeat[#text(fill: gray)[.]])
                      }
                    ],
                    align(right + bottom)[#if not has-sub-heading { it.page() }],
                  )
                },
              ),
            )
          } else {
            let sub-size = if it.level == 3 {
              if in-main { 0.85em } else { 1.12em }
            } else if it.level == 4 {
              1.02em
            } else {
              0.95em
            }
            let sub-weight = if it.level == 3 and in-main { "regular" } else { "bold" }
            let extra-pad = if it.level == 3 and in-main { 2.5em } else { 0em }

            block(
              width: 100%,
              above: 0.2em,
              below: 0.1em,
              inset: (left: left-inset + 0.5em + extra-pad, right: 0.5em),
              {
                set text(weight: sub-weight, size: sub-size)
                set par(first-line-indent: 0mm, leading: 0.35em, justify: false)
                link(
                  heading-pos,
                  if has-sub-heading {
                    it.element.body
                  } else {
                    [#it.element.body #h(1fr) #it.page()]
                  },
                )
              },
            )
          }

          // 2. Optional chapter teasers below the entry
          if teaser-data != none {
            let teaser-label = teaser-data.at("label", default: none)
            let teaser-extract = teaser-data.at("extract", default: none)

            if teaser-label != none or teaser-extract != none {
              block(
                width: 100%,
                inset: (left: left-inset, right: 1em),
                above: 0.35em,
                below: 0.2em,
                breakable: false,
                pad(left: teaser-left-inset)[
                  #set text(size: 1em, style: "italic")
                  #set par(leading: 0.42em, spacing: 0.35em, first-line-indent: 0mm)
                  #if teaser-label != none {
                    initial(teaser-label)
                    if teaser-extract != none { parbreak() }
                  }
                  #if teaser-extract != none { teaser-extract }
                ],
              )
            }
          }
        },
      )
    }
  }

  body
}
