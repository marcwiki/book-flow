#import "/lib/mod.typ": *





= Часть II: Техническое руководство и эксплуатация сервера <sec_tech_reference>





#dropcap-par[Следующие главы предназначены для системных администраторов, верстальщиков и разработчиков, которые используют Book-Flow на собственном сервере, создают собственные макеты Typst или желают автоматизировать работу инструментов командной строки. <p_tech_ref_intro>] <blk_649c6cdef70d>





== Создание архива `.book` и файла `config.yaml` <blk_2fef9abd682a>





#dropcap-par[Файл `.book` представляет собой ZIP-архив, соответствующий стандартам, в котором в одном переносимом файле объединены рукописи, шаблоны, изображения, переводы, комментарии редакторов и метаданные управления:] <blk_e7b5effb41bf>





- `manifest.json`: идентификатор книги, версия, временная метка, контрольные суммы файлов (`SHA-256`), а также узлы-партнеры, на которые подписаны пользователи, для децентрализованной синхронизации дельта-данных. <blk_de9760c721e2>





- `config.yaml`: централизованная настройка книг и интернет-магазина (названия книг, исходный язык, языки перевода, цена в раппенах/центах, валюта, параметры печати по требованию, а также правила сегментации SRX). <blk_0bb6280e302f>





- `typst/src_<lang>/`: исходные файлы глав, включая файл `main.typ`, на исходном языке. <blk_7ca776ad3b3d>





- `typst/lib/`: Общая библиотека макросов Typst (`/lib/mod.typ`) и таблицы стилей CSS для форматов EPUB/HTML. <blk_776843a527e3>





- `typst/images/`: Все встроенные изображения и обложки. <blk_642e9c8e9303>





- `i18n/target_<lang>/`: стандартизированные файлы XLIFF 1.2 (`*.xlf`) по главам и целевым языкам, включая статус утверждения (`translated` / `approved`). <blk_c0a7b3ce4c6b>





- `review/comments.json`: Normalisierte Lektorats-Kommentare für Originaltext und Übersetzungen. <blk_33bad6ff135f>





- `governance/team.json` и `governance/revoked.json`: права доступа по ролям и языкам всех участников, а также список отозванных прав для ушедших участников. <blk_cd9d4dacc17f>





#h3-cursive[Сжатие и распаковка (`pack` и `unpack`)] <blk_476dc7c97f41>





Für die Integration in bestehende Git-Repositories oder Build-Pipelines stehen zwei Gegenstücke zur Verfügung: <blk_6dd0483c936d>





- *Buchordner in ein `.book`-Paket packen:* `bookflow-book pack books/manual --out out/manual.book` <blk_7b1b7082c118>





- *Распакуйте пакет `.book` обратно в папку проекта (только для `originator` и `publisher`):* `bookflow-book unpack out/manual.book --out books/manual` <blk_cdcfa8f1f973>





#summary-box(title: "Примечание относительно контроля доступа:")[Der Befehl `unpack` prüft vor dem Entpacken die Rolle des ausführenden Akteurs in `governance/team.json`. In einer künftigen Ausbaustufe (`v2.1`) wird dieser Schutz durch Empfänger-Verschlüsselung zusätzlich auf Dateisystemebene abgesichert.] <blk_2d460d0c2ebd>





== Begleitdateien im Arbeitsordner: `.queue` und buchübergreifendes TM <blk_7f0e2bec0ac1>





#dropcap-par[Помимо самого файла `.book`, Book-Flow при необходимости создаёт в рабочем каталоге два сопутствующих артефакта, которые обеспечивают децентрализованный обмен и повторное использование переводов:] <blk_f9456eabeb73>





- *Outbox- & Sync-Warteschlange (`<buch>.queue/`):* Sobald ein Teammitglied Änderungen per *Commit & Sync* freigibt, erzeugt `LivingBook` kompakte Delta-Pakete (`delta_<id>.zip`) und legt sie in einer eigenen Warteschlange pro Empfänger-Node ab. Ist ein Peer gerade offline, bleiben die Deltas lokal in `<buch>.queue/` gepuffert und werden beim nächsten Verbindungsaufbau automatisch zugestellt und danach bereinigt. <blk_c7238a6c15fc>





- *Общая для всех книг память переводов (`*.tm.sqlite3`):* Все переведённые предложения сохраняются в локальной базе данных SQLite — раздельно по сегментам, относящимся к конкретным книгам (`book_translations`), и в общем хранилище языковых пар (`tm_entries`). <blk_4464cd7b6d8e>





#h3-cursive[Как работает межкнижная память переводов] <blk_58976ca593bb>





Если вы ведёте серию книг или несколько руководств в одной рабочей папке, все книги будут использовать одну и ту же базу данных TM (или импортировать существующие файлы `.tm.sqlite3`): <blk_55427bc77b4c>





- *100-%-Exact-Matches über Buchgrenzen hinweg:* Wiederkehrende UI-Begriffe, Rechtshinweise, Sicherheitswarnungen oder Fachbegriffe aus Band 1 erscheinen beim Öffnen von Band 2 im *Translator Studio* automatisch als sofort übernehmbare 100-%-Treffer.
- *Fuzzy-Matches für ähnliche Sätze:* Wurde ein Satz leicht abgewandelt (z. B. neuer Produktname oder geänderte Versionsnummer), schlägt das TM automatisch die ähnlichsten bisherigen Übersetzungen inklusive Ähnlichkeitswert vor.
- *Autarke Weitergabe im `.book`-Paket:* Beim Speichern exportiert das *Translator Studio* die fertigen Übersetzungen zusätzlich als standardisierte XLIFF-1.2-Dateien direkt in das `.book`-Archiv (`i18n/target_<lang>/*.xlf`). So kann jedes Teammitglied das Buch auf einem anderen Rechner öffnen, ohne dass die `.tm.sqlite3`-Datei zwingend mitkopiert werden muss. <blk_2a47c3cb3b5b>




