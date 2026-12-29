#import "/lib/mod.typ": *





== Поддерживаемый набор языков Typst <h1:typst-subset:cl-numbered>





#meta-teaser[Какие немногие ограничения и правила именования следует соблюдать в рукописи, чтобы парсер Tree-sitter без потерь преобразовывал каждую главу, включая вложенные макросы, и конвертировал её во все целевые форматы.] <teaser:subset>





#dropcap-par[В принципе, вы пишете свои главы в обычном формате Typst — с использованием заголовков (`=`, `==`), абзацев, маркированных списков, жирного шрифта (`*...*`), курсива (`_..._`), встроенного кода (`` `...` ``), а также любых собственных макросов из `/lib/mod.typ`. Даже вложенные встроенные вызовы, такие как `#footnote[{0}]` или `#link(<цель>)[...]`, рекурсивно распознаются парсером Tree-sitter и корректно преобразуются в отдельные подсегменты. Вам не нужно вручную присваивать технические идентификаторы: Book-Flow при сохранении (`Ctrl+S`) автоматически генерирует стабильные идентификаторы сегментов, основанные на содержании.] <p:subset-1>





#h3-cursive[Что не допускается в рукописи] <h2:subset-forbidden>





#dropcap-par[Damit der AST-Parser jeden Satz eindeutig einem Übersetzungssegment zuordnen kann, darf der Fliesstext keinen dynamisch generierten Code enthalten. Der integrierte *AST-Linter* prüft dein Kapitel bei jedem Speichern und blockiert folgende Konstrukte:] <p:subset-forb-1>





- *Dynamische Schleifen (`#for`, `#while`):* Textabsätze und Listen dürfen nicht programmatisch über Schleifen erzeugt werden, da sich daraus keine stabilen Übersetzungssegmente ableiten lassen. Solche Schleifen gehören in die Vorlagenbibliothek `/lib/mod.typ`. <p:subset-forb-list-1>





- *Контейнер дополнительных абзацев на верхнем уровне:* Отдельные абзацы или макросы могут содержать произвольно вложенные встроенные вызовы, однако несколько абзацев и заголовков должны располагаться непосредственно на верхнем уровне документа, а не заключаться в общий внешний контейнер `[...]`. <p:subset-forb-list-2>





#h3-cursive[Правило использования подчеркивания (`_`)] <h2:subset-underscore>





#dropcap-par[Ein führender Unterstrich dient in Book-Flow als universelles Signal für *„reines Layout – nicht übersetzen“*. Damit steuerst du gezielt, welche Elemente unverändert in alle Sprachausgaben übernommen werden:] <p:subset-under-1>





- *Макросы, начинающиеся с подчеркивания (`#_...`):* Вызовы, такие как `#_page-break()` или `#_spacer()`, пропускаются при экспорте сегментов перевода и вновь вставляются при сборке точно в их исходное положение. <p:subset-under-list-1>





- *Benannte Argumente mit Unterstrich (`_arg`):* Bei eigenen Makros werden nur eckige Inhaltsklammern `[...]` und normale benannte Textargumente (z. B. `title: "Merksatz:"`) übersetzt. Parameter mit führendem Unterstrich (z. B. `_style: "accent"`) bleiben unangetastet. <p:subset-under-list-2>





- *Strukturelle Labels mit Unterstrich (`<_...>`):* Ein Label wie `<_outline_toc>` sorgt dafür, dass der gesamte Funktionsaufruf inklusive Typst-Konstanten unverändert durchgereicht wird. Bei Inhaltsverzeichnis-Makros (`#layout-main-toc`, `#layout-sub-toc`) vergibt der Parser dieses `_outline_`-Label automatisch. <p:subset-under-list-3>





#summary-box(title: "Практическое правило:")[Всё, что относится исключительно к верстке (циклы, сложные правила `#set`/`#show`), должно находиться в библиотеке шаблонов `/lib/mod.typ` или помечаться начальным подчеркиванием (`_`) — в самой главе должен содержаться исключительно читаемый текст.] <box:bp-summary>




