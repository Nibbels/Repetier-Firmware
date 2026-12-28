# Solo X44 · Z-Bereitschaft und der letzte COMPA-Doppeldienst

**2.652 von 2.653 TX-Stellen bestehen ohne weitere Schrittbedingung.** Auch 0x30d86 besteht für alle Schrittfolgen, wenn das Verhältnis der geometrischen Extrusionskompensation (ECMP) null ist. Für beliebige ECMP reicht an dieser letzten Stelle weiterhin eine erste COMPA-Auswahl frühestens 87 Takte nach TX. Es gelten die [Bedingungen der laufenden Queue](solo_guard.md), die [Kosten der Achsprüfung](solo_guard_axes.md) und die Begrenzung auf die erste Empfangslücke.

## Warum der lange Z-Aufweckzweig entfällt

Der [Prüfer](solo_guard_wake.py) kontrolliert den regulären Start, die direkten Schreibstellen für drei Zustände und die sieben verschiedenen aktiven IRQ-Routinen mit 8.710 erreichbaren Befehlen. Wie bisher werden gültige Objekte, Indizes, Register und Stack vorausgesetzt. Insbesondere dürfen indirekte Schreibzugriffe keine fremden Zustandsfelder überschreiben.

- Ein referenziertes Z ist bereit. Nur 0x1324c setzt die Referenz, nach dem Bereitschaftstest bei 0x131e2 unter gesperrten Interrupts. Beim Abschalten löscht der Aufruf bei 0x228ee die Referenz vor dem Entzug der Bereitschaft bei 0x22906.
- Ein bereites Z ist eingeschaltet. Die Aufweckroutine erweitert die eingeschalteten Kanäle oder kopiert sie nach Ablauf der Wartezeit in die Bereitschaftsmaske. Die übrigen Treiber ändern das Z-Bit nicht.
- Fehlt bei 0x36c48 die Bereitschaft, führt 0x36c84 deshalb nach 0x36c98. Damit genügen bei 0x268a4 höchstens 789 eigene Takte bis zur zweiten Auswahl und bei 0x30d8a höchstens 902 bis zur ersten. Beide bestehen mit COMPA ab Takt 1.

## Was bei 0x30d86 offen bleibt

Ein einzelnes COMPA ist abgedeckt. Bei zwei Diensten muss der erste vor der erneuten Timerfreigabe abschalten. Der Fehlerpfad bei 0x25ada ist dann ausgeschlossen. Die gleichen Sperr-, Fehler- und Intervallwerte würden auch den Neustart verhindern. Auf dem verbleibenden Abschaltpfad über 0x25bf4 ist der E-Wartezähler null. Beim Neustart führt sein Test bei 0x1e0ac direkt nach 0x1e0de. Mit ECMP-Verhältnis null sind es höchstens 747 eigene Takte bis zur dritten Auswahl. Die erste Lesung ist dann spätestens bei 84 + 168 + 234 + 747 + 33 = **1.266 Takten** abgeschlossen.

Für eine verbleibende Überschreitung der Rechenschranke müssen alle folgenden Bedingungen zusammentreffen.

- Das erste COMPA gewinnt die erste Auswahl nach TX. Timer1 gibt COMPA beim E-Grundschritt erneut frei und ein zweiter Dienst verdrängt RX.
- Mindestens eine XY-Achse ist aktiv, aber weder X noch Y entscheidet sich für einen Schritt. Nominales Z ist inaktiv. Eine solche Phase ist bei E als Hauptachse möglich. Bei Schrittzahlen X = 1, Y = 1, Z = 0, E = 3 beginnt die Schrittrechnung beispielsweise mit X- und Y-Fehler 1 und E-Fehler 0. Im ersten Takt wird nur E fällig.
- Das ECMP-Verhältnis ist ungleich null und eine ausstehende Z-Korrektur erreicht ihre zeitliche Freigabe. Bei nur einer aktiven XY-Achse müssen zusätzlich ein Extra-E-Schritt und ein Z-Korrekturimpuls zusammenkommen.

Die gemeinsame Erreichbarkeit mit den Interruptzeiten ist offen. Die fehlende Schranke belegt keinen Empfangsverlust. Wie zuvor im Verzeichnis der Prüfer ausführen.

```sh
python3 -B solo_guard_wake.py /pfad/zu/1b16d032 /pfad/zu/four
```

Der Befund betrifft das experimentelle X44-ELF. `releaseProof=False`.
