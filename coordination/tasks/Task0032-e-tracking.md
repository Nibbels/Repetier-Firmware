# Task0032 · Wie lange die Extruderausgabe hinter dem Soll zurückbleiben kann

## Ergebnis für das gemeinsame RF2000-Programm

Für die [0,20-mm-Folgen](Task0032-ack-phase.md) gilt unter den unten genannten Voraussetzungen bei 36 Timer0-Ticks und höchstens 22 offenen Mikroschritten folgende Zeitgrenze. Bleibt ein angeforderter Stand in Bewegungsrichtung bestehen, erreicht ihn die Ausgabe bis auf **einen Schritt in höchstens 151.320 CPU-Takten** (9,46 ms bei 16 MHz). Ein angeforderter vollständiger Abbau von bis zu 22 Schritten nach Freigabe des Vorhalts dauert ohne weitere Buchungen höchstens **157.977 Takte** (9,87 ms). Die Zeit beginnt jeweils an der wirksamen Übergabe an den Timer. Sie enthält keine Wartezeit bis zur Anforderung des Abbaus.

Die Position zählt steigende E-Flanken am simulierten Ausgang. Schlupf, Druck im Hotend und ein sichtbarer Versatz lassen sich daraus nicht bestimmen. Eine einzelne Gegenbewegung bei aktivem Advance darf [laut Entscheidung vom 20. Dezember](Task0032-point5.md#h1--ein-e-mikroschritt-und-die-endsumme) bis zum nächsten Auftrag im Saldo bleiben. Ohne neuen Auftrag oder ausdrücklichen Abbau ist ihre Wartezeit unbegrenzt.

## Welche Zeitgrenze bei einem veränderlichen Soll gilt

Sei S die vorzeichenbehaftete Summe aus Basisschritten, ECMP und aktuellem Vorhalt. P zählt die vorzeichenbehafteten E-Flanken. An den Übergabepunkten ist der offene Saldo p = S − P. Vergleiche mit der reinen Basissumme müssen zusätzlich den Vorhalt herausrechnen. Die [Ausgabe](../../Repetier/ExtrusionOutput.h) und die [Timer0-COMPA-Routine](../../Repetier/HAL.cpp) verrechnen Änderungen beider Richtungen im selben Saldo. Während der kurzen unteilbaren STEP-Ausgabe zählt die steigende Flanke. Der anschließende Speicherzugriff ist keine zweite Bewegung.

Angenommen, die geforderte Position liegt bei Übergabe d ≥ 2 Schritte voraus. Solange das Soll diese Position mindestens hält und die Ausgabe noch mehr als einen Schritt davon entfernt ist, bleibt der Saldo in derselben Richtung mindestens zwei. Damit ist der [Dienst](Task0032-response-debt.md#voraussetzungen-und-herleitung) durchgehend möglich. Nach höchstens d − 1 gleichgerichteten Pulsen ist die Position bis auf einen Schritt erreicht. Der späteste Zeitpunkt ist `F + (d − 1)B`. Bis zu einer Rücknahme des Solls kann eine spätere Änderung diesen Fortschritt nicht umkehren. Die spiegelbildliche Aussage gilt bei Rücklauf. Die Zeit bezieht sich auf einen weiter verlangten Stand. Für einen verrechneten Auftrag ist kein eigener späterer Puls geschuldet.

Ein dauerhaft gesetztes `drain()` gibt zuerst den Vorhalt frei und erlaubt auch die letzte Umkehr. Ohne neue Buchungen reichen für d verbleibende Schritte `F + dB`. Ohne Advance gibt die Zulassung nur einen Basis- und höchstens einen zugehörigen ECMP-Schritt bei vorher leerem Saldo frei. Damit genügt `F + 2B`.

## Kosten aus den vier verknüpften Bildern

Grundlage sind die [vier ELF-Dateien aus #2988](Task0032-p0-ownership.md#gemeinsames-einzelprofil-am-26-dezember-2026). Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/9f4ce8294a226d57dc2f184a201fd2e3fa37d2a7/research/task0032-ports/timing.py) berechnet die [Zulassung von COMPA](../../tools/task0032/advance_service.py) mit sechs Takten für die bereits laufende Vordergrundinstruktion und vier zusätzlichen Takten an jeder der fünf EEPROM-Schreibstellen. Die direkte Neuberechnung der markierten Instruktionen stimmt mit der Vordergrundkurve einschließlich EEPROM überein. Alle Zeiten in CPU-Takten.

| Board | Sichtbares Flag bis Auswahl | Eintritt und Dienst | Summe R | Werksintervall I | Block B | Einmalig F | Ohne Advance, zwei Pulse |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 3.831 | 265 | 4.096 | 36 | 6.528 | 11.265 | 24.321 |
| RF2000 | 4.390 | 283 | 4.673 | 36 | 7.105 | 12.419 | 26.629 |
| RF2000v2 | 4.390 | 283 | 4.673 | 40 | 7.361 | 12.163 | 26.885 |
| RF2000 mit einem Hotend | 3.963 | 262 | 4.225 | 36 | 6.657 | 11.523 | 24.837 |

Für jedes feste, positive, darstellbare Intervall I gilt nach der [Aufteilung in Timerstücke](../../Repetier/PhysicalEClock.h) K = ⌈I/254⌉. Mit D = 42 × 64 + R gilt B = 64(I + 2K) + KR und F = R + 129 + max(0, D − B) + D. Das deckt die vorherige Sperrzeit, den gegebenenfalls beibehaltenen Vergleich und eine Richtungsausrichtung ab. Die Prüfung setzt gültige, stabile Kalibrierung, intakten Takt und Speicher, die geprüften Interruptquellen, ständig bedienbare Vergleiche und reguläre Timer1-Eintritte voraus. Sie schließt einen älteren längeren Rest, direkte Bewegung, Stop, Reset, Sperre und Werkzeugwechsel aus. Für sehr kurze Intervalle oder kurze letzte Teilstücke ist insbesondere die gemeinsame PWM- und Overflow-Rechnung separat nötig. Die [gemeinsame Rechnung](Task0032-point5.md#wann-die-interruptgrenzen-gelten) bleibt an Mindestabstände und die dort genannten Eintrittsbedingungen gebunden.

### Welche langen E-Intervalle denselben Mindestabstand einhalten

Die [Timer0-Rechnung für das gemeinsame RF2000-Bild](https://github.com/Nibbels/Repetier-Firmware/blob/9f4ce8294a226d57dc2f184a201fd2e3fa37d2a7/research/task0032-ports/timing.py) ergibt bei den ursprünglichen Voraussetzungen 14.266 Takte bis zur Overflow-Quittung und 3.489 / 3.446 / 1.875 bis zum Neusetzen des PWM-Vergleichs. Die [Zählung der erneuten Timerstarts](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032-timer-arms.py) behandelt eine Aktivierung bei stehendem Dienst gesondert. Für zwei fortlaufend ausgewählte COMPA-Aufrufe verlangt sie sonst mindestens 2.304 CPU-Takte. Dafür genügt auch bei mehreren Vergleichsstücken die folgende Bedingung.

Jedes nicht letzte Stück hat 254 Ticks. Das letzte hat `1 + ((I − 1) mod 254)`. Ist dieser Wert mindestens 36, gilt derselbe Abstand für jedes Stück, einschließlich eines weitergeschalteten Restes. Die Richtungsausrichtung verwendet 40. Der Zähler wird nach der Auswahl neu gelesen und der Vergleich relativ dazu um die Stücklänge plus einen Tick gesetzt. Die früheste Gleichheit liegt somit mehr als 2.303 CPU-Takte nach der Auswahl. Der Pfad ohne weiteres Stück stellt entweder einen neuen Schritt bzw. die Ausrichtung ein oder maskiert den Vergleich. Erneute Starts einschließlich des kurzen Schutzabstands bleiben in der gesonderten Zählung. Der maximale Aufrufpreis enthält auch die reine Fortschreibung eines Restes.

Damit ist die Abstandsannahme unter derselben Vorgeschichte auch für diese langen Intervalle erfüllt. Vorausgesetzt sind ein sauberer Start oder ein passender Rest derselben Zerlegung und die übrigen unveränderten Bedingungen der [Timerrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/19d59e7a2935e2463474551195a918671887de58/tools/task0032-single-timer.py). Von I = 1 bis 8.128 erfüllen 7.008 Werte das Kriterium. Der [Test des tatsächlichen Teilers](https://github.com/Nibbels/Repetier-Firmware/blob/9f4ce8294a226d57dc2f184a201fd2e3fa37d2a7/research/task0032-ports/follow.inc) prüft diese Werte sowie fünf große Grenzwerte bis 2³² − 1. Bei 255 bis 289 sind die letzten Stücke zu kurz für dieses Argument. Das gilt auch für die Werksintervalle 18 und 20 bei 64 E-Mikroschritten. Daraus allein folgt keine Fristverletzung.

## Hinreichende Grenze für beliebig kombinierte Segmente

Diese Rechnung benutzt die bereits gerundeten ganzzahligen Schritte nach allen Faktoren. Eine Linie hat n Primärschritte, e Basisschritte im Betrag, e ≤ n, und einen nachgewiesenen Mindestabstand T zwischen ihren Primärflanken. Pro Timer1-Aufruf erfolgt höchstens ein Primärschritt. Eine E-Buchung liegt vor der zugehörigen und nach der vorigen Flanke. Pro Basisschritt ist ein gleichgerichteter ECMP-Schritt einkalkuliert. Alle Linien beginnen mit Phase null, auch Wiederholungen. Saldo und Vorhalt starten bei null. Der Vorhalt bleibt zwischen null und L ≤ 16.383.

**Kriterium pro Linie** ist `20 B e ≤ 9 T (n − 1)`. Damit bleiben zehn Prozent des berechneten E-Dienstes frei. Eine Linie mit n = 1 und e = 1 benötigt die gesonderte [Gruppenrechnung](Task0032-point5.md#welche-wiederholungen-gedeckt-sind). Zwischen Linien wird keine Zeit gutgeschrieben. Ein Verfehlen des Kriteriums allein belegt keinen Schrittverlust.

1. Bei d = e/n sind nach j Schritten ⌈jd⌉ Basisschritte gebucht. Ein Endstück mit m Schritten enthält ⌊md⌋ Buchungen. Bis zum folgenden Segment zählen wenigstens m − 1 innere Abstände. Nach deren Gutschrift bleibt höchstens eine Buchung übrig.
2. Jedes andere Teilstück von m Schritten hat höchstens ⌈md⌉ Buchungen. Bis zur letzten Buchung sind nur max(0, m − 2) innere Abstände sicher nutzbar. Es bleiben höchstens drei Buchungen, denn 1 + 2d ≤ 3. Das gilt auch für ein Fenster innerhalb einer einzigen Linie.
3. Vollständige Innenlinien tragen keinen Überschuss bei. Für ein beliebiges Fenster von t Takten fallen daher höchstens `8 + 9t/(10B)` Schritte aus Basis und ECMP an. Die acht decken beide Ränder einschließlich je eines Zusatzschrittes pro Buchung ab.
4. Bei gleichbleibendem Vorzeichen und mindestens zwei Schritten Rückstand beträgt der Dienst mindestens max(0, (t − F − B)/B). Die Differenz zur Ankunft ist spätestens bei t = F + B am größten. Vor Eintritt in diesen Bereich stand in der neuen Richtung höchstens ein Schritt aus. Die Vorhaltänderungen addieren sich nur zur Differenz der Endwerte. Damit gilt für b = 1 + ⌊8 + 0,9(F + B)/B⌋ durchgehend `−L − b ≤ p − Vorhalt ≤ b` und `|p| ≤ L + b`.
5. Aus B ≥ R + 192 und F ≤ 2R + 129 + 81 × 64 folgt für alle vier R der Tabelle F/B < 3,2. Somit gilt **b ≤ 12** bei jedem festen positiven Intervall, bei den zwölf Werkskombinationen unten b = 11. Die Saldogrenze bleibt innerhalb der [Aufnahmereserve](../../Repetier/ExtrusionOutput.h). Für konkrete Linien liefert das [genaue Maximum der Überträge](Task0032-response-debt.md#voraussetzungen-und-herleitung) engere Werte.

### Kalibrierung und Perioden

Die Spalten folgen jeweils **16 / 32 / 64 E-Mikroschritten** bei [Werkskalibrierung](Task0032-motion-domain-working.md#shipped-calibration-and-pure-axis-nominal-rates). T ist in CPU-Takten angegeben, I in Timer0-Ticks. Die beiden Beispielspalten setzen die genannten ganzzahligen e voraus. Geänderte Geometrie, Flussfaktoren oder Auflösungen erfordern die Rechnung mit den wirklichen n und e.

| Board | I | T mindestens für n = 30 und e = 2 / 4 / 7 | T mindestens für n = 9 und e = 1 / 2 / 3 |
|---|---:|---:|---:|
| RF1000 | 72 / 36 / 18 | 1.354 / 2.001 / 2.884 | 2.454 / 3.627 / 4.480 |
| RF2000 | 72 / 36 / 18 | 1.442 / 2.178 / 3.194 | 2.614 / 3.948 / 4.961 |
| RF2000v2 | 79 / 40 / 20 | 1.511 / 2.257 / 3.262 | 2.739 / 4.090 / 5.068 |
| RF2000 mit einem Hotend | 72 / 36 / 18 | 1.374 / 2.041 / 2.953 | 2.490 / 3.699 / 4.588 |

## Gegenproben und Grenzen

Der [Zahlenprüfer](https://github.com/Nibbels/Repetier-Firmware/blob/9f4ce8294a226d57dc2f184a201fd2e3fa37d2a7/research/task0032-ports/domain.py) kontrolliert 8.557.164 ganzzahlige Grenzwerte und jeweils die Ablehnung eines Takts weniger. Er variiert n von 2 bis 64, e von 1 bis n und I von 1 bis 1.024 sowie fünf größere Werte bis 2³² − 1. Die separate schrittweise Phasenrechnung erfasst 34.792.160 zusammenhängende Ausschnitte bis n = 128 einschließlich e = 0.

Der [Hosttest](https://github.com/Nibbels/Repetier-Firmware/blob/9f4ce8294a226d57dc2f184a201fd2e3fa37d2a7/research/task0032-ports/follow.py) verwendet den tatsächlichen Ausgabe- und Timercode mit dem [Registermodell](../../tests/e-clock-timer.h) aus dem qualifizierten Quellstand. Er umfasst 527.360 Fälle mit 515 Intervallen, 64 Vorteilerphasen, beiden Vorzeichen und acht Ausgangszuständen. Enthalten sind 131.840 Fälle mit einem gehaltenen Schritt über 2³⁶ simulierte Takte und 659.200 explizite Abbauvorgänge. Bei 39.505.983 Diensten und 1.266.116 Vorzeichenwechseln blieben die weiter geforderten Stände und die Endsumme innerhalb der Vorgaben. Die simulierte Antwortzeit erreichte 4.019 Takte. Das Registermodell prüft die Folgerung aus einer beschränkten Antwortzeit. Die Antwortzeit des AVR stammt gesondert aus der Rechnung am verknüpften Programm.

Die [Erweiterung für kurze Reststücke](Task0032-98.md#kurze-und-aufgeteilte-timerintervalle) schließt bei fester Kalibrierung I ab 18 auf allen vier Bildern ein, sofern jeder vollständige Timer1-Pfad die engeren Bewegungsbedingungen erfüllt. Das betrifft auch 18 und 20 bei 64 E-Mikroschritten. Die [98-mm/s-Rechnung](Task0032-98.md#wie-viel-e-dienst-bleibt-bei-98-mms) verwendet die tatsächlichen 4.225 Takte des Einzelprofils. [Übergaben nach dem Saldoabbau](Task0032-98.md#übergaben-am-extruderausgang) sind separat im Registermodell geprüft.

Offen bleiben insbesondere der Nachweis der wirklichen Mindestabstände für die gesamte zulässige Bewegung, die gemeinsame Zeitrechnung außerhalb der belegten Intervalle, Übergänge mit Sperre oder Wechsel sowie die mechanische Bewertung. Keine Änderung der Geschwindigkeitsgrenzen.
