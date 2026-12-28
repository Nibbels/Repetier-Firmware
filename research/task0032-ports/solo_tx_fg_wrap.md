# Solo X44 · Messwert und Reservierung nach zwei Timer3-Synchronisierungen

**Von den [602 offenen Paaren](solo_tx_fg_terminal.md) bleiben 594.** Bei erster COMPA-Auswahl frühestens nach 2.531 Takten sinkt die Zahl von 44 auf 37. Die breite Rechnung lässt weiterhin ein altes Überlaufflag und einen neuen Timer3-Überlauf während der gesperrten Momentaufnahme zu.

## Zwei Aufrufe im selben gesperrten Abschnitt

Der [Prüfer](solo_tx_fg_wrap.py) verwendet die drei Eingaben und Voraussetzungen des Vorgängers. Er folgt im verknüpften AVR-Programm den beiden Wegen der Synchronisierung ab 0xd13e. Die drei Bytes 0x088c bis 0x088e enthalten je ein Gültigkeitsbit und ein Reservierungsbit. Der kontinuierliche Übergang kann einen neuen Eintrag noch eine Periode lang erhalten. Der andere Weg verwirft ihn sofort. Für jeden der drei Plätze, alle 256 Anfangswerte und alle vier Kombinationen der beiden Übergänge sind anschließend Bit 0 und Bit 3 null. Das sind 3.072 Prüfungen.

Innerhalb der [Momentaufnahme](solo_tx_fg_lease.md) bei gesperrten Interrupts kann kein neuer Messwert erscheinen. Bei Aufrufen an 0xde56 und 0xde74 scheitert deshalb der Reservierungstest bei 0xe48c und der Gültigkeitstest bei 0x1f47a. Der Prüfer kontrolliert die Adressgrenzen, die Aufrufreihenfolge und die gesperrte Fortsetzung bis zum jeweiligen Test. Die anderen Fälle behalten die langen Wege für höchstens einen Aufruf. Der Fehler bei der Eingangsprüfung behält seine eigene Obergrenze. Gültige Objekte, Register, unveränderter Timerbesitz und keine fremden Schreibzugriffe bleiben vorausgesetzt.

| Fortsetzung | Bisherige Takte bis zur ersten Auswahl | Neue Obergrenze |
|---|---:|---:|
| Heizfreigabe bei 0xe438 | 691 | 549 |
| Messwertübernahme bei 0x1f414 | 462 | 395 |

Die Gegenprobe reproduziert beide alten Obergrenzen. Die Auswertung berücksichtigt für sieben Rückkehradressen jeweils bis zu sieben Auswahlen.

| Vordergrund | TX bis | Ohne Zusatz | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 594 | 48 | 37 |
| Breit | 74 | 546 | 44 | 33 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 474 | 21 | 15 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 424 | 16 | 10 |

Für die fortgesetzte Fahrt sinkt die Anzahl offener Kombinationen aus Paar und Phase jeweils um 240, die Anzahl der Paare bleibt gleich. TX bis 74 verlangt den [freien Marker](solo_tx_marker.md). Die Rechnung endet wie bisher an der ersten Empfangslücke. `releaseProof=False`.
