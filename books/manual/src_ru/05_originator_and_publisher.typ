#import "/lib/mod.typ": *





= Создатели, издатели и независимый книжный магазин <blk_8afc0c964d27>





#dropcap-par[Während Autoren, Übersetzer und Lektoren am Inhalt und an den Sprachfassungen arbeiten, steuern *Urheber* und *Verleger* die Rechte am Werk, die Drucklegung und den Vertrieb. Genau hier greift die strikte Trennung zwischen dem *Buch-Objekt* und dem *Buchshop-Objekt*.] <blk_29b539093cbd>





== Создатель: Суверенитет, приглашение 1:1 и расторжение договора <blk_5d61b673e24b>





#dropcap-par[Der *Urheber (Originator)* ist die oberste Instanz jedes Buch-Objekts. Im Reiter *Governance & Sync* (bzw. *Berechtigungen*) steuert er den gesamten Lebenszyklus der Zusammenarbeit:] <blk_27feafc1baf2>





- *Einladen & `.book` exportieren:* Mit wenigen Klicks vergibt der Urheber Rollen (`author`, `publisher`, `translator`, `editor`) sowie erlaubte Sprachen und exportiert eine persönliche `.book`-Kopie zum Versand per E-Mail.
- *Delegation steuern:* Er entscheidet, ob ein Verleger selbstständig weitere Übersetzer für seine Sprachen einladen darf (`can_delegate`). Fremde Sprachen oder die Rolle des Urhebers bleiben dabei strikt geschützt.
- *Zugang entziehen (Offboarding / Revocation):* Endet eine Zusammenarbeit oder wird ein Auftrag gekündigt, entzieht der Urheber (oder ein berechtigter Verleger für seine Sprache) der betreffenden Person mit einem Klick auf *Revoke / Offboard* (`bookflow-book revoke`) die Rechte. Book-Flow protokolliert den Vorgang revisionssicher in `governance/revoked.json`, kappt sofort die ausgehende Sync-Warteschlange und weist künftige Änderungen dieser Kopie automatisch ab. <blk_242f1077c49b>





== Издатель: готовность к выходу на рынок, печать по требованию и интеграция с интернет-магазином <blk_309a241ba25f>





#dropcap-par[Как только книга проходит утверждение по содержанию и языку, *издатель (Publisher)* берет на себя производство и организацию дистрибуции:] <blk_d1dd950081bc>





1. *Geschützte Druckproduktion (Print-on-Demand):* Ausschliesslich *Urheber* und *Verleger* besitzen die Berechtigung, druckfertige *Print-on-Demand*-Ausgaben (`--format pod`) inklusive dynamisch berechnetem Buchrücken zu erzeugen. Übersetzer oder Lektoren können zwar jederzeit Lese-PDFs zur Prüfung erstellen, jedoch keine offenen Druckvorlagen ausleiten.
2. *Buchshop-Objekt anbinden (`bookflow-shop`):* Der Verleger legt die fertigen `.book`-Archive in das Verzeichnis des eigenständigen *Buchshops*. Preise und Währungen (z. B. CHF oder EUR) liest der Shop direkt aus der Buchkonfiguration.
3. *Aufträge überwachen (`bookflow-queue`):* Im Server-Betrieb behält der Verleger alle digitalen Auslieferungen und Druckaufträge (Gelato für die Schweiz, Lulu weltweit) im Blick und kann fehlgeschlagene Aufträge jederzeit neu anstossen. <blk_97c6e5bdd9d6>





#figure(image("/images/publisher_cockpit.png", width: 95%), caption: "Панель управления издателя: управление правами доступа к книгам.") <blk_869446e4b6e9>





#figure(image("/images/fulfillment_and_print_on_demand_jobs.png", width: 95%), caption: "Панель управления издателя: мониторинг очереди выполнения заказов и печати по требованию.") <blk_53f1c51dd0e6>





== Книжный магазин и личная книжная полка клиента <blk_e95fe3003303>





#dropcap-par[Der *Buchshop* (`bookflow-shop`) läuft als eigenständige, schlanke Web-Anwendung ohne jeglichen Typst-Ballast. Er präsentiert die freigegebenen Buch- und Serien-Editionen, wickelt Käufe über *Stripe* (z. B. Kreditkarte oder TWINT) ab und stellt Käufern ihr persönliches *Kunden-Bücherregal* bereit.] <blk_088c6dd32539>





#summary-box(title: "Индивидуальная доставка без ограничений DRM", _type: "info")[
  Klickt ein Leser in seinem Bücherregal auf *Download PDF*, ruft der Shop das `.book`-Objekt auf. Dieses erzeugt innerhalb einer Sekunde eine frische Ausgabe mit einem dezenten, persönlichen Exlibris-Wasserzeichen (Name und Bestellnummer des Käufers) – ganz ohne lästige Kopierschutz-Software.
] <blk_8b260e238b2a>





#figure(image("/images/shop_and_library.png", width: 95%), caption: "Прямые продажи без посредников: общедоступный книжный магазин (/shop) и личная книжная полка клиента (/library) с водяными знаками, создаваемыми по запросу.") <blk_980f1f005ebd>





== Перспективы <blk_6704ae4f1580>





=== От руководства к следующему этапу развития <blk_7eb496a1b133>





#dropcap-par[Mit den Kapiteln 1 bis 5 ist das Gesamtbild von Book-Flow vollständig beschrieben: Zwei souveräne Objekte (*Buch* und *Buchshop*), eine einheitliche Applikation für alle Rollen und ein durchgängiger Fluss vom ersten Satz bis zum Leser. In den abschliessenden Referenzkapiteln folgen die technische Einrichtung (inklusive Self-Hosting auf Ubuntu mit Docker und Caddy) sowie die Übersicht aller Typst- und Kommandozeilen-Werkzeuge.] <blk_e75567e14790>





=== Перспективы: криптографическая защита цепочки Team <blk_50265d3f792d>





#dropcap-par[В то время как Book-Flow v2.0 уже обеспечивает защиту от непреднамеренных изменений и неконтролируемой передачи данных благодаря разделению полномочий по ролям (`team.json`), строгой проверке путей доступа и автоматической проставке водяных знаков с указанием автора, в будущем этап развития без центрального сервера позволит математически обеспечить безопасность той же децентрализованной модели с помощью *криптографии с открытым ключом*:] <blk_2b7b517e987d>





- *Signierte Governance (`Ed25519`):* Jeder Akteur erzeugt lokal ein persönliches Schlüsselpaar. Der Urheber (`originator`) hinterlegt die öffentlichen Schlüssel der Teammitglieder in `governance/team.json` und signiert diese Datei mit seinem eigenen privaten Schlüssel. Eine eigenmächtige Änderung der Rollenrechte innerhalb des `.book`-Archivs wird damit ausgeschlossen. <blk_6a7b017d662a>





- *Signierte Delta-Pakete:* Jedes beim *Commit & Sync* erzeugte Delta-Paket (`delta_<id>.zip`) wird vom Absender signiert. Beim Einlesen prüft `LivingBook` zuerst die kryptografische Signatur gegen den öffentlichen Schlüssel in `team.json` und erst danach die rollenbasierten Dateirechte. <blk_9620f7e65f59>





- *Empfänger-Verschlüsselung für vertrauliche Manuskripte (`X25519` / `age`):* Kapitel und Übersetzungsdateien können im `.book`-Container zusätzlich für die öffentlichen Schlüssel der aktiven Teammitglieder verschlüsselt werden. Beim Offboarding (`revoke_actor`) wird der Schlüssel des ausgeschiedenen Mitglieds entfernt, sodass künftige Inhalte nur noch für das aktive Team lesbar sind. <blk_16f22f6b5591>





#summary-box(title: "Децентрализованный принцип «нулевого доверия»:")[Все проверки подписей и расшифровка осуществляются полностью локально и в автономном режиме — таким образом, Book-Flow не зависит от постоянного подключения к серверу даже при самых высоких требованиях к безопасности.] <box:crypto-outlook>






