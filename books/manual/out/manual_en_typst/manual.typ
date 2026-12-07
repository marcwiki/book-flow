#import "/lib/mod.typ": *

#h1-serif[Einführung und Architektur] <h1:einfuehrung>

#meta-teaser[Wie lassen sich mehrsprachige Bücher in Typst pflegen und synchron als PDF, EPUB, HTML und Obsidian-Vault publizieren?] <teaser:intro>

== Zielsetzung <h2_id_2:cl-numbered>

- Die erstellten PDF-Dokumente sollen bis ins Detail kontrollierbar und definierbar sein. <p_id_3>

- Die Umgebung soll die effiziente Bereitstellung von Dokumenten in mehreren Sprachen ermöglichen. <p_id_4>

- Der Fokus liegt auf Textinhalten, mathematische Formeln werden nicht unterstützt. <p_id_5>

- Aus einer einzigen Quelle sollen vollautomatisch Print-PDF, EPUB 3, Web-HTML und vernetzte Obsidian-Wissensgraphen erzeugt werden. <p_id_6>

- Es sollen ausschliesslich Open-Source-Komponenten zum Einsatz kommen. <p_id_7>

== Entstehungsgeschichte und Architektur <h2_architektur:cl-numbered>

#dropcap-par[Zu Beginn nahm ich an, dass der EPUB-3-Standard eine sinnvolle Basis sein könnte, und habe mit allerlei PDF-Generatoren versucht, ein komplexeres Format zu erstellen. Dies gelang mir einzig mit dem Prince-Generator einigermassen, was leider nicht Open Source ist und auch sehr aufwendig werden kann, wenn die Vorgaben komplex sind. Die Idee war für mich verlockend: eine Single Source of Truth im EPUB-3-Format, und daraus sollten die PDF-Formate erstellt werden. Ein Buch wäre so automatisch als Print-Medium wie auch als EPUB verfügbar. Da ein EPUB intern HTML verwendet, war die Einbindung von OmegaT als Übersetzungsumgebung gut unterstützt. Diesen Ansatz musste ich irgendwann als gescheitert betrachten, da die mir verfügbaren Open-Source-PDF-Generatoren eine präzise Gestaltung von PDF-Formaten nicht unterstützt haben.] <p_id_9>

Also habe ich meinen Blickwinkel darauf gerichtet, welche Umgebungen es überhaupt gibt, die eine effiziente und präzise Umsetzung von PDF-Formaten erlauben. Dabei bin ich auf Typst gestossen, das meistens in akademischen Umgebungen verwendet wird und unter vielem anderen auch die Darstellung von mathematischen Formeln erlaubt. Auf jeden Fall unterstützt Typst die Umsetzung von Texten nach PDF bestens – man muss ja nicht das ganze Funktionsspektrum nutzen. Ein weiterer grosser Vorteil von Typst liegt in seinen Möglichkeiten zur Standardisierung und Vereinheitlichung von Formaten. Bei der Übersetzung einer ganzen Buchreihe mit ähnlichen oder gleichen Formaten kann man so auf eine einzige Bibliothek von Formatierungsfunktionen zurückgreifen, und alle Bücher der Reihe werden in allen Sprachen gleich formatiert, sofern die Sprachen von links nach rechts und von oben nach unten geschrieben werden. <p_id_10>

Allerdings konnte ich zunächst meine OmegaT-Übersetzungsumgebung nicht auf Typst-Dateien anwenden, es gab keine Filter mit ausreichender Funktionalität. Also habe ich ein Programm geschrieben, das Typst-Dateien in eine für OmegaT lesbare Struktur bringt. Dabei erhält jeder Absatz in Typst ein Label mit einer ID, und diese ID ist dann der Schlüssel zu den Texten in OmegaT. Die Book-Flow-Engine nimmt das Originaldokument und die übersetzten Texte und erstellt daraus sowohl die übersetzte Typst-Struktur als auch direkt PDF, EPUB 3, HTML und einen Obsidian-Vault. <p_id_11>

Damit ist das Typst-Originaldokument meine "Single Source of Truth" und gibt die Struktur sowie das Format für alle daraus abgeleiteten Sprachen und Zielformate vor. <p_id_12>

Da alle Ausgabekanäle (PDF, EPUB, HTML und Obsidian) aus demselben semantischen Dokumentenbaum gespeist werden und ein gemeinsames Master-Stylesheet (`styles.css`) teilen, bleiben Inhalt, Querverweise und Gestaltung über alle Medien hinweg synchron. <p_id_13>

#question-cursive[Warum scheitert das einfache Kopieren von Typst-Dateien bei wachsenden Buchprojekten?] <q:intro>

#dropcap-par[Wer ein Buch oder eine umfangreiche Dokumentation in Typst schreibt und in mehrere Sprachen übersetzen möchte, stösst schnell auf ein klassisches Problem. Kopiert man die `.typ`-Dateien für jede Sprache und übersetzt direkt im Quelltext, laufen Layout und Inhalt auseinander.] <p:intro-1>

Jede spätere Anpassung an Schriftgrössen, Abständen oder Makros muss dann mühsam in jeder einzelnen Sprachdatei nachgezogen werden. Gleichzeitig fehlen in einem reinen Texteditor wichtige Werkzeuge professioneller Übersetzer wie Translation Memories und Terminologie-Datenbanken. <p:intro-2>

== Die Lösung: Trennung von Inhalt und Layout <h2:loesung:cl-numbered>

#dropcap-par[Book-Flow schlägt eine Brücke zwischen der modernen Satzwelt von Typst, etablierten Übersetzungsprogrammen (CAT-Tools) und dem Multi-Channel-Publishing. Statt rohe Typst-Dateien manuell zu duplizieren, extrahiert die Engine ausschliesslich die übersetzbaren Texte in standardisierte Java-`.properties`-Dateien.] <p:loesung-1>

Beim Build-Schritt setzt Book-Flow die Zieltexte wieder exakt in die ursprüngliche Struktur ein und erzeugt daraus in einem Durchgang druckfertige PDFs, EPUB-3-E-Books, Webseiten sowie verlinkte Obsidian-Notizen – auf Wunsch inklusive individuellem Käufer-Wasserzeichen (Social DRM). <p:loesung-2>

== Tool-Unabhängigkeit (Loose Coupling) <h2:loose-coupling:cl.numbered>

#dropcap-par[Das System ist bewusst nicht an ein bestimmtes Übersetzungsprogramm gebunden. Da als Austauschformat gewöhnliche `.properties`-Dateien dienen, lässt sich der Workflow problemlos mit Programmen wie OmegaT, Poedit, Weblate oder Crowdin verbinden.] <p:coupling-1>

Wechselt ein Autor später das Übersetzungswerkzeug, bleiben sämtliche Typst-Quelldateien und die Projekt-Konfiguration unverändert. <p:coupling-2>

#h1-serif[Mehrwert für Verlage und Produktion] <h1:verlage>

#meta-teaser[Wie Verlage mit Book-Flow Satzkosten senken, neue digitale Erlösquellen erschliessen und Direktverkäufe mit Social DRM schützen.] <teaser:verlage>

== Wirtschaftlichkeit im mehrsprachigen Satz <h2:verlag-wirtschaftlichkeit:cl-numbered>

#dropcap-par[In klassischen Verlagsabläufen verursacht jede zusätzliche Sprachausgabe erhebliche Nachsatz- und Korrekturkosten. Wird ein Buch in drei Sprachen und vier Formaten (Print, EPUB, Web, Wissensdatenbank) gepflegt, entstehen zwölf getrennte Dateien, die bei jeder Textänderung manuell synchronisiert werden müssen.] <p:verlag-wirt-1>

Book-Flow reduziert diesen Aufwand auf eine einzige Quelldatei. Layout-Anpassungen an Typografie, Seitenrändern oder Cover-Elementen werden einmalig in der Vorlagenbibliothek vorgenommen und wirken sich beim nächsten Build automatisch auf sämtliche Sprachen und Ausgabeformate aus. <p:verlag-wirt-2>

== Direktvertrieb und Social DRM (Exlibris & Fingerprinting) <h2:verlag-drm:cl-numbered>

#dropcap-par[Für den Direktverkauf über den eigenen Verlags-Webshop bietet Book-Flow ein integriertes Social-DRM-System. Anstatt ehrliche Käufer mit restriktiven Kopierschutz-Servern zu verärgern, erhält jedes verkaufte Exemplar beim Kauf automatisch eine individuelle Kennzeichnung.] <p:verlag-drm-1>

Über das Verleger-Kommandozeilenwerkzeug (`bookflow-publish`) oder den integrierten Shop-Webhook werden in rund einer Sekunde personalisierte Auslieferungspakete (`ZIP-Bundles` inklusive `manifest.json` und SHA-256-Prüfsummen) erzeugt: <p:verlag-drm-2>

- *Sichtbares Exlibris*: Auf der ersten Seite von PDF, EPUB und HTML erscheint ein dezenter Lizenzvermerk mit dem Namen des Käufers und der Bestellnummer. <p:verlag-drm-list-1>

- *Forensischer Fingerabdruck*: Jedes Exemplar trägt einen eindeutigen kryptografischen Prüfcode (`Fingerprint`), der eine eindeutige Zuordnung im Falle einer unerlaubten Verbreitung ermöglicht. <p:verlag-drm-list-2>

- *Vollautomatischer Shop-Webhook*: Eingehende Bestellungen aus Shops wie Shopify, WooCommerce oder Stripe werden per HMAC-Signatur geprüft und lösen im Hintergrund sofort die Produktion und Bereitstellung aus. <p:verlag-drm-list-3>

#raw <raw:verlag-publish-cmd>

== Neue Produktformate: Obsidian Knowledge Vaults <h2:verlag-obsidian:cl-numbered>

#dropcap-par[Neben klassischen Print-PDFs und EPUB-3-E-Books erschliest Book-Flow mit dem automatischen Obsidian-Export ein modernes digitales Zusatzprodukt. Sachbücher, Fachliteratur und Nachschlagewerke werden automatisch in atomare, bidirektional verlinkte Markdown-Notizen inklusive Inhaltsübersichten (Maps of Content) zerlegt.] <p:verlag-obs-1>

Verlage können solche Wissensgraphen als hochwertiges Bonus-Paket zum gedruckten Buch oder als eigenständiges digitales Produkt anbieten. <p:verlag-obs-2>

#summary-box(title: "Fazit für Verlage:")[Book-Flow verbindet traditionelle Buchsatz-Ästhetik mit moderner Software-Automatisierung – ohne Lizenzkosten, ohne Herstellerabhängigkeit und mit voller Kontrolle über alle Produktionsdaten.] <box:verlag-summary>

#h1-serif[Installation und Voraussetzungen] <h1:installation>

#dropcap-par[Für den Einsatz von Book-Flow auf Windows, macOS oder Linux werden nur drei Komponenten benötigt:] <p:inst-1>

- *Typst CLI*: Zum Kompilieren der Typst-Quellen in druckfertige PDF-Dokumente (`typst` im Systempfad). <p:inst-list-1>

- *Ein CAT-Tool*: Zum Beispiel das kostenlose Open-Source-Programm OmegaT für die eigentliche Übersetzungsarbeit. <p:inst-list-2>

- *Book-Flow (`book-flow`)*: Das plattformübergreifende Python-Paket (ab Python 3.11), das die Kommandozeilen-Werkzeuge `bookflow-xlate` (für Übersetzer) und `bookflow-publish` (für Verlage) bereitstellt. <p:inst-list-3>

== Empfohlene Verzeichnisstruktur <h2:verzeichnisstruktur:cl-numbered>

#dropcap-par[Die Standard-Typst-Bibliothek (`/lib/mod.typ`) sowie das Master-Stylesheet (`styles.css`) sind bereits direkt in `book-flow` integriert. Ein einzelnes Buchprojekt benötigt daher nur noch folgende schlanke Ordnerstruktur:] <p:dir-1>

#raw <raw:dir-tree>

Die einzelnen Verzeichnisse erfüllen folgende Aufgaben: <p:dir-2>

- *`config.yaml`*: Zentrale Konfigurationsdatei für Quellpfade, Zielsprachen und Ausgabeformate. <p:dir-list-1>

- *`/lib/` (eingebettet)*: Die gemeinsame Typst-Vorlagenbibliothek wird beim Build automatisch unter `/lib/` bereitgestellt – ein manuelles Kopieren pro Buchprojekt entfällt. <p:dir-list-2>

- *`src_de/`*: Originaltexte des Buches in der Quellsprache. <p:dir-list-3>

- *`i18n/source/`*: Exportierte `.properties`-Dateien als Eingabe für das CAT-Tool. <p:dir-list-4>

- *`i18n/target_en/` und `i18n/target_ru/`*: Übersetzte `.properties`-Dateien aus dem CAT-Tool. <p:dir-list-5>

- *`out/`*: Fertig gebaute Zielformate (`.pdf`, `.epub`, `.html`, Obsidian-Vault sowie optional rekonstruierte `.typ`-Dateien). <p:dir-list-6>

Da alle Buchprojekte auf dieselbe eingebettete Vorlagenbibliothek und das zentrale `styles.css` zugreifen, wirkt sich eine Design-Verbesserung in `book-flow` sofort konsistent auf alle Bücher, Sprachen und Ausgabeformate aus. <p:dir-3>

#h1-serif[Schnellstart] <h1:schnellstart>

#dropcap-par[In fünf kurzen Schritten entsteht aus einem deutschen Typst-Dokument eine mehrsprachige Multi-Format-Publikation.] <p:quick-1>

== Schritt 1: Quelldatei mit Labels anlegen <h2:schritt-1>

#dropcap-par[Lege im Ordner `src_de/` eine Datei `kapitel1.typ` an und versehe Überschriften sowie Absätze mit eindeutigen Labels in spitzen Klammern:] <p:s1-1>

#raw <raw:s1-code>

== Schritt 2: Projekt-Konfiguration erstellen <h2:schritt-2>

#dropcap-par[Erstelle im Hauptordner des Projekts eine Datei `config.yaml`, welche die Verzeichnisse, Zielsprachen und gewünschten Ausgabeformate festlegt:] <p:s2-1>

#raw <raw:s2-code>

== Schritt 3: Texte für die Übersetzung exportieren <h2:schritt-3>

#dropcap-par[Starte den Export über das Übersetzer-CLI:] <p:s3-1>

#raw <raw:s3-code>

Im Ordner `i18n/source/` liegt nun die Datei `kapitel1.properties` mit allen extrahierten Textsegmenten bereit. <p:s3-2>

== Schritt 4: Übersetzung im CAT-Tool durchführen <h2:schritt-4>

#dropcap-par[Lade die Datei `kapitel1.properties` in dein Übersetzungsprogramm (z. B. OmegaT) und erzeuge nach der Übersetzung die Zieldateien in `i18n/target_en/` beziehungsweise `i18n/target_ru/`.] <p:s4-1>

== Schritt 5: Alle Zielsprachen und Formate bauen <h2:schritt-5>

#dropcap-par[Führe abschliessend den Build-Befehl aus, um PDF, EPUB, HTML und Obsidian-Vault in einem Schritt zu erzeugen:] <p:s5-1>

#raw <raw:s5-code>

Im Verzeichnis `out/` stehen nun fertige Publikationen in allen konfigurierten Sprachen und Formaten bereit. Für Verlage bietet `bookflow-publish` zusätzlich Batch-Builds (`--all-books`), Käufer-Wasserzeichen (`--watermark`) sowie auslieferungsfertige ZIP-Bundles (`--bundle`). <p:s5-2>

#h1-serif[Unterstützter Typst-Sprachumfang] <h1:typst-subset>

#dropcap-par[Um eine verlustfreie Rückübersetzung und präzise Konvertierung in alle Zielformate zu garantieren, verarbeitet Book-Flow eine klar definierte Teilmenge der Typst-Syntax. Alle Elemente ausserhalb dieses Textbereichs – etwa Layout-Direktiven – werden unverändert durchgereicht.] <p:subset-1>

== Struktur auf oberster Ebene <h2:subset-top-level:cl-numbered>

#dropcap-par[Der Parser zerlegt jede `.typ`-Datei auf der obersten Dokumentebene in vier Knotentypen:] <p:subset-top-1>

- *Überschriften*: Klassische Typst-Überschriften (`=`, `==`, `===` usw.) mit Pflicht-Label am Zeilenende. <p:subset-top-list-1>

- *Absätze und Aufzählungen*: Durch Leerzeilen getrennte Textblöcke und Listeneinträge mit Pflicht-Label am Ende. <p:subset-top-list-2>

- *Eigene Funktionsaufrufe*: Makros auf oberster Ebene wie `#summary-box(title: "Merksatz:")[Inhalt]`. Inhalte in eckigen Klammern sowie benannte Textargumente in doppelten Anführungszeichen werden exportiert; Positionsargumente und Parameter aus `ignore_named_args` bleiben unangetastet. <p:subset-top-list-3>

- *Layout-Direktiven*: Anweisungen wie `#import`, `#set`, `#show` sowie Funktionen aus `hide_functions` werden beim Export übersprungen und beim Build exakt an ihrer ursprünglichen Position wieder eingesetzt. <p:subset-top-list-4>

== Unterstützte Inline-Auszeichnungen <h2:subset-inline:cl-numbered>

#dropcap-par[Innerhalb von Absätzen und Überschriften erkennt der Parser folgende Inline-Elemente und übergibt sie sicher an das CAT-Tool sowie die HTML-/EPUB-/Obsidian-Builder:] <p:subset-inl-1>

- *Fettdruck*: Textauszeichnungen mit Sternchen (`*fett*`), auch verschachtelt mit Links. <p:subset-inl-list-1>

- *Links*: Interne Verweise und Web-Links in der Form `#link(<ziel>)[Linktext]`. <p:subset-inl-list-2>

- *Inline-Code*: In Backticks eingeschlossener Quelltext (`` `...` ``) bleibt geschützt; darin enthaltene spitze Klammern werden nicht als Segment-Labels fehlinterpretiert. <p:subset-inl-list-3>

== Wichtige Regeln für Autoren <h2:subset-rules:cl-numbered>

#dropcap-par[Damit der AST-Parser jedes Segment sauber trennen kann, gelten beim Schreiben zwei einfache Grundregeln:] <p:subset-rules-1>

- *Flache Dokumentstruktur*: Kapitel oder mehrere Absätze dürfen nicht in äussere Container-Klammern (`[...]`) eingeschlossen werden. Layout-Wechsel erfolgen ausschliesslich über `#show:`-Anweisungen. <p:subset-rules-list-1>

- *Labels am Blockende*: Ein Segment-Label wie `<p:absatz-1>` muss immer ganz am Ende eines Absatzes oder Funktionsaufrufs stehen und darf keine Leerzeichen, Backticks oder weitere spitze Klammern enthalten. <p:subset-rules-list-2>

= Typst für die Übersetzung strukturieren <h1:best-practices>

#dropcap-par[Damit der Roundtrip zwischen Typst und dem CAT-Tool auch bei grösseren Buchprojekten zuverlässig funktioniert, haben sich einige Grundregeln für das Schreiben der Quelldateien bewährt.] <p:bp-1>

== Eindeutige Labels nutzen <h2:labels:cl-numbered>

#dropcap-par[Jede Überschrift, jeder Absatz und jede übersetzbare Funktion wird mit einem eindeutigen Label in spitzen Klammern abgeschlossen, beispielsweise `<p:einleitung-1>` oder `<box:merksatz-2>`.] <p:labels-1>

Der integrierte Linter prüft vor jedem Lauf, ob alle übersetzbaren Blöcke ein gültiges Label tragen, und bricht bei fehlenden Labels sofort mit einer präzisen Zeilenangabe ab. <p:labels-2>

Mit festen Labels bleibt jedes Textsegment dauerhaft an seinen Bezeichner gebunden, unabhängig davon, wo im Dokument Absätze ergänzt oder verschoben werden. <p:labels-3>

== Information Hiding anwenden <h2:information-hiding:cl-numbered>

#dropcap-par[Komplexe Layout-Anweisungen wie `#set par(...)`, `#show ...` oder verschachtelte `#block(...)`-Container gehören nicht direkt in den Fliesstext. Lagere solche Formatierungen konsequent als benannte Funktionen in deine Vorlagendatei im `/lib/`-Ordner aus.] <p:ih-1>

Im eigentlichen Kapiteltext rufst du anschliessend nur noch kompakte, einzeilige Makros auf. Dadurch sieht der Übersetzer im CAT-Tool ausschliesslich den reinen Inhalt ohne störenden Layout-Code. <p:ih-2>

== Eigene Typst-Funktionen gestalten <h2:eigene-funktionen:cl-numbered>

#dropcap-par[Eigene Layout-Komponenten wie Infoboxen, Zitatkästen oder Fazit-Blöcke werden vom Parser automatisch erkannt. Übergibst du den Haupttext in eckigen Klammern, exportiert ihn das Werkzeug direkt als übersetzbares Segment.] <p:fn-1>

Zusätzlich erkennt Book-Flow alle benannten Argumente, deren Wert in doppelten Anführungszeichen steht. Ein Aufruf wie `#fazit(title: "Zusammenfassung:")[Der eigentliche Inhalt.] <box:fazit-1>` erzeugt automatisch zwei getrennte Einträge in der `.properties`-Datei: einen für den Titel und einen für den Inhalt. <p:fn-2>

== Layout-Umschalter per `#show` statt Container-Klammern <h2:show-vs-container:cl-numbered>

#dropcap-par[Sollen für einen Dokumentabschnitt spezielle Seitenränder oder Absatzregeln gelten (etwa für die Titelseite oder den Hauptteil), dürfen diese Layout-Funktionen nicht als grosse Container in eckigen Klammern um ganze Kapitel gelegt werden.] <p:show-1>

Der Parser behandelt den Inhalt innerhalb eckiger Klammern als einzelnes zusammenhängendes Textsegment und zerlegt darin verschachtelte Überschriften oder weitere Makros nicht weiter. <p:show-2>

Nutze stattdessen die Typst-Anweisung `#show:`, um ein Layout für den nachfolgenden Text zu aktivieren, ohne den Dokumentbaum zu verschachteln: <p:show-3>

#raw <raw:show-example>

Auf diese Weise bleiben alle Überschriften, Absätze und Funktionsaufrufe auf der obersten Ebene erhalten und werden als separate Segmente an das CAT-Tool übergeben. <p:show-4>

#summary-box(title: "Merksatz:")[Stabile Labels und ausgelagerte Makros sorgen dafür, dass Übersetzer im CAT-Tool ausschliesslich reinen Inhalt bearbeiten, während das Buchlayout zentral gesteuert bleibt.] <box:bp-summary>

= Konfigurations-Referenz <h1:konfiguration>

#dropcap-par[Das gesamte Verhalten der Export- und Build-Pipeline wird über eine zentrale YAML-Datei gesteuert, die direkt als Argument an `bookflow-xlate` oder `bookflow-publish` übergeben wird.] <p:cfg-1>

== Bereich project <h2:cfg-project>

#dropcap-par[Unter `project` werden die gemeinsamen Ausgangsverzeichnisse des Projekts festgelegt:] <p:cfg-proj-1>

- *`source_dir`*: Pfad zum Verzeichnis mit den Typst-Quelldateien in der Originalsprache. <p:cfg-proj-list-1>

- *`i18n_source_dir`*: Zielordner, in den die generierten `.properties`-Dateien für das CAT-Tool geschrieben werden. <p:cfg-proj-list-2>

- *`stylesheet`* (optional): Pfad zu einer eigenen CSS-Datei, falls das eingebettete Standard-Stylesheet (`styles.css`) überschrieben werden soll. <p:cfg-proj-list-3>

== Bereich targets <h2:cfg-targets>

#dropcap-par[Unter `targets` lässt sich eine beliebige Anzahl an Zielsprachen definieren. Beim Aufruf von `bookflow-xlate build` verarbeitet das Werkzeug alle aufgeführten Sprachen und Formate in einem einzigen Durchgang:] <p:cfg-tgt-1>

- *`lang`*: Sprachkürzel (zum Beispiel `de`, `en` oder `ru`). <p:cfg-tgt-list-1>

- *`i18n_target_dir`*: Verzeichnis, in dem das CAT-Tool die übersetzten `.properties`-Dateien dieser Sprache ablegt (entfällt bei der Quellsprache). <p:cfg-tgt-list-2>

- *`outputs`*: Zuordnung der gewünschten Ausgabeformate (`pdf`, `epub`, `html`, `obsidian`, `typst`) zu ihren jeweiligen Zielpfaden. <p:cfg-tgt-list-3>

== Bereich ignore_named_args <h2:cfg-ignore-args>

#dropcap-par[Manche Typst-Funktionen erwarten technische Parameter als Textzeichenkette, etwa `font: "Libertinus Serif"` oder `align: "left"`. Damit solche Steuerwerte nicht versehentlich im CAT-Tool zur Übersetzung angeboten werden, lassen sich deren Argumentnamen unter `ignore_named_args` ausschliessen.] <p:cfg-ign-1>

#h1-serif[Praxisbeispiel aus der Buchproduktion] <h1:praxisbeispiel>

#dropcap-par[Dieses Handbuch selbst dient als vollständiges Referenzprojekt für den beschriebenen Workflow. Der deutsche Ausgangstext befindet sich im Verzeichnis `examples/manual/src_de/`, während die Layout-Komponenten zentral über die eingebettete Typst-Bibliothek (`/lib/mod.typ`) eingebunden werden.] <p:praxis-1>

Aus dieser einzigen Quelle werden über `examples/manual/config.yaml` alle konfigurierten Zielsprachen und Formate generiert. Alle Zielversionen binden dieselben Makros sowie das zentrale `styles.css` ein und erreichen dadurch ohne manuelle Nachbearbeitung ein identisches Erscheinungsbild. <p:praxis-2>

== Live-Demonstration der Layout-Komponenten <h2:live-demo>

#dropcap-par[Die folgende Übersicht zeigt das Zusammenspiel von zweispaltigen Zeilen und Dialog-Makros im mehrsprachigen Satz:] <p:demo-1>

#two-column-row[Schreibt den deutschen Ausgangstext einmalig mit festen Labels.] <row:demo-1>

#two-column-row[Extrahiert alle Segmente verlustfrei in `.properties`-Dateien und baut daraus PDF, EPUB, HTML und Obsidian-Vault.] <row:demo-2>

#v(5mm)

#speaker[Autor:] <spk:author>

#dropcap-par[Ich habe gerade im dritten Kapitel einen neuen Absatz eingefügt. Muss ich jetzt alle Übersetzungen neu ordnen?] <p:dlg-1>

#speaker[Übersetzer:] <spk:translator>

#dropcap-par[Nein, dank der festen Labels bleiben alle bestehenden Sätze im Translation Memory erhalten.] <p:dlg-2>

#small-note[Hinweis: Alle gezeigten Blöcke stammen direkt aus der eingebetteten Vorlagen-Bibliothek unter `/lib/mod.typ`.] <note:demo>

#align-right[Stand: Dezember 2026 — Open-Source-Referenz] <right:date>

#h1-serif[Fehlerbehebung und Tipps für den Buchalltag] <h1:troubleshooting>

#dropcap-par[In der täglichen Arbeit mit wachsenden Buchmanuskripten helfen folgende Hinweise, typische Stolpersteine schnell zu lösen:] <p:ts-1>

- *Nachträgliche Korrekturen im Original*: Ändert sich ein Satz im deutschen Ausgangstext, genügt ein erneuter Aufruf von `bookflow-xlate extract`. Im CAT-Tool bleiben alle unveränderten Sätze dank des Translation Memories als exakte Treffer erhalten, sodass nur der geänderte Satz neu übersetzt werden muss. <p:ts-list-1>

- *Fehlende Übersetzung im Zieldokument*: Erscheint im Zieldokument der Platzhalter `TRANSLATION_MISSING`, wurde der entsprechende Eintrag im CAT-Tool noch nicht übersetzt oder die Zieldatei nach der Übersetzung noch nicht neu geschrieben. <p:ts-list-2>

- *Sonderzeichen und Formatierungen*: Inline-Formatierungen wie `*bold*`, `_italic_` oder Querverweise (`#link(...)`) werden vom Parser erkannt und als geschützte Tags an das CAT-Tool übergeben. Achte beim Übersetzen darauf, diese Tags an den passenden Stellen im Zielsatz beizubehalten. <p:ts-list-3>

== In OmegaT die Pfade für source und target einrichten <h2:omegat-paths>

Anstatt sich unter Windows durch die verschachtelten Datei-Dialoge von OmegaT zu klicken, kann man die Pfade für source und target bei geschlossenem OmegaT auch direkt mit einem Texteditor in der Datei `omegat.project` (im jeweiligen externen OmegaT-Projektordner) anpassen. Dort stehen die Pfade als simple XML-Tags (`<source_dir>...</source_dir>` und `<target_dir>...</target_dir>`), was deutlich schneller und fehlerfreier funktioniert. <p:ot-paths-1>

== Geschützte Tags in OmegaT einrichten <h2:omegat-tags>

#dropcap-par[Damit Inline-Formatierungen und Code-Schnipsel in Backticks wie `.typ` sowie interne Typst-Verweise beim Übersetzen nicht versehentlich verändert werden, sollten sie in OmegaT als benutzerdefinierte Tags geschützt werden.] <p:ot-tags-1>

Öffne dazu in OmegaT das Menü *Optionen* -> *Einstellungen* -> *Tag-Verarbeitung* und trage folgenden regulären Ausdruck in das Feld *Regulärer Ausdruck für benutzerdefinierte Tags* ein: <p:ot-tags-2>

#layout-regex-box()

Achte beim Einfügen darauf, dass sich am Anfang und am Ende der Zeile kein versehentliches Leerzeichen befindet, da dieses sonst als leeres Tag gewertet wird. Lade das Projekt anschliessend mit der Taste `F5` neu, um die neuen Tags sofort sichtbar zu machen. <p:ot-tags-3>

Wähle auch die Checkbox "Übersetzte Tags dürfen anders angeordnet sein". <p:ot-tags-4>
