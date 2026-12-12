#import "constants.typ": font-sans, font-serif

// Dynamic Full-Wrap Print-on-Demand Cover (Back + Spine + Front + Bleed)
#let trim-w = float(sys.inputs.at("trim_w", default: "148.0")) * 1mm
#let trim-h = float(sys.inputs.at("trim_h", default: "210.0")) * 1mm
#let bleed  = float(sys.inputs.at("bleed", default: "3.0")) * 1mm
#let spine  = float(sys.inputs.at("spine", default: "12.0")) * 1mm

#let book-title    = sys.inputs.at("title", default: "Book Title")
#let book-subtitle = sys.inputs.at("subtitle", default: "")
#let book-author   = sys.inputs.at("author", default: "")
#let book-blurb    = sys.inputs.at("blurb", default: "")
#let book-isbn     = sys.inputs.at("isbn", default: "")

#let total-w = bleed + trim-w + spine + trim-w + bleed
#let total-h = bleed + trim-h + bleed

#set page(
  width: total-w,
  height: total-h,
  margin: 0pt,
  fill: rgb("#1b263b"), // Full-bleed background color extending into the 3mm trim zone
)

#set text(fill: rgb("#f8f9fa"), font: font-serif)

#grid(
  columns: (bleed + trim-w, spine, trim-w + bleed),
  rows: (total-h,),

  // 1. BACK COVER (Left)
  block(
    width: 100%,
    height: 100%,
    inset: (left: bleed + 18mm, right: 18mm, top: bleed + 22mm, bottom: bleed + 18mm),
  )[
    #set text(size: 10pt)
    #set par(justify: true, leading: 0.65em)
    #book-blurb
    #v(1fr)
    #if book-isbn != "" [
      #align(right)[
        #box(fill: white, inset: 4mm, radius: 1pt)[
          #text(fill: black, font: font-sans, size: 8pt)[ISBN #book-isbn]
        ]
      ]
    ]
  ],

  // 2. SPINE (Center - only render text if spine >= 6mm per Gelato/Lulu guidelines)
  block(
    width: 100%,
    height: 100%,
    fill: rgb("#0d1b2a"),
  )[
    #if spine >= 6mm [
      #align(center + horizon)[
        #rotate(90deg, reflow: true)[
          #text(size: 8.5pt, weight: "bold", tracking: 0.5pt)[
            #book-author — #book-title
          ]
        ]
      ]
    ]
  ],

  // 3. FRONT COVER (Right)
  block(
    width: 100%,
    height: 100%,
    inset: (left: 18mm, right: bleed + 18mm, top: bleed + 28mm, bottom: bleed + 20mm),
  )[
    #text(size: 12pt, tracking: 1.5pt, fill: rgb("#e0e1dd"))[#upper(book-author)]
    #v(8mm)
    #text(size: 26pt, weight: "bold")[#book-title]
    #if book-subtitle != "" [
      #v(4mm)
      #text(size: 13pt, style: "italic", fill: rgb("#cbd5e1"))[#book-subtitle]
    ]
  ],
)
