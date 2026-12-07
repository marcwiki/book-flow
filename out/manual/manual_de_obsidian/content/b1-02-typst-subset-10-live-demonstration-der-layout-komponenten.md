---
title: "Live-Demonstration der Layout-Komponenten"
source_file: 02_typst_subset.typ
level: 2
role: leaf
lang: de
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-live-demo-cl-numbered" class="numbered"><span class="number">10.</span><span class="text">Live-Demonstration der Layout-Komponenten</span></h2>

^h2-live-demo-cl-numbered

<p class="first-normal wide typst-dropcap-par">Die folgende Übersicht zeigt das Zusammenspiel von zweispaltigen Zeilen und Dialog-Makros im mehrsprachigen Satz:</p>

^p-demo-1

<div class="two-column-row typst-two-column-row"><span class="label"></span><span class="text">Schreibt den deutschen Ausgangstext einmalig mit festen Labels.</span></div>

^row-demo-1

<div class="two-column-row typst-two-column-row"><span class="label"></span><span class="text">Extrahiert alle Segmente verlustfrei in `.properties`-Dateien und baut daraus PDF, EPUB, HTML und Obsidian-Vault.</span></div>

^row-demo-2

<p class="speaker typst-speaker">Autor:</p>

^spk-author

<p class="first-normal wide typst-dropcap-par">Ich habe gerade im dritten Kapitel einen neuen Absatz eingefügt. Muss ich jetzt alle Übersetzungen neu ordnen?</p>

^p-dlg-1

<p class="speaker typst-speaker">Übersetzer:</p>

^spk-translator

<p class="first-normal wide typst-dropcap-par">Nein, dank der festen Labels bleiben alle bestehenden Sätze im Translation Memory erhalten.</p>

^p-dlg-2

<p class="small-note typst-small-note">Hinweis: Alle gezeigten Blöcke stammen direkt aus der eingebetteten Vorlagen-Bibliothek unter `/lib/mod.typ`.</p>

^note-demo

<div class="summary-box typst-summary-box"><span class="title">Merksatz:</span><span class="text">Stabile Labels und ausgelagerte Makros sorgen dafür, dass Übersetzer im CAT-Tool ausschliesslich reinen Inhalt bearbeiten, während das Buchlayout zentral gesteuert bleibt.</span></div>

^box-bp-summary
