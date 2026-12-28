# Solo X44 · Timer0 zwischen letzter E-Buchung und TX

**Auch bei positivem E-Saldo, abgelaufener E-Wartezeit und zwei aktiven Heizungen lassen sich die drei verbleibenden Paare der [M400-Übergabe](solo_tx_drain.md) abdecken.** Dafür genügt ein rechtzeitig fälliger Vergleich **vor** TX und eine Schranke für weitere Interrupts bis TX. Bei einer X-Bewegung ohne Y und ausgeglichener Z-Korrektur dürfen nach dem vorausgehenden E-Puls noch bis zu 268 Takte anderer Dienste anfallen. Es gelten weiterhin die 10.380 Timerphasen, bis zu 84 TX-Takte und die warme Heizprüfung mit bis zu 520 Takten. Die Aussage endet an der ersten RX-Lücke.

## Ausreichender Ausgangszustand am letzten E-Schritt

Im selben stationären Timer1 sei 0x2d450 oder 0x2d4f0 die letzte nominale E-Buchung. Der gerade geschriebene positive Saldo sei größer als der nichtnegative Vorhalt. Der gespeicherte Rest der E-Wartezeit ist null. Für die Pulszeilen ist die bisherige E-Richtung positiv. Für die Zeilen mit Richtungswechsel ist sie abweichend und der Saldo liegt mindestens zwei Schritte über dem Vorhalt. Der E-Dienst bleibt störungsfrei, mit Intervall 36 und ohne fremde Eingriffe. Es gelten die [Bedingungen für den letzten G1](solo_tx_last.md) sowie die bisherigen Annahmen für Timer0 einschließlich gültiger Vergleiche ohne altes zurückbehaltenes Gleichheitsereignis.

Eine der folgenden Bedingungen genügt am zugehörigen maskierten Test bei 0x2d454 oder 0x2d4f4.

- OCIE0A ist gesetzt und die vorzeichenlose 8-Bit-Differenz OCR0A minus TCNT0 liegt beim Test zwischen null und drei. Damit ist der Vergleich innerhalb von 256 Takten fällig. Auch ein bereits wartendes A genügt.
- OCIE0A ist gelöscht und der Aufruf bei 0x2d45a oder 0x2d4fa aktiviert es bei 0x2ee72. Bei alter Differenz null oder eins bleibt das Ziel erhalten. Andernfalls schreibt die Routine bei Wartezeit null den gelesenen Zähler plus zwei. Somit ist das Flag spätestens 192 Takte nach der Freigabe fällig.

Bis zur TX-Stelle 0x2ca4e liegen ab dem ersten beziehungsweise zweiten Test mindestens 294 oder 305 eigene Takte, ab der erfolgreichen Freigabe mindestens 296 oder 307. Bis 0x28454 kommen je fünf hinzu. Ohne Bedienung vor TX wäre daher das höher priorisierte COMPA bei TX-Auswahl noch anhängig. Die Sperre der davorliegenden Befehle kann die TX-Auswahl ebenfalls nur verzögern.

## Abstand nach dem vorausgehenden COMPA

Die letzte Advance-Änderung zieht den bisherigen Vorhalt ab. Sowohl davor als auch danach reicht der vorgegebene Saldo für den ersten Dienst. Der Puls oder Richtungswechsel lässt OCIE0A gesetzt. Erreicht der alte Timer1 erst anschließend die Freigabeprüfung bei 0x2eea8, überspringt er den erneuten Start. Tritt der Dienst erst nach der Freigabeprüfung ein, war das Bit bei der Prüfung noch gesetzt. Weitere nominale Buchungen gibt es im betrachteten Rest nicht.

Nach dem Puls bestimmt der Dienst ab 0xda80 das nächste Ziel als TCNT0 plus 37. Nach einem Richtungswechsel sind es ab 0xdae8 plus 41. Ab beiden IN-Befehlen braucht der Dienst einschließlich RETI noch 48 Takte. Der Timer setzt das Flag auf der Flanke nach der Gleichheit. Für jede Teilerphase bleiben daher ab RETI mindestens 37 × 64 + 1 − 48 = **2.321 Takte** oder 41 × 64 + 1 − 48 = **2.577 Takte**. Diese Schranke gilt bis zum ersten denkbaren weiteren A. Die Rechnung zieht davon die eigenen Takte des alten Timer1 und alle anderen Interruptzeiten zwischen diesem RETI und TX-Auswahl ab. Die vorangehende COMPA-Laufzeit selbst ist bereits berücksichtigt.

| Weg im alten Timer1 | Eigene Takte bis 0x28454 höchstens | Weitere Takte nach Puls, Paar 1 | Paar 2 | Paar 3 | Weitere Takte nach Richtungswechsel, alle drei |
|---|---:|---:|---:|---:|---:|
| Planar | 1.423 | 813 | 535 | – | 29 |
| Ohne Y | 1.219 | 1.017 | 739 | – | 233 |
| Ohne X | 1.210 | 1.026 | 748 | – | 242 |
| Z ausgeglichen und wach | 1.132 | 1.104 | 826 | 64 | 320 |
| Dazu ohne Y | 928 | 1.308 | 1.030 | 268 | 524 |
| Dazu ohne X | 919 | 1.317 | 1.039 | 277 | 533 |

Paar 1 ist 0x2ca4e mit 0xe438, Paar 2 ist 0x28454 mit 0xe436, Paar 3 ist 0x28454 mit 0xe438. Verlangt sind 90, 363 und 1.125 Takte bis zum ersten möglichen A ab TX. Der Strich kennzeichnet eine unzureichende Schranke. „Ohne Y“ verlangt bei 0x2d35e ein freies Bit 5, „ohne X“ bei 0x2d354 ein freies Bit 4. Die Z-Zeilen verwenden die [Zweige für ausgeglichene Korrektur ohne Aufwecken](solo_tx_axes.md) bei 0x310f0 und 0x31100, jeweils nur bei Erreichen des Tests.

[solo_tx_final_arm.py](solo_tx_final_arm.py) benötigt nach der M400-Prüfung dieselben zwei Eingaben wie der Prüfer für den letzten G1 und aktive Assertions. Der Prüfer zählt vorsichtshalber auch Zustände sofort nach SEI als mögliche Rückkehr aus A. Er berechnet keine Häufigkeiten dieser Ausgangszustände. Bei einem früheren E-Vergleich außerhalb des untersuchten Zeitraums, einem später fälligen A oder einer Überschreitung der Tabellenwerte bleiben die bisherigen Eintrittsbedingungen anzuwenden. `releaseProof=False`.
