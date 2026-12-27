#import "/lib/mod.typ": *

= Urheber, Verleger & der entkoppelte Buchshop

Während Autoren, Übersetzer und Lektoren am Inhalt und an den Sprachfassungen arbeiten, steuern **Urheber** und **Verleger** die Rechte am Werk, die Drucklegung und den Vertrieb. Genau hier greift die strikte Trennung zwischen dem **Buch-Objekt** und dem **Buchshop-Objekt**.

== Der Urheber: Souveränität, 1:1-Einladung & Kündigung

Der **Urheber (Originator)** ist die oberste Instanz jedes Buch-Objekts. Im Reiter *Governance & Sync* (bzw. *Berechtigungen*) steuert er den gesamten Lebenszyklus der Zusammenarbeit:

- *Einladen & `.book` exportieren:* Mit wenigen Klicks vergibt der Urheber Rollen (`author`, `publisher`, `translator`, `editor`) sowie erlaubte Sprachen und exportiert eine persönliche `.book`-Kopie zum Versand per E-Mail.
- *Delegation steuern:* Er entscheidet, ob ein Verleger selbstständig weitere Übersetzer für seine Sprachen einladen darf (`can_delegate`). Fremde Sprachen oder die Rolle des Urhebers bleiben dabei strikt geschützt.
- *Zugang entziehen (Offboarding / Revocation):* Endet eine Zusammenarbeit oder wird ein Auftrag gekündigt, entzieht der Urheber (oder ein berechtigter Verleger für seine Sprache) der betreffenden Person mit einem Klick auf *Revoke / Offboard* (`bookflow-book revoke`) die Rechte. Book-Flow protokolliert den Vorgang revisionssicher in `governance/revoked.json`, kappt sofort die ausgehende Sync-Warteschlange und weist künftige Änderungen dieser Kopie automatisch ab.

== Der Verleger: Marktreife, Print-on-Demand & Shop-Anbindung

Sobald ein Buch inhaltlich und sprachlich freigegeben ist, übernimmt der **Verleger (Publisher)** die Produktion und Verknüpfung mit dem Vertrieb:

1. *Geschützte Druckproduktion (Print-on-Demand):* Ausschliesslich *Urheber* und *Verleger* besitzen die Berechtigung, druckfertige *Print-on-Demand*-Ausgaben (`--format pod`) inklusive dynamisch berechnetem Buchrücken zu erzeugen. Übersetzer oder Lektoren können zwar jederzeit Lese-PDFs zur Prüfung erstellen, jedoch keine offenen Druckvorlagen ausleiten.
2. *Buchshop-Objekt anbinden (`bookflow-shop`):* Der Verleger legt die fertigen `.book`-Archive in das Verzeichnis des eigenständigen **Buchshops**. Preise und Währungen (z. B. CHF oder EUR) liest der Shop direkt aus der Buchkonfiguration.
3. *Aufträge überwachen (`bookflow-queue`):* Im Server-Betrieb behält der Verleger alle digitalen Auslieferungen und Druckaufträge (Gelato für die Schweiz, Lulu weltweit) im Blick und kann fehlgeschlagene Aufträge jederzeit neu anstossen.


// Verleger-Cockpit mit Team-Berechtigungen
#figure(
  image("/images/publisher_cockpit.png", width: 95%),
  caption: [Das Verleger-Cockpit: Verwaltung der Buch-Berechtigungen.],
)

// Verleger-Cockpit mit PoD-Warteschlange
#figure(
  image("/images/fulfillment_and_print_on_demand_jobs.png", width: 95%),
  caption: [Das Verleger-Cockpit: Überwachung der Fulfillment- und Print-on-Demand-Warteschlange.],
)

== Der Buchshop & das persönliche Kunden-Bücherregal

Der **Buchshop** (`bookflow-shop`) läuft als eigenständige, schlanke Web-Anwendung ohne jeglichen Typst-Ballast. Er präsentiert die freigegebenen Buch- und Serien-Editionen, wickelt Käufe über *Stripe* (z. B. Kreditkarte oder TWINT) ab und stellt Käufern ihr persönliches **Kunden-Bücherregal** bereit.

#summary-box(title: "Personalisierte Auslieferung ohne DRM-Gängelung", _type: "info")[
  Klickt ein Leser in seinem Bücherregal auf *Download PDF*, ruft der Shop das `.book`-Objekt auf. Dieses erzeugt innerhalb einer Sekunde eine frische Ausgabe mit einem dezenten, persönlichen Exlibris-Wasserzeichen (Name und Bestellnummer des Käufers) – ganz ohne lästige Kopierschutz-Software.
]

// Screenshot-Platzhalter: Öffentlicher Buchladen und persönliches Kunden-Bücherregal
#figure(
  image("/images/shop_and_library.png", width: 95%),
  caption: [Direktvertrieb ohne Zwischenhändler: Öffentlicher Buchladen (/shop) und persönliches Kunden-Bücherregal (/library) mit On-Demand-Wasserzeichen.],
)

== Ausblick

=== Vom Handbuch zur nächsten Ausbaustufe

Mit den Kapiteln 1 bis 5 ist das Gesamtbild von Book-Flow vollständig beschrieben: Zwei souveräne Objekte (*Buch* und *Buchshop*), eine einheitliche Applikation für alle Rollen und ein durchgängiger Fluss vom ersten Satz bis zum Leser. In den abschliessenden Referenzkapiteln folgen die technische Einrichtung (inklusive Self-Hosting auf Ubuntu mit Docker und Caddy) sowie die Übersicht aller Typst- und Kommandozeilen-Werkzeuge.

=== Ausblick: Kryptografische Absicherung der Team-Kette

Während Book-Flow v2.0 bereits durch rollengetrennte Zuständigkeiten (`team.json`), strikte Pfadprüfungen und automatische Akteurs-Wasserzeichen vor unbeabsichtigten Änderungen und unkontrollierter Weitergabe schützt, lässt sich dasselbe dezentrale Modell in einer künftigen Ausbaustufe ohne zentralen Server durch *Public-Key-Kryptografie* mathematisch absichern:

- *Signierte Governance (`Ed25519`):* Jeder Akteur erzeugt lokal ein persönliches Schlüsselpaar. Der Urheber (`originator`) hinterlegt die öffentlichen Schlüssel der Teammitglieder in `governance/team.json` und signiert diese Datei mit seinem eigenen privaten Schlüssel. Eine eigenmächtige Änderung der Rollenrechte innerhalb des `.book`-Archivs wird damit ausgeschlossen.

- *Signierte Delta-Pakete:* Jedes beim *Commit & Sync* erzeugte Delta-Paket (`delta_<id>.zip`) wird vom Absender signiert. Beim Einlesen prüft `LivingBook` zuerst die kryptografische Signatur gegen den öffentlichen Schlüssel in `team.json` und erst danach die rollenbasierten Dateirechte.

- *Empfänger-Verschlüsselung für vertrauliche Manuskripte (`X25519` / `age`):* Kapitel und Übersetzungsdateien können im `.book`-Container zusätzlich für die öffentlichen Schlüssel der aktiven Teammitglieder verschlüsselt werden. Beim Offboarding (`revoke_actor`) wird der Schlüssel des ausgeschiedenen Mitglieds entfernt, sodass künftige Inhalte nur noch für das aktive Team lesbar sind.

#summary-box(
  title: "Dezentrales Zero-Trust-Prinzip:",
)[Alle Signaturprüfungen und Entschlüsselungen erfolgen vollständig lokal und offline – Book-Flow bleibt damit auch bei höchsten Sicherheitsanforderungen unabhängig von einer dauerhaften Serververbindung.] <box:crypto-outlook>



