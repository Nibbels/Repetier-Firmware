# Solo X44 · Timer1 vor der ersten RX-Auswahl

**Bei aktivem Bett, freiem TX-Marker und einzelner Probenreservierung ist die Synchronisierung beim ersten Timer3-Test jetzt auch bei beliebigem Z-Alter abgedeckt.** Das gilt für alle drei Heizpaare bei beiden alten OCF1A-Tests frei, unter den [Timer1-Bedingungen](solo_tx_final_gap.md) und den bisherigen [M400-Bedingungen](solo_tx_drain.md). Die erste COMPA-Auswahl darf sofort erfolgen.

## Warum der frische Test frei bleibt

Der neue TOP liegt bei mindestens 1.000. Der zugehörige erste Vergleich entsteht erst nach RETI des alten Timer1. Bis RX1 kommen nach dieser Rückkehr höchstens zwei Öffnungen infrage, eine davon für COMPA. Bis zum ersten SEI des neuen Timer1 reichen daher höchstens F2, 233 Takte für den möglichen E-Puls und die bisherigen 172 Takte bis zur ersten Öffnung. Selbst für den größten Kontrollwert F1 = 536 sind das höchstens 538 + 233 + 172 = **943 Takte**. B und Überlauf können in diesem Zeitraum nicht ausgewählt werden. Mit 84 Takten für TX und 268 für die alte Rückkehr liegt auch die zweite Öffnung des frischen Timer1 noch vor Takt 1.486.

Der Eintritt in den neuen Vektor quittiert den Vergleich. Vor dem Test bei 0xe796 reicht die verstrichene Zeit weder für eine zweite Gleichheit am ursprünglichen TOP noch für eine Gleichheit bei dem anschließend geschriebenen TOP 61.000. Damit kostet die Folge aus SBIS und RJMP zwei Takte weniger als die Folge mit einem Schreibzugriff bei 0xe79c. Für RX2 und RX3 lässt der [Prüfer](solo_tx_final_fresh.py) beide Testausgänge zu.

## Grenzen ab 0xe438

Die Tabelle zeigt die kleinste F1-Grenze der drei Paare. Für 0x28454 mit 0xe438 kommen drei Takte hinzu, für 0x28454 mit 0xe436 vier. Die Spalten ohne Umlauf setzen voraus, dass der bei 0x28456 gelesene Queue-Index kleiner als 39 ist. Dann führt 0x2845c direkt zu 0x2845e. Unter den 28 Rückwegen mit beiden alten Tests frei sinkt die Obergrenze ab 0x28454 von 263 auf 260.

| [Z-Alter](solo_tx_final_age.md) | TX 84 | TX 84 ohne Umlauf | TX 74 | TX 74 ohne Umlauf |
|---|---:|---:|---:|---:|
| Beliebig | 491 | 494 | 501 | 504 |
| Summe passt | 494 | 497 | 504 | 507 |
| Gesättigt | 518 | 521 | 528 | 531 |

Bei gesättigtem Alter und ohne Umlauf passen damit auch die vollen [520 Heiztakte](solo_tx_grants.md) bei TX bis 84, einschließlich des zweiten Timer3-Versuchs. Der Prüfer erhält dieselben zwei Eingaben wie die Z-Alter-Prüfung. Bei jeder Tabellengrenze erreicht die erste Lesung in der Rechnung 1.279, bei einem weiteren Takt 1.280. Die drei RX-Auswahlen bleiben vor B und Überlauf. Die Aussage endet an der ersten RX-Lücke. `releaseProof=False`.
