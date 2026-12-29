#import "/lib/mod.typ": *





= Концепция: два объекта, одно приложение <blk_0cf402cda4d5>





#dropcap-par[Сегодня книги, как правило, создаются в рамках фрагментированной цепочки инструментов: авторы пишут в текстовом редакторе, верстальщики с трудом копируют текст в программу верстки, переводчики получают неустойчивые файлы экспорта, лишенные контекста, а в конце концов продажей занимаются сторонние платформы — с высокими комиссиями и техническими ограничениями в виде защиты от копирования.] <blk_65996bd16def>





*Book-Flow* заменяет эту цепочку чёткой и эффективной моделью, состоящей из *двух отдельных доменных объектов* и *единого приложения* для всех участников процесса. <blk_b0009ce03956>





#summary-box(title: "Основная идея в одном предложении")[
  В Book-Flow *книга* (или *серия книг*) и *книжный магазин* существуют как самостоятельные объекты — управление ими осуществляется с помощью единого приложения, которое при открытии книги автоматически адаптируется к роли конкретного пользователя.
] <blk_89e830baaf04>





== Два суверенных объекта с чётко очерченными границами <blk_2d3097aec496>





#dropcap-par[Вместо того чтобы смешивать между собой контент, права, оформление и торговлю, Book-Flow четко разделяет сферы ответственности:] <blk_8cf0cb321ec8>





1. *Das Buch- / Buch-Serie-Objekt (Das lebendige Werk):*
   Ein Buch – oder eine ganze Buch-Serie mit gemeinsamen Autoren und einem geteilten Translation Memory – ist ein autonomes, geschütztes digitales Bündel. Es kennt seine *Urheber*, *Autoren*, *Übersetzer*, *Lektoren* und *Verleger*. Es kennt seine verteilten Kopien auf verschiedenen Rechnern und synchronisiert sich laufend mit ihnen. Vor allem aber kann es sich *selbst* in jedes gewünschte Zielformat verwandeln – vom druckfertigen Buch inklusive Print-on-Demand-Umschlag bis hin zu EPUB, HTML, Obsidian-Vault und personalisierten Käufer-Ausgaben mit Wasserzeichen. <blk_8f82b56c9a8f>





2. *Das Buchshop-Objekt (Das Schaufenster & der Vertrieb):*
   Der Buchshop verwaltet beliebige Buch- und Serien-Objekte für den Verkauf, kümmert sich um Preise, Währungen, Bezahlung (z. B. per Karte oder TWINT) und das persönliche Bücherregal der Leser. Dabei bleibt der Shop bewusst frei von technischem Ballast: *Er hat keine Ahnung von Typst, Übersetzungen oder Satzformaten.* Wenn ein Käufer ein Buch herunterlädt, beauftragt der Shop schlicht das Buch-Objekt, sich für diesen Käufer in der gewünschten Sprache und Ausgabe darzustellen. <blk_32b64cd1f1a8>





== Приложение — точки зрения в зависимости от роли <blk_bd1bc0cacb55>





#dropcap-par[Niemand muss zwischen verschiedenen Programmen wechseln. Ob im Webbrowser oder offline in der Desktop-App: Alle Beteiligten öffnen *dieselbe Book-Flow-Applikation* und wählen ein Buch- oder Serien-Objekt aus.] <blk_58a84ac5f572>





Как только книга открывается, интерфейс скрывает всё, что не требуется для роли авторизованного пользователя в *этой конкретной книге*: <blk_e871a018a96f>





- *Der Urheber* sieht die Rechte- und Rollenverwaltung direkt am Buch und entscheidet, wer mitarbeiten, übersetzen oder veröffentlichen darf.
- *Der Autor* sieht den Typst-Editor, die Live-PDF-Vorschau und die Synchronisation seiner lokalen Kopien.
- *Der Übersetzer* sieht ausschliesslich die freigegebenen Kapitel in seiner Zielsprache sowie das gemeinsame Translation Memory der Buch-Serie.
- *Der Lektor* sieht Text und Übersetzungen im Prüf- und Freigabemodus.
- *Der Verleger* steuert die Veröffentlichung, den Print-on-Demand-Druck und die Anbindung an ein oder mehrere Buchshop-Objekte. <blk_0cd86fd86409>





Тот, кто одновременно выполняет несколько ролей — например, в качестве самоиздателя, который объединяет в себе функции Создателя, автора и издателя, — получает в своем распоряжении именно те инструменты, которые необходимы для выполнения всех этих ролей. <blk_998707733bad>





== Децентрализованная инициатива в контролируемой среде <blk_4decc28b7350>





#dropcap-par[Произведения, защищённые авторским правом, не должны копироваться в сети без контроля, как открытый исходный код; в то же время авторы, переводчики и редакторы должны иметь возможность работать по собственной инициативе и даже без постоянного подключения к Интернету.] <blk_1b7b3287352a>





Book-Flow löst diesen scheinbaren Widerspruch durch *geschützte, rollengetrennte Werk-Bündel*:
- Jede Rolle bearbeitet ihren eigenen Zuständigkeitsbereich (Originaltext vs. Zielsprachen vs. Lektorats-Status), sodass Änderungen beim Synchronisieren kollisionsfrei zusammenfliessen.
- Beiträge sind ihrem Verfasser eindeutig zugeordnet, während das Werk nach aussen hin unter der Kontrolle seines Urhebers bleibt. <blk_333ebfcabf02>
