#import "/lib/mod.typ": *

= Urheber, Verleger & der entkoppelte Buchshop

Während Autoren, Übersetzer und Lektoren am Inhalt und an den Sprachfassungen arbeiten, steuern **Urheber** und **Verleger** die Rechte am Werk, die Drucklegung und den Vertrieb. Genau hier greift die strikte Trennung zwischen dem **Buch-Objekt** und dem **Buchshop-Objekt**.

== Der Urheber: Souveränität über das Werk

Der **Urheber (Originator)** ist die oberste Instanz jedes Buch- und Serien-Objekts. In seiner Perspektive der Applikation erscheint zusätzlich die **Team- und Rechteverwaltung**:

- *Rollen berufen:* Der Urheber legt fest, welche Personen als Autor, Übersetzer (inklusive erlaubter Zielsprachen), Lektor oder Verleger am Buch mitwirken dürfen.
- *Delegation steuern:* Er entscheidet, ob ein Co-Autor selbstständig weitere Übersetzer oder einen Verleger einladen darf oder ob jede Rollenvergabe beim Urheber bleibt.
- *Urheberschaft sichern:* Alle Manuskripte und Übersetzungsdaten verbleiben unter der Kontrolle des Werk-Bündels – nichts wird ohne Freigabe veröffentlicht.

== Der Verleger: Marktreife, Print-on-Demand & Shop-Anbindung

Sobald ein Buch inhaltlich und sprachlich freigegeben ist, übernimmt der **Verleger (Publisher)** die Produktion und Verknüpfung mit dem Vertrieb:

1. *Selbst-Darstellung auslösen:* Das Buch-Objekt erzeugt aus derselben Quelle alle Ausgaben – Lese-PDF, EPUB 3, HTML-Webseite, Obsidian-Vault sowie das druckfertige *Print-on-Demand-Innenleben* inklusive dynamisch berechnetem Buchrücken und Umschlag.
2. *Buchshop-Objekt anbinden:* Der Verleger trägt das Buch mit Preis und Währung (z. B. CHF oder EUR) in den Katalog eines **Buchshop-Objekts** ein.
3. *Aufträge überwachen:* Im Verleger-Cockpit (`/admin`) behält er alle digitalen Auslieferungen und Druckaufträge im Blick und kann fehlgeschlagene Aufträge mit einem Klick erneut anstossen.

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

Das **Buchshop-Objekt** (`/shop`) ist bewusst schlank gehalten: Es kennt keine Typst-Makros, keine XLIFF-Segmente und keine Satzregeln. Es präsentiert lediglich die zum Verkauf freigegebenen Buch- und Serien-Editionen, wickelt die Bezahlung über *Stripe* (z. B. Kreditkarte oder TWINT) ab und legt erworbene Titel im persönlichen **Kunden-Bücherregal** (`/library`) ab.

#summary-box(title: "Personalisierte Auslieferung ohne DRM-Gängelung", _type: "info")[
  Klickt ein Leser in seinem Bücherregal auf *PDF*, *EPUB* oder *Komplettpaket*, ruft der Shop das Buch-Objekt auf. Dieses erzeugt innerhalb einer Sekunde eine frische Ausgabe mit einem dezenten, persönlichen Wasserzeichen (Name und Bestellnummer des Käufers) – ganz ohne lästige Kopierschutz-Software.
]

// Screenshot-Platzhalter: Öffentlicher Buchladen und persönliches Kunden-Bücherregal
#figure(
  image("/images/shop_and_library.png", width: 95%),
  caption: [Direktvertrieb ohne Zwischenhändler: Öffentlicher Buchladen (/shop) und persönliches Kunden-Bücherregal (/library) mit On-Demand-Wasserzeichen.],
)

== Ausblick: Vom Handbuch zur nächsten Ausbaustufe

Mit den Kapiteln 1 bis 5 ist das Gesamtbild von Book-Flow vollständig beschrieben: Zwei souveräne Objekte (*Buch* und *Buchshop*), eine einheitliche Applikation für alle Rollen und ein durchgängiger Fluss vom ersten Satz bis zum Leser. In den abschliessenden Referenzkapiteln folgen die technische Einrichtung (inklusive Self-Hosting auf Ubuntu mit Docker und Caddy) sowie die Übersicht aller Typst- und Kommandozeilen-Werkzeuge.
