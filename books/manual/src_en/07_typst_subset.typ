#import "/lib/mod.typ": *





== Supported Typst language features <h1:typst-subset:cl-numbered>





#meta-teaser[Which Typst constructs Book-Flow parses, compiles, and converts to all target formats without any loss of data.] <teaser:subset>





#dropcap-par[Basically, you write your chapters in standard Typst—using headings (`=`, `==`), paragraphs, bulleted lists, bold (`*...*`), italics (`_..._`), inline code (`` `...` ``), and any custom macros from `/lib/mod.typ`. Even nested inline calls such as `#footnote[{0}]` or `#link(<target>)[...]` are recognized recursively by the Tree-Sitter parser and cleanly translated as separate sub-segments. You don’t need to assign technical ID labels manually: Book-Flow automatically generates stable, content-based segment identifiers when you save (`Ctrl+S`).] <p:subset-1>





#h3-cursive[What Is Not Permitted in the Manuscript] <h2:subset-forbidden>





#dropcap-par[Damit der AST-Parser jeden Satz eindeutig einem Übersetzungssegment zuordnen kann, darf der Fliesstext keinen dynamisch generierten Code enthalten. Der integrierte *AST-Linter* prüft dein Kapitel bei jedem Speichern und blockiert folgende Konstrukte:] <p:subset-forb-1>





- *Dynamische Schleifen (`#for`, `#while`):* Textabsätze und Listen dürfen nicht programmatisch über Schleifen erzeugt werden, da sich daraus keine stabilen Übersetzungssegmente ableiten lassen. Solche Schleifen gehören in die Vorlagenbibliothek `/lib/mod.typ`. <p:subset-forb-list-1>





- *Top-level multi-paragraph containers:* Individual paragraphs or macros may contain inline calls nested to any depth, but multiple paragraphs and headings should be placed directly at the top-level of the document rather than enclosed within a common outer `[...]` container. <p:subset-forb-list-2>





#h3-cursive[Die Unterstrich-Konvention (`_`)] <h2:subset-underscore>





#dropcap-par[Ein führender Unterstrich dient in Book-Flow als universelles Signal für *„reines Layout – nicht übersetzen“*. Damit steuerst du gezielt, welche Elemente unverändert in alle Sprachausgaben übernommen werden:] <p:subset-under-1>





- *Macros with a leading underscore (`#_...`):* Calls such as `#_page-break()` or `#_spacer()` are skipped when the translation segments are exported and reinserted exactly at their original positions during the build. <p:subset-under-list-1>





- *Benannte Argumente mit Unterstrich (`_arg`):* Bei eigenen Makros werden nur eckige Inhaltsklammern `[...]` und normale benannte Textargumente (z. B. `title: "Merksatz:"`) übersetzt. Parameter mit führendem Unterstrich (z. B. `_style: "accent"`) bleiben unangetastet. <p:subset-under-list-2>





- *Strukturelle Labels mit Unterstrich (`<_...>`):* Ein Label wie `<_outline_toc>` sorgt dafür, dass der gesamte Funktionsaufruf inklusive Typst-Konstanten unverändert durchgereicht wird. Bei Inhaltsverzeichnis-Makros (`#layout-main-toc`, `#layout-sub-toc`) vergibt der Parser dieses `_outline_`-Label automatisch. <p:subset-under-list-3>





#summary-box(title: "Rule of thumb:")[Everything related to layout (loops, complex `#set`/`#show` rules) belongs in the template library `/lib/mod.typ` or is marked with a leading underscore (`_`)— the chapter itself contains only readable content.] <box:bp-summary>




