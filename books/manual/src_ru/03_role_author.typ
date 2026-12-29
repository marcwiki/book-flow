#import "/lib/mod.typ": *





= Автор: Написание текстов в веб-студии и в автономном режиме в настольном приложении <blk_34f72615438a>





#dropcap-par[Als Autor möchtest du dich voll auf deinen Text, deine Argumente und deine Dramaturgie konzentrieren – nicht auf Seitenumbrüche, Formatvorlagen oder kryptische Auszeichnungscodes. Wenn du in der *Book-Flow-Applikation* ein Buch- oder Serien-Objekt öffnest und darin die Rolle *Autor* innehast, blendet die Oberfläche automatisch alle fremden Werkzeuge (wie Shop-Preise oder fremde Zielsprachen) aus und zeigt dir genau deinen Schreib-Arbeitsplatz.] <blk_ca67cce56714>





== Студия для настольных компьютеров и терминалов <blk_ecbb0e6a23d0>





#dropcap-par[Независимо от того, пишете ли вы за рабочим столом или в поезде — вам достаточно просто открыть файл `.book` с помощью *Book-Flow Studio* (`bookflow-book gui мое_книга.book`) или непосредственно в терминале (`bookflow-book author мое_книга.book`):] <blk_d52a7a4e21c4>





- *Grafisches Studio (Desktop & Browser):* Bietet dir einen übersichtlichen Split-Screen mit Dateibaum (`+ Neu` für neue Kapitel oder eigene Stylesheets), Typst-Editor mit Syntax-Hervorhebung und sofortiger PDF-Vorschau (`Preview PDF`). Über den Sprachumschalter (`EN | DE | RU`) wechselst du die Oberfläche jederzeit in deine bevorzugte Sprache.
- *Terminal-Cockpit (TUI):* Für konzentriertes, blitzschnelles Schreiben ohne Maus – komplett offline, mit denselben Tastenkürzeln (`Ctrl+S` zum Speichern, `Ctrl+P` für die PDF-Vorschau). Für die PDF-Vorschau wird unter Windows automatisch *SumatraPDF* gestartet, unter MacOS *Skim* und unter Linux *Zathura, Okular, oder Evince*. Dazu müssen die entsprechenden Programme einfach auf dem System installiert sein. <blk_72f3b67d63de>





#summary-box(title: "Опыт без смены носителя", _type: "info")[
  Beide Oberflächen greifen auf exakt dieselbe `.book`-Datei und dieselbe Typst-Satzmaschine zu. Jede Vorschau, die du als Autor erzeugst, trägt automatisch ein dezentes internes Wasserzeichen mit deiner Kennung (`actor_id`), damit Entwürfe jederzeit eindeutig zuordenbar bleiben.
] <blk_544899f21f7d>





== Рабочее место с разделенным экраном в повседневной жизни <blk_ee15a2550bd4>





#dropcap-par[После открытия главы ваш экран разделится на две синхронизированные половины:] <blk_f047bb658d95>





1. *Kapitel-Navigation (links):* Zeigt alle `.typ`-Dateien deines Buches (`main.typ`, Vorwort, Kapitel). Ein gelber Punkt markiert ungespeicherte Änderungen.
2. *Typst-Quelltext-Editor (Mitte):* Hebt Überschriften, Auszeichnungen (`*fett*`, `_kursiv_`), Aufzählungen und Makros farblich hervor.
3. *Live-PDF-Vorschau (rechts):* Sobald du CTRL+S drückst, kompiliert das Buch-Objekt im Hintergrund seine Vorschau und mit CTRL-J zeigt es dir exakt die Seite auf der du gerade bist. <blk_60fd8e6770d8>





#figure(image("/images/author_split_screen.png", width: 95%), caption: "Рабочее место автора: слева — структурированный исходный текст в формате Typst, справа — непосредственно набранная страница книги.") <blk_767ec8f78095>





== Синхронизация предварительного просмотра PDF с редактором <blk_a52f1b5a9eae>





#dropcap-par[Bei langen Kapiteln verliert man leicht die Orientierung zwischen Manuskript und dem fertigen Umbruch. Deshalb sind Editor und PDF-Vorschau miteinander verbunden:] <blk_15d581cfa9da>





Klicke auf den Button "PDF-Seite" (oder drücke `Ctrl+J`). Die PDF-Vorschau scrollt sofort exakt auf die entsprechende Seite. <blk_431c5e663c54>





== Комфорт при наборе текста: настройка цветов и шрифтов <blk_3aaaed6193fe>





#dropcap-par[Jeder schreibt anders – und abends braucht das Auge andere Kontraste als am helllichten Tag. Über die Schaltfläche *Aa Darstellung* oben rechts passt du deinen Arbeitsplatz jederzeit live an:] <blk_cea56fff24af>





- *Farbschemata:* Wechsle mit einem Klick zwischen *Hell* (klares Papier), *Sepia* (warme, augenschonende Cremetöne für lange Schreibphasen) und *Dunkel* (kontrastreicher Dark Mode).
- *Schriftarten & Schriftgrössen:* Wähle deine bevorzugte Schreibschrift (z. B. *JetBrains Mono*, *Fira Code* oder System-Monospace) und stelle die Schriftgrösse stufenlos ein. Deine Einstellungen bleiben automatisch im Browser bzw. in der Desktop-App gespeichert. <blk_1600ae27de36>





#figure(image("/images/author_appearance.png", width: 70%), caption: "Индивидуальная настройка цветовой схемы (светлая, сепия, тёмная) и размера шрифта через меню «Оформление».") <blk_9d12d7b177ec>





== Описание без технических идентификаторов (типизация без меток) <blk_4012fc7d45f7>





#dropcap-par[Damit dein Buch später problemlos übersetzt und in EPUB, HTML oder Obsidian umgewandelt werden kann, brauchst du keine technischen Kennungen einzutippen. Schreibe einfach natürlichen Text:] <blk_725e3d0bcdec>





- Überschriften beginnen mit `=`, `==` oder `===`.
- Absätze werden durch eine Leerzeile getrennt.
- Fussnoten setzt du direkt an Ort und Stelle mit `#footnote[Dein Fussnotentext]`.
- Hervorgehobene Kästen (wie Tipps oder Zusammenfassungen) fügst du mit `#summary-box(title: "Titel")[Inhalt]` ein. <blk_3c645bef0f12>





Beim Speichern (`Ctrl+S`) prüft der eingebaute *Tree-sitter-Linter* dein Manuskript auf Syntaxfehler (etwa vergessene Klammern) und vergibt im Hintergrund unsichtbare, inhaltsbasierte Kennungen für die Übersetzung. So bleibt dein Quelltext sauber und lesbar wie ein Notizbuch#footnote[Falls du doch einmal einen festen Anker für Querverweise innerhalb des Buches benötigst, kannst du jederzeit ein eigenes Label wie `<kapitel:einfuehrung>` an eine Überschrift anfügen.]. <blk_3aa1de2d3981>





== Писать в автономном режиме и синхронизировать копии <blk_882ce787d104>





#dropcap-par[Поскольку ваш файл `.book` содержит все главы, изображения и шаблоны верстки, вы можете работать в самолёте или на писательском ретрите совершенно независимо от интернета:] <blk_a46e44bd1e03>





- *Speichern (`Ctrl+S`):* Prüft dein Kapitel mit dem eingebauten *Tree-sitter-Linter* auf Syntaxfehler und sichert deinen Stand in der `.book`-Datei.
- *Commit & Sync:* Sobald du wieder verbunden bist, fasst ein Klick auf *Commit & Sync* alle deine Änderungen als kompaktes Delta-Paket zusammen, legt es in die Ausgangswarteschlange (`Outbox`) für deine verbundenen Team-Kopien und holt gleichzeitig neue Übersetzungen oder Lektorats-Änderungen ab. <blk_b94f84f31133>
