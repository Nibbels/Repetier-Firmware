# Solo X44 · Welche Vordergrundstellen vor einem verschachtelten TX vorkommen

**Die CPU führt 55 der 133 Vordergrundstellen aus den 511 Paaren aus. An zwölf davon übernimmt Timer1 tatsächlich. Bei jeder dieser Übernahmen ist der Sendeinterrupt abgeschaltet.** Auf #2997 und #1433 bleibt er in diesem Fall bis zur Rückkehr des Timer1 abgeschaltet. Das erklärt den [fehlenden Paartreffer](solo_pair_audit_timers.md) bereits am äußeren Interrupt.

## Was unabhängig von den Druckfahrten gilt

Der [Prüfer](solo_pair_audit_admission.py) wiederholt die [Selbstsperre](solo_irq_mask.md) und die [indirekten Schreibziele](solo_irq_objects.md) für beide HEX-Dateien. Die lokalen Stackablagen und die übrigen 56 indirekten Stellen erreichen UCSR0B bei 0x00c1 unter den dort genannten Bedingungen nicht. Bei den direkten STS findet sich im gesamten Kontrollfluss der acht Vektoren genau eine Stelle. Sie gehört zu Vektor 26 und schreibt bei 0x29f18 den Wert nach ANDI mit 0xdf zurück. Alle Wege dorthin durchlaufen die Löschung von Bit 5. Die Gegenproben verändern ein Schreibziel in Timer1 und den Maskenbefehl im Sendedienst. Beide Änderungen werden in beiden Bildern erkannt.

Beginnt Timer1 mit gelöschtem UDRIE0, kann kein dazwischen ausgeführter Interrupt das Bit setzen. Vor der Rückkehr kann auch der Vordergrund keinen neuen Sendepuffer veröffentlichen. Das gilt selbst bei später frei werdendem Datenregister. **Der Ausschluss hängt am Zustand beim Timer1-Eintritt.** Für eine beliebige andere Ausführung an derselben Programmadresse müsste dieser Zustand erneut begründet werden.

## Welche Stellen die Simulation erreicht

Der [Beobachter](solo_pair_audit_foreground.py) zählt separat ausgeführte Befehle, offene Auswahlpunkte vor der Entscheidung und tatsächliche Timer1-Eintritte. Bei einem offenen Punkt sind I in SREG und OCIE1A gesetzt und die Nachsperre nach SEI oder RETI ist abgelaufen. Ein bereits fälliger Vergleich wird für diese Spalte nicht verlangt. Auch wenn ein anderer Interrupt gewinnt, bleibt der Zustand vor dessen Ausführung im Zähler. Die Queue-Spalten verlangen mindestens eine belegte Zeile zum Beobachtungszeitpunkt. Der Prüfer gleicht die wirklichen Übernahmen nach Adresse, Druckphase und Queue-Zustand gegen die unveränderten Timer1-Spuren ab.

| Ausgangsmenge | Stellen | Ausgeführt | Davon N15 bis M114 | Offener Punkt | Offen mit Queue | Offen mit Queue und UDRIE0 | Tatsächlich Timer1 | Davon UDRIE0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 511 Paare, bis 84 Takte | 133 | 55 | 32 | 44 | 30 | 8 | 12 | 0 |
| 460 Paare, bis 74 Takte | 109 | 42 | 29 | 36 | 27 | 7 | 9 | 0 |
| Je 30 mit zusätzlicher Timer1-Bedingung | 14 | 4 | 4 | 4 | 4 | 0 | 0 | 0 |

Jede Zahl zählt verschiedene Adressen über alle vier Fahrten. Offenheit und Übernahme sind getrennte Abfragen. Eine Stelle kann bei einem Besuch eine gefüllte Queue und gesetztes UDRIE0 sehen und bei einem anderen mit gelöschtem UDRIE0 durch Timer1 unterbrochen werden.

Alle acht Stellen mit gleichzeitig offenem Punkt, belegter Queue und gesetztem UDRIE0 liegen in `Commands::serviceStrainGauge`. Es sind 0x90ee, 0x90f0, 0x91de, 0x91e0, 0x92a4, 0x92a6, 0x93a8 und 0x93aa. Die 58 entsprechenden Beobachtungen je Lauf liegen **vor N15**. Allein nach der Vordergrundadresse gehören hierher 35 der 511 bzw. 31 der 460 Paare. An keiner dieser 58 Gelegenheiten wird Timer1 tatsächlich ausgewählt.

Bei den 14 Sonderstellen fallen die tatsächlich erreichten vier in die Heizungs- und Temperaturprüfung. Die Spalten mit Ausführungen zählen die vier Läufe pro Bild inklusive ihres gemeinsamen Vorlaufs. In jedem Lauf gelten dieselben Adressen für die frühe Rückkehr.

| Funktion | Adressen | Pro Adresse ausgeführt | Davon N15 bis M114 |
|---|---|---:|---:|
| HAL::setHeaterDuty | 0xe436, 0xe438 | 96 | 84 |
| TemperatureController::sampleForControl | 0x1f412, 0x1f414 | 714 | 168 |
| GCodeCommands::rejectLegacySimulation | 0xf08a, 0xf08c | 0 | 0 |
| PrintPause::dispatchPendingMotion | 0x1d58a, 0x1d58c | 0 | 0 |
| PrintLine::runGuardedMoveTo | 0x242ee, 0x242f0 | 0 | 0 |
| ThermalEmergency::confirm | 0x2b4f6, 0x2b4f8 | 0 | 0 |
| Calibration::moveZ | 0x32624, 0x32626 | 0 | 0 |

Die vier ausgeführten Adressen gehören zu zehn der 30 Paare. An allen vier gibt es offene Punkte mit gefüllter Queue. Der Temperaturpfad bleibt daher bei einer Untersuchung anderer Hostzeitpunkte relevant.

## Verteilung im Druckfenster

Von den 32 ausgeführten Stellen zwischen dem Start von N15 und dem Start von M114 entfallen zwölf auf `Commands::serviceStrainGauge`, fünf auf `HAL::setHeaterDuty` und je drei auf `sampleForControl`, `tryThermalWatchdogFeed` und `servicePrintFeatures`. Je zwei betreffen `PrintLine::prepareQueueMove` und `Printer::needsCMPwait`. Die letzten zwei gehören zu den AVR-Hilfsroutinen bei 0x3bbf8 und 0x3be36. Der Prüfer gibt die gesamte Verteilung einschließlich unbesuchter Funktionen aus und ordnet bei überlappenden Laufzeitsymbolen nach der nächstliegenden Textmarke zu.

Bei allen **72.984 offenen Punkten im Druckfenster** bleibt UDRIE0 aus. Der Beobachter zählt vor der Interruptauswahl und würde auch ein erst im nächsten Interrupt gelöschtes UDRIE0 erfassen. Die Zahlen gelten je Bild mit dem gemeinsamen Vorlauf in jeder Fahrt.

| Pause | Timer1-Eintritte an einer der 133 Stellen | Davon N15 bis M114 | Offene Punkte N15 bis M114 |
|---|---:|---:|---:|
| 0 ms | 56 | 11 | 15.557 |
| 200 ms | 60 | 15 | 16.641 |
| 275 ms | 62 | 17 | 18.020 |
| 500 ms | 63 | 18 | 22.766 |

## Wiederholung

Die Eingaben entsprechen dem [Timerabgleich](solo_pair_audit_timers.md), einschließlich der dort erzeugten Datei `origins.json`. Je Bild einen neuen Ordner verwenden. Die neun bisherigen Spuren bleiben auch mit diesem Beobachter bytegleich. Die Ergebnisse beziehen sich auf die festen Eingaben und die genannten Vektor- und Speicherbedingungen. Es folgt keine allgemeine Streichung von Paaren. `releaseProof=False`.

```sh
for program in arduino native
do
    python3 -B "$R/solo_pair_audit_foreground.py" origins.json "$program" "$BUILD" "$REF" "$ZIP2992" "$BOOT" "$OBJDUMP" 2997.zip 1433.zip "fg-$program"
done
python3 -B "$R/solo_pair_audit_admission.py" 2997.zip 1433.zip origins.json fg-arduino fg-native
```
