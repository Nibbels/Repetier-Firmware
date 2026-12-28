# Solo X44 · Heizfreigabe nach Kanal und bisheriger Leistung

**Bei einer einzelnen Reservierung reichen 465 Vordergrundtakte für das Einschalten eines zuvor ausgeschalteten Kanals. Für die Erneuerung einer aktiven Freigabe bleiben bis zu 516 Takte möglich.** Die Unterscheidung betrifft die bisher angeforderte Leistung. Ein niedriger Pegel am Heizpin während der PWM genügt dafür nicht.

Die Tabelle zeigt F1 ab dem CLI bei 0xe438 für #2995 unter den [Bedingungen der Heizfreigabe](solo_tx_heater.md) mit regulärem Vorlauf. Die beiden Spalten mit Zahlenpaaren nennen zuerst die allgemeine Obergrenze und danach die mit höchstens einer Reservierung. In der Spalte „frei“ sehen beide TOV3-Tests ein freies Flag. Steht das Flag schon beim ersten Test an, synchronisiert 0xde56. Erscheint es zwischen den Tests, synchronisiert 0xde74 beim zweiten Versuch.

| Ziel | Bisher Hotend an | Bisher Bett an | Frei | 0xde56 | 0xde74 |
|---|---|---|---:|---:|---:|
| Hotend | nein | nein | 321 | 236 / 236 | 251 / 251 |
| Hotend | nein | ja | 334 | 453 / 449 | 468 / 464 |
| Hotend | ja | nein | 368 | 481 / 477 | 496 / 492 |
| Hotend | ja | ja | 381 | 494 / 490 | 509 / 505 |
| Bett | nein | nein | 329 | 236 / 236 | 251 / 251 |
| Bett | nein | ja | 380 | 499 / 495 | 514 / 510 |
| Bett | ja | nein | 341 | 454 / 450 | 469 / 465 |
| Bett | ja | ja | 392 | 505 / 501 | 520 / 516 |

Für die Öffnungen 2 bis 7 kommen je zwei Takte hinzu. Ab 0xe436 kostet die erste Öffnung einen Takt. Für Öffnung 2 bis 7 gelten die Werte der jeweils vorherigen Öffnung ab 0xe438 plus eins. Zur Reproduktion liefert `solo_tx_heater.rows(..., warm=proof, split=True)` zusätzlich ein viertes Ergebnis. Der Schlüssel `(channel, hot, bed, sole)` wählt das Ziel 0 oder 1, die zwei bisherigen Leistungsbits und die zusätzliche Bedingung für die Reservierung. Der Wert enthält in der Reihenfolge der Tabelle drei Wörterbücher wie in [solo_tx_heater.py](solo_tx_heater.py). [solo_tx_grants.py](solo_tx_grants.py) prüft alle 16 Kombinationen und beide Rückkehradressen.

## Zusammenhänge im gesperrten Abschnitt

Der Kanal aus r17 bestimmt beide Aufrufe von `leaseLive` bei 0xe516 und 0xe538 sowie das Schreiben der Vergleichsregister ab 0xe4ea. Die beiden Prüfungen der angeforderten Leistung lesen dieselben Bytes bei 0xdbd2 und 0xd158 für das Hotend sowie bei 0xdbf4 und 0xd180 für das Bett. Der gesperrte Erfolgsweg ändert sie bis zum Lesen des Zielkanals bei 0xe4d2 nicht. Die Tests 0xe4dc und 0xe528 verwenden beide r9. Bei alter Leistung null entfällt damit der Test der alten Frist, beim Erneuern entfällt das Löschen des Vergleichsflags. Der Test der neuen Frist und die Fehlerbehandlung bei 0xe450 bleiben zugelassen. Eine erfolgreiche Freigabe wird nicht vorausgesetzt.

Wenn beide Anforderungen null sind, fehlt bei einem Überlauf die Zeitkontinuität. Ab 0xd22e bleibt von jedem Probenzustand nur Bit 2 erhalten. Spätestens 0xe48c verwirft dann die Probe. Bei erhaltener Kontinuität löscht ein gesetztes Bit 6 die Reservierung, andernfalls setzt eine noch gültige Reservierung Bit 6. Nach einer Synchronisierung muss jede bei 0xe48c akzeptierte Reservierung daher bei 0xe49c Bit 6 gesetzt haben. Ohne Synchronisierung bleiben beide Fälle zugelassen.

Für die kleineren Werte müssen bei der Synchronisierung auf den beiden anderen ADC-Kanälen die Bits 3 und 6 frei sein. Die reguläre Schleife in `TemperatureControl.cpp` hält je Regler eine lokale `HAL::HeaterSample`. Der Destruktor gibt vor dem nächsten Durchlauf die Reservierung frei. Das begründet die Bedingung für einen seriellen Durchlauf ohne weitere gehaltene Probe. Bei verschachtelten Aufrufen oder unklarem Besitz gelten die allgemeinen Werte. Gültige Proben auf allen drei Kanälen sind durchgehend zugelassen.

## Wann die zusätzlichen 15 Takte anfallen

Die Zeitpunkte sind Anfänge der SBIC-Befehle in CPU-Takten ab 0xe438, falls die jeweiligen Tests erreicht werden. Die zweite Spalte mit Zeiten gilt nur bei freiem Flag im ersten Test. Die Zählung beginnt nach der alten Timer1-Rückkehr. Den Abstand bis zu dieser Rückkehr muss die jeweilige TX-Rechnung getrennt bestimmen.

| Bisher Hotend an | Bisher Bett an | 0xde54 | 0xde66 nach freiem Test |
|---|---|---:|---:|
| nein | nein | 140 | 151 |
| nein | ja | 153 | 164 |
| ja | nein | 152 | 163 |
| ja | ja | 165 | 176 |

Zum Erreichen der Momentaufnahme müssen die alte Fristprüfung, die Fortschrittsprüfung, die Freigabe der Heizung und der Probenvergleich erfolgreich sein. Bis 0xde54 entfallen 45 Takte auf den Aufrufer einschließlich CALL, 25 auf die Fortschrittsprüfung, 38 auf die Freigabeprüfung einschließlich ihres Unteraufrufs und fünf auf den Beginn der Momentaufnahme. Hinzu kommen 27, 40, 39 oder 52 Takte für die Prüfung der alten Fristen. Bei freiem Bit überspringt SBIC den vier Byte langen CALL in drei Takten. Die zwei Lese- und zwei Schreibbefehle brauchen weitere acht Takte. Für die teurere Wiederholung muss sich das gelesene Flag also innerhalb von elf Takten ändern. Das schränkt die mögliche Lage eines Überlaufs ein. Ohne Kenntnis der Timer3-Phase bleibt diese Wiederholung zulässig.

Bei der [langen Übergabe](solo_tx_handoff.md) unterschreitet das Einschalten eines inaktiven Kanals außerhalb der Wiederholung auch ohne die zusätzliche Reservierungsbedingung die Grenze von 456 Takten. Für das Erneuern einer aktiven Heizung genügt diese Fallunterscheidung allein nicht. Die Tabelle gibt Obergrenzen an und belegt weder das gleichzeitige Auftreten der längsten Wege noch einen verlorenen Empfang. `releaseProof=False`.
