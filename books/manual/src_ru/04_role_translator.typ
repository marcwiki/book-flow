#import "/lib/mod.typ": *





= Переводчик и редактор: многоязычие с «серийной памятью» <blk_2c772bc75293>





#dropcap-par[Как только вы откроете в *приложении Book-Flow* объект «Книга» или «Серия» и займете в нём роль *переводчика* (или *редактора*), ваше рабочее пространство немедленно адаптируется: редактирование исходного текста в Typst останется скрытым, а интерфейс перенаправит вас непосредственно к одобренным главам на вашем языке перевода.] <blk_35edcdb237ad>





== Общая память серии книг (Translation Memory) <blk_711e24654c49>





#dropcap-par[In Book-Flow wird kein Satz zweimal übersetzt. Jedes Buch – und über die gemeinsame Serien-Kennung (`series_id`) sogar eine ganze *Buch-Serie* – ist mit einer zentralen Übersetzungsdatenbank verbunden:] <blk_b43c1009f0ab>





- *Точные совпадения (100 % совпадение):* если фраза или термин уже были переведены в другом месте книги или в одном из предыдущих томов серии, перевод автоматически переносится. <blk_d8426571dc22>





- *Похожие формулировки (нечеткое совпадение):* Когда вы нажимаете на какой-либо фрагмент, встроенная система поиска по схожести (*SQLite FTS5 + RapidFuzz*) просматривает всю базу данных сериала и отображает наиболее подходящие результаты с указанием процента совпадения. <blk_0001d6d8acfd>





- *Вложенный контент без «салата» из тегов:* сноски (`#footnote[{0}]`) или выделенные блоки автоматически выделяются в отдельные, упорядоченные подсегменты и после перевода без потерь вновь вставляются точно в нужное место в предложении. <blk_409b99eb5280>





#summary-box(title: "Защита от неточных переводов", _type: "info")[
  Поскольку каждый сегмент идентифицируется по собственному текстовому содержанию, все ранее выполненные переводы сохраняются, даже если автор в начале текста вставляет новые абзацы или меняет порядок глав.
] <blk_4546adbd128e>





== Готовность к работе за считанные секунды: приглашение и мастер первого запуска <blk_65817d01c7c9>





#dropcap-par[Если создатель или издатель предложит вам выполнить перевод, вы получите по электронной почте персональную копию файла `.book`, которая уже будет настроена с учётом вашего имени, адреса электронной почты и языка перевода:] <blk_2c07214fc580>





1. *Öffnen:* Starte `bookflow-book gui mein_buch_fuer_uebersetzer.book` (oder `bookflow-book translator ...`).
2. *Einmalige Sync-Einrichtung:* Beim allerersten Öffnen fragt ein kurzer Assistent nach dem gemeinsamen Sync-Ordner oder der Server-Adresse der einladenden Person. Danach ist deine Kopie dauerhaft verbunden.
3. *Satz für Satz übersetzen:* Im Reiter *Translator Studio (CAT)* wählst du das Kapitel, übersetzt Segment für Segment mit Unterstützung durch dein lokales Translation Memory (`Ctrl+S` zum Speichern) und sendest deine fertige Arbeit per *Commit & Sync* zurück. <blk_a1a8557fddcb>





== Два способа перевода: встроенная среда CAT Studio или внешний инструмент XLIFF <blk_74426ef6901a>





#dropcap-par[Book-Flow не навязывает переводчикам какой-либо конкретный инструмент, а поддерживает два равноценных способа работы:] <blk_dce0978d213f>





1. *Integriertes CAT-Studio (GUI & Terminal):*
   Du arbeitest direkt in Book-Flow. Oben steht der Originalsatz, darunter dein Eingabefeld und die prozentualen Fuzzy-Treffer aus dem Translation Memory zur Übernahme per Klick. Jede Speicherung aktualisiert sofort die eingebettete zweisprachige XLIFF-Datei (`i18n/target_<sprache>/`) in deiner `.book`-Kopie.
2. *Externes CAT-Werkzeug (z. B. OmegaT) über XLIFF 1.2:*
   Da Book-Flow intern direkt standardisierte `.xlf`-Dateien im `.book`-Archiv führt, kannst du diese bei grossen Projekten auch in deinem gewohnten CAT-Programm bearbeiten und anschliessend per *Commit & Sync* zurückspielen. <blk_7d3e2c390cd0>





- *Экспорт файлов XLIFF 1.2 для OmegaT из пакета `.book`*: <blk_dfcb8f279dab>





`bookflow-book xliff export manual.book --target-lang en --out ./omegat_en/` <blk_236c190656c5>





- *Импорт переведённых файлов XLIFF обратно в пакет `.book`*: <blk_7c2f34226fbc>





`bookflow-book xliff import manual.book ./omegat_en/ --target-lang en` <blk_61b0b7ff7426>





Если в исходном тексте что-либо изменилось, достаточно повторно экспортировать файлы XLIFF 1.2, перевести новые или измененные фрагменты, а затем снова импортировать переведенные файлы XLIFF. <blk_4d259bec9cd8>







== Точка зрения редактора (проверка и утверждение) <blk_ce85e397182c>





#dropcap-par[Der *Lektor* bildet die Brücke zwischen Autor, Übersetzern und Verleger. Je nach Zuweisung im Buch-Objekt prüft er entweder das Originalmanuskript oder die fertigen Zielsprachen:] <blk_63dcf5fe19ea>





- *Korrekturhinweise abhaken:* Lektoren hinterlassen ihre Änderungsvorschläge direkt am Absatz oder Übersetzungssegment. Nach der Einarbeitung durch Autor oder Übersetzer wird der Hinweis als erledigt markiert (und lässt sich bei Bedarf jederzeit wieder öffnen). <blk_19889327a85f>





- *Работа без конфликтов:* поскольку авторы работают с исходным текстом, а переводчики и корректоры — с языковыми сегментами, эти роли не мешают друг другу — изменения безупречно синхронизируются при каждой синхронизации. <blk_aa8a3eda33cb>
