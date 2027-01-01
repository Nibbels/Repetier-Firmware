# Quelltest der Protokoll- und Planergrenzen auf f37aed6b

[reloc_contract.py](reloc_contract.py) prüft den [Schichtstand](https://github.com/Nibbels/Repetier-Firmware/commit/f37aed6bc53913fe7100cc0869e352e302e53b6a)
mit [Cs Prüfern](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/source_contract.py) aus 0aaa5d15.
Der Vergleich von Firmware, Empfängertest und beiden UART-Modulen mit
c48c392c erlaubt genau fünf geänderte Firmwaredateien.
Die beiden Git-Bäume für Repetier und tests, 200 Sketchdateien,
21 Eingaben des Planerprüfers, alle Dateien von C und die Rahmenfolge
sind gebunden. Der aus den neuen Quellen gebildete Planertest hat
unverändert SHA-256 `143145ca0a5bda5439e80970e4b4119fbf2072c9ad0596c6bcc07d5090693a2e`.
Die Änderung der Schichthöhen liegt außerhalb seines Ausschnitts.

* 80 erste und 4.560 zweite Anschlussprüfungen, 29.600 Paare,
  je 40 vorbelegte, gesperrte und verspätete Fälle sowie 80
  Wiederanlaufkontrollen bestanden.
* 570 V1-, 381 bedingte V2- und 27 Störfälle bestanden. In den
  [V1-Fenstern](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/recovery.md) ohne zwischenzeitliche
  Entnahme benötigen N58 bis N62 einschließlich der Wiederholung
  bis zu 223 Ringplätze. Mit N63 steigt der Bedarf auf 261.
  Sechs der 96 Restlängen führen in dieser Belastungsprobe zum
  vorgesehenen Stopp. Eine zusätzlich rechtzeitig gelesene
  Restfolge kann das Ergebnis ändern.
* 213 von 217 einzelnen Lücken mit bekanntem Folgerahmen und
  215 von 218 Prüfsummenfehlern repariert. 218 Duplikate jeweils
  ohne zweiten Auftrag. [Formatwechsel](reloc_v2.md) gesondert beurteilt.
  Alle sechs einheitlich binären Kontrollen gelingen.
* [675 Fälle mit verzögertem Eingang](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/recovery_delayed.py).
  Neun bedingte Stopps und neun Gegenproben mit vorgezogenem Lesen
  wie auf dem vorigen Stand. Diese Ergebnisse sind Quelltests.
  Weder die konkrete Zeit bis zum nächsten Lesen noch das Verhalten
  des Servers bei einer Lücke um M400 folgt daraus.

Unter Linux, CPython 3.12 mit aktiven Assertions, NetworkX 3.4.2
und g++ verwenden. Der Modulsuchpfad enthält den Forschungsordner
`research/task0032-ports` von A und denselben Ordner von C.
Das Verzeichnis `parallel/c` enthält den unveränderten Stand von C.
Die beiden Argumente sind ein Git-Arbeitsverzeichnis mit den drei
Commits und die vollständige neue Commit-ID. Gelesen wird aus Git.
Keine Gerätefreigabe. `releaseProof=False`.
