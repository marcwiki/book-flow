#import "/lib/mod.typ": *





= The Vision: Two Objects, One Application <blk_0cf402cda4d5>





#dropcap-par[Today, books are usually produced through a fragmented workflow: Authors write in a word processor; typesetters laboriously copy the text into a layout program; translators receive fragile, disjointed export files; and, in the end, external platforms handle the sales—complete with high fees and technical copy protection locks.] <blk_65996bd16def>





*Book-Flow* replaces this chain with a clear, streamlined model consisting of *two separate domain objects* and *a single application* for all stakeholders. <blk_b0009ce03956>





#summary-box(title: "The Mission Statement in One Sentence")[
  In Book-Flow, the *book* (or *book series*) and the *bookstore* exist as independent objects—managed by a single application that automatically adapts to the respective user’s role when a book is opened.
] <blk_89e830baaf04>





== Two distinct entities with clear boundaries <blk_2d3097aec496>





#dropcap-par[Instead of mixing content, rights, design, and sales, Book-Flow clearly separates these responsibilities:] <blk_8cf0cb321ec8>





1. *Das Buch- / Buch-Serie-Objekt (Das lebendige Werk):*
   Ein Buch – oder eine ganze Buch-Serie mit gemeinsamen Autoren und einem geteilten Translation Memory – ist ein autonomes, geschütztes digitales Bündel. Es kennt seine *Urheber*, *Autoren*, *Übersetzer*, *Lektoren* und *Verleger*. Es kennt seine verteilten Kopien auf verschiedenen Rechnern und synchronisiert sich laufend mit ihnen. Vor allem aber kann es sich *selbst* in jedes gewünschte Zielformat verwandeln – vom druckfertigen Buch inklusive Print-on-Demand-Umschlag bis hin zu EPUB, HTML, Obsidian-Vault und personalisierten Käufer-Ausgaben mit Wasserzeichen. <blk_8f82b56c9a8f>





2. *Das Buchshop-Objekt (Das Schaufenster & der Vertrieb):*
   Der Buchshop verwaltet beliebige Buch- und Serien-Objekte für den Verkauf, kümmert sich um Preise, Währungen, Bezahlung (z. B. per Karte oder TWINT) und das persönliche Bücherregal der Leser. Dabei bleibt der Shop bewusst frei von technischem Ballast: *Er hat keine Ahnung von Typst, Übersetzungen oder Satzformaten.* Wenn ein Käufer ein Buch herunterlädt, beauftragt der Shop schlicht das Buch-Objekt, sich für diesen Käufer in der gewünschten Sprache und Ausgabe darzustellen. <blk_32b64cd1f1a8>





== An Application – Role-Based Perspectives <blk_bd1bc0cacb55>





#dropcap-par[Niemand muss zwischen verschiedenen Programmen wechseln. Ob im Webbrowser oder offline in der Desktop-App: Alle Beteiligten öffnen *dieselbe Book-Flow-Applikation* und wählen ein Buch- oder Serien-Objekt aus.] <blk_58a84ac5f572>





As soon as the book is opened, the interface hides everything that is not required for the logged-in user's role in *this specific book*: <blk_e871a018a96f>





- *Der Urheber* sieht die Rechte- und Rollenverwaltung direkt am Buch und entscheidet, wer mitarbeiten, übersetzen oder veröffentlichen darf.
- *Der Autor* sieht den Typst-Editor, die Live-PDF-Vorschau und die Synchronisation seiner lokalen Kopien.
- *Der Übersetzer* sieht ausschliesslich die freigegebenen Kapitel in seiner Zielsprache sowie das gemeinsame Translation Memory der Buch-Serie.
- *Der Lektor* sieht Text und Übersetzungen im Prüf- und Freigabemodus.
- *Der Verleger* steuert die Veröffentlichung, den Print-on-Demand-Druck und die Anbindung an ein oder mehrere Buchshop-Objekte. <blk_0cd86fd86409>





Anyone who fulfills multiple roles at the same time—such as a self-publisher, who is the creator, author, and publisher all in one—seamlessly gains access to the combined tools of those roles. <blk_998707733bad>





== A Decentralized Initiative in a Protected Environment <blk_4decc28b7350>





#dropcap-par[Copyrighted works should not be able to be copied online without restriction, as is the case with open-source code—at the same time, authors, translators, and editors should be able to work on their own initiative, even without a constant Internet connection.] <blk_1b7b3287352a>





Book-Flow löst diesen scheinbaren Widerspruch durch *geschützte, rollengetrennte Werk-Bündel*:
- Jede Rolle bearbeitet ihren eigenen Zuständigkeitsbereich (Originaltext vs. Zielsprachen vs. Lektorats-Status), sodass Änderungen beim Synchronisieren kollisionsfrei zusammenfliessen.
- Beiträge sind ihrem Verfasser eindeutig zugeordnet, während das Werk nach aussen hin unter der Kontrolle seines Urhebers bleibt. <blk_333ebfcabf02>
