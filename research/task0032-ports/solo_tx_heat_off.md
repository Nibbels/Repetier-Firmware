# Solo X44 · COMPB nach dem Widerruf beider Heizfreigaben

**Von den [472 offenen Paaren](solo_tx_heat_shared.md) verbleiben 457.** Bei fortgesetzter Fahrt sinkt die Zahl von 352 auf 349. Die Zeiten der beiden Widerrufe bleiben unverändert. Entscheidend ist, welche Arbeit ein nachfolgender COMPB noch ausführen kann.

## Zustände im Heizrahmen und bei der Zeitmessung

Der [Prüfer](solo_tx_heat_off.py) verfolgt auf #2995 die [beiden Widerrufe](solo_tx_fg_lease.md) bei 0xdca0 und 0xdca6. Jeder schreibt bei 0xdc7c eine Null in die Anforderung des betreffenden Kanals. Beide Anforderungen sind anschließend null, auch wenn eine der Fristprüfungen fehlgeschlagen ist. Bis zur siebten Auswahl kann `HAL::setHeaterDuty` bei 0xe56a keinen neuen positiven Auftrag schreiben. Der Eintritt in die Heizfreigabe durchläuft schon davor mindestens acht offene Befehle. Es gelten weiterhin die geprüften Eigentumsbedingungen für Register, Speicher und Aufrufe.

Bei COMPB entfallen die beiden langen Prüfungen der bestehenden Leistung ab 0xdbda und 0xdbfc. Die Timer3-Synchronisierung kann auch die Zweige ab 0xd160 und 0xd18a zur Prüfung der beiden aktiven Kanäle nicht nehmen. Der Prüfer markiert diese vier Stellen zusätzlich in der vollständigen [Auswertung der 17.013 COMPB-Zustände](solo_tx_grid.md). Alle verbleibenden Folgen bis RETI gehen mit den bisherigen Bedingungen für Tasten, Lüfter und ADC ein. Eine Wiederholung der Uhrprobe und der warme COMPB mit bis zu einer Synchronisierung bleiben zugelassen.

| COMPB-Nummer modulo vier | Bisherige Takte | Nach beiden Widerrufen |
|---:|---:|---:|
| 0 | 739 | 656 |
| 1 | 850 | 742 |
| 2 | 808 | 725 |
| 3 | 808 | 725 |

## Wo die volle Zeit weiter zählt

Nach der Rückkehr aus TX kann der alte Timer1 bis zu zwei Auswahlen vor seinem RETI haben. In den geprüften Paaren liegen höchstens 626 eigene Takte bis einschließlich RETI. Bis zur Sperre kommen höchstens drei Vordergrundtakte hinzu. Ein sofort anschließender Timer1 mit positiver Restzeit bleibt innerhalb seiner sieben Auswahlen unter oder bei 227 eigenen Takten. Für eine solche Auswahl vor der Sperre gilt selbst bei einem COMPA, drei RX-Diensten und einem Überlauf die Grenze

`84 + 626 + 3 + 227 + 233 + 3 × 82 + 87 = 1.506 < 1.532`.

Der erste mögliche COMPB liegt in den 10.196 gemeinsamen Phasen frühestens bei 1.532. Für einen alten Timer1, der noch bei der letzten benötigten Auswahl aktiv ist, gilt die vorherige vollständige Prüfung.

Der reguläre Timer1 mit Restzeit null benötigt vor der ersten Vordergrundauswahl mindestens 13 Takte. Bei zwei offenen Befehlen vor CLI kann er dennoch nach dem ersten Dienst eintreten. Der Prüfer wiederholt für diesen Fall die Rechnung mit dem vollen COMPB. Sämtliche Auswahlen innerhalb des eingeschobenen Timer1 und seine möglichen Rückkehrzeiten bleiben erhalten. Bei 0xdc98 ohne die Bedingung des leeren aktiven Zeigers behält der Prüfer gleich die ganze bisherige Rechnung.

Bei den [Fehlerübergängen](solo_tx_fg_terminal.md) zählt für Wege ohne den nachgewiesenen Abschaltaufruf unverändert die volle Zeit. Bei 0x1168a, 0x246d0, 0x27812 und 0x33072 führt der Weg zum betreffenden E-Abschaltaufruf zuvor durch den Widerruf beider Heizfreigaben. Der Prüfer übernimmt dabei die Einschränkung auf reguläre Timer1-Eintritte. Bei 0xf08c und 0x2b4f8 führt jeder Weg durch die gemeinsame Sperre bei 0x2b444. Ab 0xdc98, 0xdc9a und 0xdc9c wird der Widerruf direkt erreicht.

## Ergebnisse bis zur ersten Empfangslücke

| Vordergrund | TX bis | Paare | Kombinationen aus Paar und Phase |
|---|---:|---:|---:|
| Breit | 84 | 457 | 3.413.477 |
| Breit | 74 | 418 | 3.142.216 |
| Fortgesetzte Fahrt | 84 | 349 | 2.723.017 |
| Fortgesetzte Fahrt | 74 | 317 | 2.495.216 |

Bei TX bis 84 entfallen in der fortgesetzten Fahrt 0xe7a8 und 0xec24 jeweils mit 0xdc9a sowie 0xec26 mit 0xdc98. Offen bleiben andere Fehlereintritte und Ankunftsmuster. Der Prüfer verlangt dieselben drei Eingaben und aktive Assertions wie sein Vorgänger. `releaseProof=False`.
