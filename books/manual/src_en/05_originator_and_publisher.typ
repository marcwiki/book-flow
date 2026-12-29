#import "/lib/mod.typ": *





= Authors, Publishers, and the Decoupled Bookstore <blk_8afc0c964d27>





#dropcap-par[Während Autoren, Übersetzer und Lektoren am Inhalt und an den Sprachfassungen arbeiten, steuern *Urheber* und *Verleger* die Rechte am Werk, die Drucklegung und den Vertrieb. Genau hier greift die strikte Trennung zwischen dem *Buch-Objekt* und dem *Buchshop-Objekt*.] <blk_29b539093cbd>





== The Originator: Sovereignty, 1:1 Invitation & Termination <blk_5d61b673e24b>





#dropcap-par[Der *Urheber (Originator)* ist die oberste Instanz jedes Buch-Objekts. Im Reiter *Governance & Sync* (bzw. *Berechtigungen*) steuert er den gesamten Lebenszyklus der Zusammenarbeit:] <blk_27feafc1baf2>





- *Einladen & `.book` exportieren:* Mit wenigen Klicks vergibt der Urheber Rollen (`author`, `publisher`, `translator`, `editor`) sowie erlaubte Sprachen und exportiert eine persönliche `.book`-Kopie zum Versand per E-Mail.
- *Delegation steuern:* Er entscheidet, ob ein Verleger selbstständig weitere Übersetzer für seine Sprachen einladen darf (`can_delegate`). Fremde Sprachen oder die Rolle des Urhebers bleiben dabei strikt geschützt.
- *Zugang entziehen (Offboarding / Revocation):* Endet eine Zusammenarbeit oder wird ein Auftrag gekündigt, entzieht der Urheber (oder ein berechtigter Verleger für seine Sprache) der betreffenden Person mit einem Klick auf *Revoke / Offboard* (`bookflow-book revoke`) die Rechte. Book-Flow protokolliert den Vorgang revisionssicher in `governance/revoked.json`, kappt sofort die ausgehende Sync-Warteschlange und weist künftige Änderungen dieser Kopie automatisch ab. <blk_242f1077c49b>





== The Publisher: Market Readiness, Print-on-Demand, and Store Integration <blk_309a241ba25f>





#dropcap-par[Once a book has been approved in terms of content and language, the *publisher* takes over production and coordinates distribution:] <blk_d1dd950081bc>





1. *Geschützte Druckproduktion (Print-on-Demand):* Ausschliesslich *Urheber* und *Verleger* besitzen die Berechtigung, druckfertige *Print-on-Demand*-Ausgaben (`--format pod`) inklusive dynamisch berechnetem Buchrücken zu erzeugen. Übersetzer oder Lektoren können zwar jederzeit Lese-PDFs zur Prüfung erstellen, jedoch keine offenen Druckvorlagen ausleiten.
2. *Buchshop-Objekt anbinden (`bookflow-shop`):* Der Verleger legt die fertigen `.book`-Archive in das Verzeichnis des eigenständigen *Buchshops*. Preise und Währungen (z. B. CHF oder EUR) liest der Shop direkt aus der Buchkonfiguration.
3. *Aufträge überwachen (`bookflow-queue`):* Im Server-Betrieb behält der Verleger alle digitalen Auslieferungen und Druckaufträge (Gelato für die Schweiz, Lulu weltweit) im Blick und kann fehlgeschlagene Aufträge jederzeit neu anstossen. <blk_97c6e5bdd9d6>





#figure(image("/images/publisher_cockpit.png", width: 95%), caption: "The Publisher Dashboard: Managing Book Permissions.") <blk_869446e4b6e9>





#figure(image("/images/fulfillment_and_print_on_demand_jobs.png", width: 95%), caption: "The Publisher Dashboard: Monitoring the fulfillment and print-on-demand queues.") <blk_53f1c51dd0e6>





== The Bookstore & the Personal Customer Bookshelf <blk_e95fe3003303>





#dropcap-par[Der *Buchshop* (`bookflow-shop`) läuft als eigenständige, schlanke Web-Anwendung ohne jeglichen Typst-Ballast. Er präsentiert die freigegebenen Buch- und Serien-Editionen, wickelt Käufe über *Stripe* (z. B. Kreditkarte oder TWINT) ab und stellt Käufern ihr persönliches *Kunden-Bücherregal* bereit.] <blk_088c6dd32539>





#summary-box(title: "Personalized Delivery Without DRM Restrictions", _type: "info")[
  Klickt ein Leser in seinem Bücherregal auf *Download PDF*, ruft der Shop das `.book`-Objekt auf. Dieses erzeugt innerhalb einer Sekunde eine frische Ausgabe mit einem dezenten, persönlichen Exlibris-Wasserzeichen (Name und Bestellnummer des Käufers) – ganz ohne lästige Kopierschutz-Software.
] <blk_8b260e238b2a>





#figure(image("/images/shop_and_library.png", width: 95%), caption: "Direct sales without middlemen: Public bookstore (/shop) and personal customer bookshelf (/library) with on-demand watermarks.") <blk_980f1f005ebd>





== Outlook <blk_6704ae4f1580>





=== From the Manual to the Next Level of Expansion <blk_7eb496a1b133>





#dropcap-par[Mit den Kapiteln 1 bis 5 ist das Gesamtbild von Book-Flow vollständig beschrieben: Zwei souveräne Objekte (*Buch* und *Buchshop*), eine einheitliche Applikation für alle Rollen und ein durchgängiger Fluss vom ersten Satz bis zum Leser. In den abschliessenden Referenzkapiteln folgen die technische Einrichtung (inklusive Self-Hosting auf Ubuntu mit Docker und Caddy) sowie die Übersicht aller Typst- und Kommandozeilen-Werkzeuge.] <blk_e75567e14790>





=== Outlook: Cryptographic Securing of the Team Chain <blk_50265d3f792d>





#dropcap-par[While Book-Flow v2.0 already protects against unintended changes and uncontrolled sharing through role-based access controls (`team.json`), strict path checks, and automatic author watermarks, the same decentralized model can be mathematically secured in a future version without a central server using *public-key cryptography*:] <blk_2b7b517e987d>





- *Signierte Governance (`Ed25519`):* Jeder Akteur erzeugt lokal ein persönliches Schlüsselpaar. Der Urheber (`originator`) hinterlegt die öffentlichen Schlüssel der Teammitglieder in `governance/team.json` und signiert diese Datei mit seinem eigenen privaten Schlüssel. Eine eigenmächtige Änderung der Rollenrechte innerhalb des `.book`-Archivs wird damit ausgeschlossen. <blk_6a7b017d662a>





- *Signierte Delta-Pakete:* Jedes beim *Commit & Sync* erzeugte Delta-Paket (`delta_<id>.zip`) wird vom Absender signiert. Beim Einlesen prüft `LivingBook` zuerst die kryptografische Signatur gegen den öffentlichen Schlüssel in `team.json` und erst danach die rollenbasierten Dateirechte. <blk_9620f7e65f59>





- *Empfänger-Verschlüsselung für vertrauliche Manuskripte (`X25519` / `age`):* Kapitel und Übersetzungsdateien können im `.book`-Container zusätzlich für die öffentlichen Schlüssel der aktiven Teammitglieder verschlüsselt werden. Beim Offboarding (`revoke_actor`) wird der Schlüssel des ausgeschiedenen Mitglieds entfernt, sodass künftige Inhalte nur noch für das aktive Team lesbar sind. <blk_16f22f6b5591>





#summary-box(title: "Decentralized Zero-Trust Principle:")[All signature verification and decryption take place entirely locally and offline—meaning that Book-Flow remains independent of a constant server connection even under the most stringent security requirements.] <box:crypto-outlook>






