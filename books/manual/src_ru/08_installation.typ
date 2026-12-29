#import "/lib/mod.typ": *





== Установка и системные требования <h1:installation:cl-numbered>





#meta-teaser[Как авторам, переводчикам, редакторам и издателям настроить Book-Flow на Windows, macOS и Linux за несколько минут.] <teaser:i18n>





#h3-cursive[Обязательные компоненты] <h2:inst-prereq>





#dropcap-par[Для локальной работы с Book-Flow в операционных системах Windows, macOS или Linux потребуются всего два инструмента:] <p:inst-1>





- *Typst CLI (ab v0.12):* Wird zum Kompilieren der Manuskripte in druckfertige PDF-Dokumente benötigt. Stelle sicher, dass der Befehl `typst` im Systempfad (`PATH`) verfügbar ist. <p:inst-list-1>





- *Python (ab 3.11) & Book-Flow:* Installiere das Paket direkt aus dem Projektverzeichnis per `uv tool install .` oder klassisch über `pip install -e .` in einer virtuellen Umgebung. Anschliessend stehen dir die Befehle `bookflow-book`, `bookflow` und `bookflow-shop` systemweit zur Verfügung. <p:inst-list-3>





#h3-cursive[Рекомендуемые дополнительные инструменты в зависимости от способа работы] <h2:inst-optional>





#dropcap-par[Book-Flow bringt bereits einen eigenen Editor, ein integriertes Übersetzungs-Studio (CAT) sowie einen PDF-Betrachter im Browser mit. Für die Arbeit im *Terminal-Cockpit (TUI)* oder mit externen CAT-Tools empfehlen sich folgende Ergänzungen:] <p:inst-opt-1>





- *Программа просмотра PDF-файлов с функцией автоматической перезагрузки для Terminal-Cockpit (`Ctrl+P`):* в Windows — *SumatraPDF* (`-reuse-instance`), в macOS — *Skim* (с включенной опцией *Проверять изменения в файлах*), а в Linux — *Zathura*, *Okular* или *Evince*. <p:inst-opt-list-1>





- *Внешние CAT-инструменты (необязательно):* Те, кто предпочитает выполнять перевод вне встроенной веб-студии, могут подключить любую программу, совместимую со стандартом XLIFF 1.2, например *OmegaT*, *Poedit* или *Weblate*, с помощью команд `bookflow-book xliff export` и `import`. <p:inst-opt-list-2>





#h3-cursive[Рекомендации по внешнему переводу с использованием OmegaT] <h2:omegat-tips>





#dropcap-par[Чтобы при переводе в OmegaT не были случайно изменены встроенные стили форматирования (`*жирный*`, `_курсив_`), фрагменты кода в обратных кавычках, а также внутренние ссылки на Typst, их следует защитить с помощью пользовательских тегов:] <p:ot-tags-1>





- *Указание путей в файле `omegat.project`:* Вместо того чтобы в Windows переходить по вложенным диалоговым окнам выбора файлов, параметры `<source_dir>` и `<target_dir>` можно указать непосредственно в файле `omegat.project`, когда программа OmegaT закрыта. <p:ot-paths-1>





- *Настройка защищённых тегов:* Откройте в OmegaT меню *Опции* -> *Настройки* -> *Обработка тегов* и введите следующее регулярное выражение в поле *Регулярное выражение для пользовательских тегов*: <p:ot-tags-2>





#layout-regex-box()





Achte beim Einfügen darauf, dass sich am Anfang und am Ende der Zeile kein versehentliches Leerzeichen befindet, und aktiviere die Checkbox *Übersetzte Tags dürfen anders angeordnet sein*. Lade das Projekt anschliessend mit `F5` neu. <p:ot-tags-3>
