# H1 · Folgefahrt nach tieferem Minimum und M400

Stand 02.01.2027, RF2000-X44 Solo, 64cd6eef. Aufbau wie beim
[Restarbeitsnachweis](reloc_drain_variation.md). Beide X44-ELF-Paare
und die 20 dort abgeglichenen Dateien geprüft. Der Hosttest erweitert
die Fixture aus task0043-fresh-runtime. Er benutzt u.a. die Körper von
serviceStrainGauge, recalculateZCompensation, stepSlowedZCompensation,
serviceCorrectionBetweenSlots, needsCMPwait, waitForMotion und
finishMotion. C++11 mit UBSan, alle Assertions aktiv.

## Beobachtung

Ein tieferes zulässiges Minimum bei 192 statt 256 Z-Schritten ist
gemeldet, die zuvor veröffentlichte Korrektur vollständig gefahren,
E leer. Das erste M400 darf sofort zurückkehren. Die nächste DMS-
Bedienung setzt den SenseOffset zurück. Auch ein direkt davor
ausgeführter CMP-Tick ändert daran nichts. Bis zur folgenden
Neuberechnung bleibt das alte Ziel gültig. Eine flache XY-Folgefahrt
kann in diesem Fenster noch die alte Höhe verwenden.

Die 960 Kombinationen setzen sich so zusammen

- SenseOffset 0, 13, 25, 100 oder 180 µm bei 1.280 Schritten/mm.
  Die 192 Fälle mit 13 µm durchlaufen die Lernentscheidung mit
  eingespeisten Druckwerten. Die übrigen Werte sind vorgegeben.
- Konstanter Meshanteil −8, 0 oder +9, Tick vor DMS ja oder nein.
- 0, 1, 23 oder 80 X/E-Gelegenheiten vor dem neuen Ziel und danach
  1, 5, 45 oder 250 auf derselben Höhe. Regulärer Z-Dienst oder
  Dienst zwischen den Slots, jeweils bei gegebener Berechtigung.

In 576 so gewählten Fällen beginnt die Fahrt mit einer noch wirksamen
alten Korrektur. Das ist keine Häufigkeit im Druck. Nach Veröffentlichung
bleibt die normale Queue frei, während ein M400 bei offener Korrektur
warten muss. Der gelernte Fall erfordert 17 Schritte, der größte 230.
480 Fälle übergeben einen Rest an die abschließende Wartefunktion.
Alle 960 enden ohne Rest und ohne neue Minimum-Anforderung, bei
Motorzähler und mitgezählten Z-Impulsen exakt am neuen Ziel.
Alle drei Gegenproben schlagen an, wenn die nächste Neuberechnung,
der Zwischen-Slot-Dienst oder das letzte M400 entfernt wird.

Die Fixture liefert den bereits gefahrenen Höhenwechsel, die
Slot-Auswahl, eine bereite Achse und je eine zulässige Gelegenheit
pro gewähltem Dienst. Sie misst weder die AVR-Zeit bis zum neuen Ziel
noch die reale Häufigkeit solcher Gelegenheiten. Der Folgetest
beurteilt den Z-Verlauf, keine Advance- oder E-Dauerlast.

## Wiederholung

Vom Forschungsordner research/task0032-ports mit den bisherigen
Importpfaden und unverändertem Firmware-Checkout ausführen.

    python3 -B parallel/a/reloc_lower_follow.py "$FW" 3006.zip 1442.zip 3007.zip 1443.zip

SHA-256 der Standardausgabe
`abdc3c9a7f6ed92523888c91b432f9150c89c9712b677b27ac610ca64a6d8ce1`.
