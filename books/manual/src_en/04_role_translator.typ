#import "/lib/mod.typ": *





= Translator & Editor: Multilingualism with a "Series Memory" <blk_2c772bc75293>





#dropcap-par[As soon as you open a book or series object in the *Book Flow app* and have the role of *Translator* (or *Editor*) within it, your workspace adjusts immediately: Editing the source text in Typst remains hidden, and the interface takes you directly to the approved chapters in your target language.] <blk_35edcdb237ad>





== The Translation Memory for the Book Series <blk_711e24654c49>





#dropcap-par[In Book-Flow wird kein Satz zweimal übersetzt. Jedes Buch – und über die gemeinsame Serien-Kennung (`series_id`) sogar eine ganze *Buch-Serie* – ist mit einer zentralen Übersetzungsdatenbank verbunden:] <blk_b43c1009f0ab>





- *Exact matches (100% match):* If a phrase or technical term has already been translated elsewhere in the book or in a previous volume of the series, the translation is automatically adopted. <blk_d8426571dc22>





- *Similar Phrases (Fuzzy Matches):* As you click on a segment, the built-in similarity search (*SQLite FTS5 + RapidFuzz*) scans the entire series database and displays the best matches, including the percentage match. <blk_0001d6d8acfd>





- *Nested content without a jumble of tags:* Footnotes (`#footnote[{0}]`) or highlighted boxes are automatically extracted as separate, clean sub-segments and, after translation, reinserted exactly where they belong in the sentence without any loss of information. <blk_409b99eb5280>





#summary-box(title: "Protection Against Misaligned Translations", _type: "info")[
  Since each segment is identified by its own text content, all previous translations are preserved, even if the author inserts new paragraphs at the beginning or rearranges chapters.
] <blk_4546adbd128e>





== Ready to Go in Seconds: Invitation & First-Run Wizard <blk_65817d01c7c9>





#dropcap-par[If an author or publisher invites you to translate a book, you'll receive a personalized `.book` copy via email that's already customized with your name, email address, and target language:] <blk_2c07214fc580>





1. *Öffnen:* Starte `bookflow-book gui mein_buch_fuer_uebersetzer.book` (oder `bookflow-book translator ...`).
2. *Einmalige Sync-Einrichtung:* Beim allerersten Öffnen fragt ein kurzer Assistent nach dem gemeinsamen Sync-Ordner oder der Server-Adresse der einladenden Person. Danach ist deine Kopie dauerhaft verbunden.
3. *Satz für Satz übersetzen:* Im Reiter *Translator Studio (CAT)* wählst du das Kapitel, übersetzt Segment für Segment mit Unterstützung durch dein lokales Translation Memory (`Ctrl+S` zum Speichern) und sendest deine fertige Arbeit per *Commit & Sync* zurück. <blk_a1a8557fddcb>





== Two Ways to Translate: Integrated CAT Studio or an External XLIFF Tool <blk_74426ef6901a>





#dropcap-par[Book-Flow does not force translators to use a single tool, but rather supports two equally valid workflows:] <blk_dce0978d213f>





1. *Integriertes CAT-Studio (GUI & Terminal):*
   Du arbeitest direkt in Book-Flow. Oben steht der Originalsatz, darunter dein Eingabefeld und die prozentualen Fuzzy-Treffer aus dem Translation Memory zur Übernahme per Klick. Jede Speicherung aktualisiert sofort die eingebettete zweisprachige XLIFF-Datei (`i18n/target_<sprache>/`) in deiner `.book`-Kopie.
2. *Externes CAT-Werkzeug (z. B. OmegaT) über XLIFF 1.2:*
   Da Book-Flow intern direkt standardisierte `.xlf`-Dateien im `.book`-Archiv führt, kannst du diese bei grossen Projekten auch in deinem gewohnten CAT-Programm bearbeiten und anschliessend per *Commit & Sync* zurückspielen. <blk_7d3e2c390cd0>





- *Export XLIFF 1.2 files for OmegaT from the `.book` package*: <blk_dfcb8f279dab>





`bookflow-book xliff export manual.book --target-lang en --out ./omegat_en/` <blk_236c190656c5>





- *Restore translated XLIFF files back to the `.book` package*: <blk_7c2f34226fbc>





`bookflow-book xliff import manual.book ./omegat_en/ --target-lang en` <blk_61b0b7ff7426>





If something has changed in the original, simply export the XLIFF 1.2 files again, translate the new or modified content, and then import the translated XLIFF files back into the system. <blk_4d259bec9cd8>







== The Editor's Perspective (Review & Approval) <blk_ce85e397182c>





#dropcap-par[Der *Lektor* bildet die Brücke zwischen Autor, Übersetzern und Verleger. Je nach Zuweisung im Buch-Objekt prüft er entweder das Originalmanuskript oder die fertigen Zielsprachen:] <blk_63dcf5fe19ea>





- *Korrekturhinweise abhaken:* Lektoren hinterlassen ihre Änderungsvorschläge direkt am Absatz oder Übersetzungssegment. Nach der Einarbeitung durch Autor oder Übersetzer wird der Hinweis als erledigt markiert (und lässt sich bei Bedarf jederzeit wieder öffnen). <blk_19889327a85f>





- *Conflict-free workflow:* Because authors work on the original text while translators and editors work on the language segments, the roles do not interfere with one another—changes are seamlessly integrated with each synchronization. <blk_aa8a3eda33cb>
