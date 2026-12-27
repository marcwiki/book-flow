#import "/lib/mod.typ": *

== Typst-Konventionen für Autoren <h1:typst-subset:cl-numbered>

#meta-teaser[Welche wenigen Einschränkungen und Namenskonventionen im Manuskript gelten, damit der Tree-sitter-Parser jedes Kapitel inklusive verschachtelter Makros verlustfrei übersetzt und in alle Zielformate überträgt.] <teaser:subset>

#dropcap-par[Grundsätzlich schreibst du deine Kapitel in ganz normalem Typst – mit Überschriften (`=`, `==`), Absätzen, Aufzählungen, Fettdruck (`*...*`), Kursiv (`_..._`), Inline-Code (`` `...` ``) sowie beliebigen eigenen Makros aus `/lib/mod.typ`. Auch verschachtelte Inline-Aufrufe wie `#footnote[...]` oder `#link(<ziel>)[...]` werden vom Tree-sitter-Parser rekursiv erkannt und als eigene Sub-Segmente sauber übersetzt. Technische ID-Labels musst du nicht von Hand vergeben: Book-Flow erzeugt beim Speichern (`Ctrl+S`) automatisch stabile, inhaltsbasierte Segment-Kennungen.] <p:subset-1>

#h3-cursive[Was im Manuskript nicht erlaubt ist] <h2:subset-forbidden>

#dropcap-par[Damit der AST-Parser jeden Satz eindeutig einem Übersetzungssegment zuordnen kann, darf der Fliesstext keinen dynamisch generierten Code enthalten. Der integrierte *AST-Linter* prüft dein Kapitel bei jedem Speichern und blockiert folgende Konstrukte:] <p:subset-forb-1>

- *Dynamische Schleifen (`#for`, `#while`):* Textabsätze und Listen dürfen nicht programmatisch über Schleifen erzeugt werden, da sich daraus keine stabilen Übersetzungssegmente ableiten lassen. Solche Schleifen gehören in die Vorlagenbibliothek `/lib/mod.typ`. <p:subset-forb-list-1>

- *Mehrabsatz-Container auf oberster Ebene:* Einzelne Absätze oder Makros dürfen beliebig verschachtelte Inline-Aufrufe enthalten, aber mehrere Absätze und Überschriften sollten flach auf der obersten Dokumentebene stehen statt in einen gemeinsamen äusseren `[...]`-Container eingeschlossen zu werden. <p:subset-forb-list-2>

#h3-cursive[Die Unterstrich-Konvention (`_`)] <h2:subset-underscore>

#dropcap-par[Ein führender Unterstrich dient in Book-Flow als universelles Signal für *„reines Layout – nicht übersetzen“*. Damit steuerst du gezielt, welche Elemente unverändert in alle Sprachausgaben übernommen werden:] <p:subset-under-1>

- *Makros mit führendem Unterstrich (`#_...`):* Aufrufe wie `#_page-break()` oder `#_spacer()` werden beim Export der Übersetzungssegmente übersprungen und beim Build exakt an ihrer ursprünglichen Position wieder eingesetzt. <p:subset-under-list-1>

- *Benannte Argumente mit Unterstrich (`_arg`):* Bei eigenen Makros werden nur eckige Inhaltsklammern `[...]` und normale benannte Textargumente (z. B. `title: "Merksatz:"`) übersetzt. Parameter mit führendem Unterstrich (z. B. `_style: "accent"`) bleiben unangetastet. <p:subset-under-list-2>

- *Strukturelle Labels mit Unterstrich (`<_...>`):* Ein Label wie `<_outline_toc>` sorgt dafür, dass der gesamte Funktionsaufruf inklusive Typst-Konstanten unverändert durchgereicht wird. Bei Inhaltsverzeichnis-Makros (`#layout-main-toc`, `#layout-sub-toc`) vergibt der Parser dieses `_outline_`-Label automatisch. <p:subset-under-list-3>

#summary-box(
  title: "Faustregel:",
)[Alles, was zum reinen Layout gehört (Schleifen, komplexe `#set`/`#show`-Regeln), gehört in die Vorlagenbibliothek `/lib/mod.typ` oder wird mit einem führenden Unterstrich (`_`) markiert – im Kapitel selbst steht ausschliesslich lesbarer Inhalt.] <box:bp-summary>

