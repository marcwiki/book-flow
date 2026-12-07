---
title: "Entstehungsgeschichte und Architektur"
source_file: 01_overview.typ
level: 2
role: leaf
lang: de
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-architektur-cl-numbered" class="numbered"><span class="number">2.</span><span class="text">Entstehungsgeschichte und Architektur</span></h2>

^h2-architektur-cl-numbered

<p class="first-normal wide typst-dropcap-par">Zu Beginn nahm ich an, dass der EPUB-3-Standard eine sinnvolle Basis sein könnte, und habe mit allerlei PDF-Generatoren versucht, ein komplexeres Format zu erstellen. Dies gelang mir einzig mit dem Prince-Generator einigermassen, was leider nicht Open Source ist und auch sehr aufwendig werden kann, wenn die Vorgaben komplex sind. Die Idee war für mich verlockend: eine Single Source of Truth im EPUB-3-Format, und daraus sollten die PDF-Formate erstellt werden. Ein Buch wäre so automatisch als Print-Medium wie auch als EPUB verfügbar. Da ein EPUB intern HTML verwendet, war die Einbindung von OmegaT als Übersetzungsumgebung gut unterstützt. Diesen Ansatz musste ich irgendwann als gescheitert betrachten, da die mir verfügbaren Open-Source-PDF-Generatoren eine präzise Gestaltung von PDF-Formaten nicht unterstützt haben.</p>

^p-id-9

Also habe ich meinen Blickwinkel darauf gerichtet, welche Umgebungen es überhaupt gibt, die eine effiziente und präzise Umsetzung von PDF-Formaten erlauben. Dabei bin ich auf Typst gestossen, das meistens in akademischen Umgebungen verwendet wird und unter vielem anderen auch die Darstellung von mathematischen Formeln erlaubt. Auf jeden Fall unterstützt Typst die Umsetzung von Texten nach PDF bestens – man muss ja nicht das ganze Funktionsspektrum nutzen. Ein weiterer grosser Vorteil von Typst liegt in seinen Möglichkeiten zur Standardisierung und Vereinheitlichung von Formaten. Bei der Übersetzung einer ganzen Buchreihe mit ähnlichen oder gleichen Formaten kann man so auf eine einzige Bibliothek von Formatierungsfunktionen zurückgreifen, und alle Bücher der Reihe werden in allen Sprachen gleich formatiert, sofern die Sprachen von links nach rechts und von oben nach unten geschrieben werden.

^p-id-10

Allerdings konnte ich zunächst meine OmegaT-Übersetzungsumgebung nicht auf Typst-Dateien anwenden, es gab keine Filter mit ausreichender Funktionalität. Also habe ich ein Programm geschrieben, das Typst-Dateien in eine für OmegaT lesbare Struktur bringt. Dabei erhält jeder Absatz in Typst ein Label mit einer ID, und diese ID ist dann der Schlüssel zu den Texten in OmegaT. Die Book-Flow-Engine nimmt das Originaldokument und die übersetzten Texte und erstellt daraus sowohl die übersetzte Typst-Struktur als auch direkt PDF, EPUB 3, HTML und einen Obsidian-Vault.

^p-id-11

Damit ist das Typst-Originaldokument meine "Single Source of Truth" und gibt die Struktur sowie das Format für alle daraus abgeleiteten Sprachen und Zielformate vor.

^p-id-12

Da alle Ausgabekanäle (PDF, EPUB, HTML und Obsidian) aus demselben semantischen Dokumentenbaum gespeist werden und ein gemeinsames Master-Stylesheet (`styles.css`) teilen, bleiben Inhalt, Querverweise und Gestaltung über alle Medien hinweg synchron.

^p-id-13

<p class="question-cursive typst-question-cursive">Warum scheitert das einfache Kopieren von Typst-Dateien bei wachsenden Buchprojekten?</p>

^q-intro

<p class="first-normal wide typst-dropcap-par">Wer ein Buch oder eine umfangreiche Dokumentation in Typst schreibt und in mehrere Sprachen übersetzen möchte, stösst schnell auf ein klassisches Problem. Kopiert man die `.typ`-Dateien für jede Sprache und übersetzt direkt im Quelltext, laufen Layout und Inhalt auseinander.</p>

^p-intro-1

Jede spätere Anpassung an Schriftgrössen, Abständen oder Makros muss dann mühsam in jeder einzelnen Sprachdatei nachgezogen werden. Gleichzeitig fehlen in einem reinen Texteditor wichtige Werkzeuge professioneller Übersetzer wie Translation Memories und Terminologie-Datenbanken.

^p-intro-2
