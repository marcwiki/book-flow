#import "/lib/mod.typ": *

== Einführung und Architektur <h1:einfuehrung:cl-numbered>

#meta-teaser[Wie lassen sich mehrsprachige Bücher in Typst pflegen und synchron als PDF, EPUB, HTML und Obsidian-Vault publizieren?] <teaser:intro>

#h3-cursive[Zielsetzung] <h2_id_2>

- Die erstellten PDF-Dokumente sollen bis ins Detail kontrollierbar und definierbar sein.<p_id_3>

- Die Umgebung soll die effiziente Bereitstellung von Dokumenten in mehreren Sprachen ermöglichen.<p_id_4>

- Der Fokus liegt auf Textinhalten, mathematische Formeln werden nicht unterstützt.<p_id_5>

- Aus einer einzigen Quelle sollen vollautomatisch Print-PDF, EPUB 3, Web-HTML und vernetzte Obsidian-Wissensgraphen erzeugt werden.<p_id_6>

- Es sollen ausschliesslich Open-Source-Komponenten zum Einsatz kommen.<p_id_7>

#h3-cursive[Entstehungsgeschichte und Architektur] <h2_architektur>

#dropcap-par[Zu Beginn nahm ich an, dass der EPUB-3-Standard eine sinnvolle Basis sein könnte, und habe mit allerlei PDF-Generatoren versucht, ein komplexeres Format zu erstellen. Dies gelang mir einzig mit dem Prince-Generator einigermassen, was leider nicht Open Source ist und auch sehr aufwendig werden kann, wenn die Vorgaben komplex sind. Die Idee war für mich verlockend: eine Single Source of Truth im EPUB-3-Format, und daraus sollten die PDF-Formate erstellt werden. Ein Buch wäre so automatisch als Print-Medium wie auch als EPUB verfügbar. Da ein EPUB intern HTML verwendet, war die Einbindung von OmegaT als Übersetzungsumgebung gut unterstützt. Diesen Ansatz musste ich irgendwann als gescheitert betrachten, da die mir verfügbaren Open-Source-PDF-Generatoren eine präzise Gestaltung von PDF-Formaten nicht unterstützt haben.] <p_id_9>

Also habe ich meinen Blickwinkel darauf gerichtet, welche Umgebungen es überhaupt gibt, die eine effiziente und präzise Umsetzung von PDF-Formaten erlauben. Dabei bin ich auf Typst gestossen, das meistens in akademischen Umgebungen verwendet wird und unter vielem anderen auch die Darstellung von mathematischen Formeln erlaubt. Auf jeden Fall unterstützt Typst die Umsetzung von Texten nach PDF bestens – man muss ja nicht das ganze Funktionsspektrum nutzen. Ein weiterer grosser Vorteil von Typst liegt in seinen Möglichkeiten zur Standardisierung und Vereinheitlichung von Formaten. Bei der Übersetzung einer ganzen Buchreihe mit ähnlichen oder gleichen Formaten kann man so auf eine einzige Bibliothek von Formatierungsfunktionen zurückgreifen, und alle Bücher der Reihe werden in allen Sprachen gleich formatiert, sofern die Sprachen von links nach rechts und von oben nach unten geschrieben werden.<p_id_10>

Allerdings konnte ich zunächst meine OmegaT-Übersetzungsumgebung nicht auf Typst-Dateien anwenden, es gab keine Filter mit ausreichender Funktionalität. Also habe ich ein Programm geschrieben, das Typst-Dateien in eine für OmegaT lesbare Struktur bringt. Dabei erhält jeder Absatz in Typst ein Label mit einer ID, und diese ID ist dann der Schlüssel zu den Texten in OmegaT. Die Book-Flow-Engine nimmt das Originaldokument und die übersetzten Texte und erstellt daraus sowohl die übersetzte Typst-Struktur als auch direkt PDF, EPUB 3, HTML und einen Obsidian-Vault.<p_id_11>

Damit ist das Typst-Originaldokument meine "Single Source of Truth" und gibt die Struktur sowie das Format für alle daraus abgeleiteten Sprachen und Zielformate vor.<p_id_12>

Da alle Ausgabekanäle (PDF, EPUB, HTML und Obsidian) aus demselben semantischen Dokumentenbaum gespeist werden und ein gemeinsames Master-Stylesheet (`styles.css`) teilen, bleiben Inhalt, Querverweise und Gestaltung über alle Medien hinweg synchron.<p_id_13>

#question-cursive[Warum scheitert das einfache Kopieren von Typst-Dateien bei wachsenden Buchprojekten?] <q:intro>

#dropcap-par[Wer ein Buch oder eine umfangreiche Dokumentation in Typst schreibt und in mehrere Sprachen übersetzen möchte, stösst schnell auf ein klassisches Problem. Kopiert man die `.typ`-Dateien für jede Sprache und übersetzt direkt im Quelltext, laufen Layout und Inhalt auseinander.] <p:intro-1>

Jede spätere Anpassung an Schriftgrössen, Abständen oder Makros muss dann mühsam in jeder einzelnen Sprachdatei nachgezogen werden. Gleichzeitig fehlen in einem reinen Texteditor wichtige Werkzeuge professioneller Übersetzer wie Translation Memories und Terminologie-Datenbanken. <p:intro-2>

#h3-cursive[Die Lösung: Trennung von Inhalt und Layout] <h2:loesung>

#dropcap-par[Book-Flow schlägt eine Brücke zwischen der modernen Satzwelt von Typst, etablierten Übersetzungsprogrammen (CAT-Tools) und dem Multi-Channel-Publishing. Statt rohe Typst-Dateien manuell zu duplizieren, extrahiert die Engine ausschliesslich die übersetzbaren Texte in standardisierte Java-`.properties`-Dateien.] <p:loesung-1>

Beim Build-Schritt setzt Book-Flow die Zieltexte wieder exakt in die ursprüngliche Struktur ein und erzeugt daraus in einem Durchgang druckfertige PDFs, EPUB-3-E-Books, Webseiten sowie verlinkte Obsidian-Notizen – auf Wunsch inklusive individuellem Käufer-Wasserzeichen (Social DRM). <p:loesung-2>

#h3-cursive[Mehrwert für Verlage und Produktion] <h2:verlage>

#dropcap-par[In klassischen Verlagsabläufen verursacht jede zusätzliche Sprachausgabe erhebliche Nachsatz- und Korrekturkosten. Wird ein Buch in drei Sprachen und vier Formaten (Print, EPUB, Web, Wissensdatenbank) gepflegt, entstehen zwölf getrennte Dateien, die bei jeder Textänderung manuell synchronisiert werden müssen.] <p:verlag-wirt-1>

Book-Flow reduziert diesen Aufwand auf eine einzige Quelldatei. Layout-Anpassungen an Typografie, Seitenrändern oder Cover-Elementen werden einmalig in der Vorlagenbibliothek vorgenommen und wirken sich beim nächsten Build automatisch auf sämtliche Sprachen und Ausgabeformate aus. <p:verlag-wirt-2>

- *Keine Nachsatzkosten*: Neue Sprachen oder späte Textkorrekturen erfordern keinen manuellen Eingriff in das Layout. <p:verlag-list-1>

- *Neue digitale Erlösquellen*: Neben Print-PDF und EPUB 3 entstehen auf Knopfdruck Web-Editionen sowie vernetzte Obsidian-Wissensgraphen als hochwertiges Bonus- oder Zusatzprodukt. <p:verlag-list-2>

- *Volle Unabhängigkeit*: Durch den rein offenen Technologie-Stack (Python, Typst, `.properties`, HTML/Markdown) bleibt der Verlag dauerhaft frei von proprietären Cloud-Plattformen oder Lizenzgebühren. <p:verlag-list-3>

#h3-cursive[Tool-Unabhängigkeit (Loose Coupling)] <h2:loose-coupling>

#dropcap-par[Das System ist bewusst nicht an ein bestimmtes Übersetzungsprogramm gebunden. Da als Austauschformat gewöhnliche `.properties`-Dateien dienen, lässt sich der Workflow problemlos mit Programmen wie OmegaT, Poedit, Weblate oder Crowdin verbinden.] <p:coupling-1>

Wechselt ein Autor später das Übersetzungswerkzeug, bleiben sämtliche Typst-Quelldateien und die Projekt-Konfiguration unverändert. <p:coupling-2>

== Arbeitsplätze: Web-Studio & Desktop-App

Book-Flow stellt Autoren, Übersetzern und Verlegern eine einheitliche Oberfläche auf Basis von SvelteKit und FastAPI zur Verfügung:

- *Autoren-Arbeitsplatz:* Split-Screen mit Typst-Syntax-Highlighting, Linter-Prüfung beim Speichern und Live-PDF-Vorschau inklusive bidirektionaler 1-Klick-Synchronisation zwischen Quelltext und PDF-Seite.
- *Offline-Desktop-App (Tauri v2):* Autoren können lokale Buchordner direkt öffnen, ohne Serververbindung schreiben und Entwürfe lokal mit dem installierten Typst-CLI kompilieren.
- *Kunden-Bücherregal:* Käufer erhalten nach dem Stripe-Checkout dauerhaften Zugriff auf ihre erworbenen Editionen mit personalisiertem On-Demand-Wasserzeichen.

