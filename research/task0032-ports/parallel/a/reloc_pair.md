# Erkennen unveränderter Programme und Eingaben der Bewegungsprüfungen

[Vergleich](reloc_pair.py) unter Python ab 3.11 mit aktiven Assertions.
Pro Aufruf ein vollständiges Archivpaar und dessen unabhängig
erfasste Revision und ZIP-Prüfsummen. Der erste Lauf liefert den
Vergleichswert. Der folgende Aufruf verlangt mit `--expect` genau
diesen Wert. Jede tatsächliche P0-Entscheidung gehört weiter zum
geprüften Stand. Für die Gleichheit der Ausführungen zählen folgende
Gruppen.

* Alle vier Zielvarianten getrennt nach Arduino und Native.
  Jeweils vollständiges ELF einschließlich Debug-Informationen,
  Anwendungs-HEX, EEPROM, Recovery-Text, Linkerskript, Symbole,
  Verifikation, alle Befehlszeilen mit Adresse und Maschinenbytes,
  Abschnitts- und Verbrauchsangaben aus der Bauübersicht. Dazu bei
  Arduino beide Bootladerdateien und 200 Sketch-Quellen je Variante.
  Bei Native die gelesenen Abhängigkeiten samt Prüfsumme.
* Ergebnisse von 0039 zum Bauvergleich und zu Timer0, einschließlich
  der Bedingungen und Gegenproben. Jeder native Bericht verweist
  auf das jeweilige Arduino-Archiv.
* 22 JSON-Berichte zu 0032. Die große Schuldenprüfung wird
  fortlaufend bis zur Revision und Metadatentabelle gehasht.
  Damit gehen auch alle Zeitfolgen ein. Außerdem 18 Protokolle
  und alle 174 Quelldateien des Mesh-Prüfpakets. Dessen innere
  Prüfsummen werden gegen die enthaltenen Dateien geprüft.
* Getrennt geprüft werden die wechselnden Revisionsangaben, die
  Verweise auf Listing, Map, native Eingabeprüfung und Archiv sowie
  der Hash des inneren Quellpakets. Die verstrichene Host-Laufzeit
  und die Reihenfolge der parallelen Logzeilen zur E-Schuld tragen
  keine Firmwarezeit. Die Reihenfolge der Ereignisse in den
  Messdaten bleibt erhalten.

Die Map und die Auswertung der nativen Eingaben bleiben Teil der
[separaten Bauprüfung](reloc_native.md). Das Verfahren erlaubt allein
keine Aussage über die Gleichwertigkeit eines neuen Compilers oder
eines geänderten P0-Prüfers.

Kontrollpaar #3005 und #1441 zu 25b4c05f.
Vergleichswert `132cf6f74971e614f62a72660ec8b44a7de8f2a50e002399648d1c65c853bd16`.
Bei #3004 und #1440 stimmen die acht Programmdateien mit dem
Kontrollpaar überein. Das frühere Paar scheitert trotzdem wie
vorgesehen. Im Arduino-Archiv fehlen der vollständige E-Bericht
und das gemeinsame Zeitfenster.
