# X44 · Letzter E-Impuls von N15 vor B27761

**COMPA ist spätestens bei C + 3.553.514 wieder gesperrt.**
Das liegt 23.024 Takte vor B27761 und 69.315 Takte vor dem
ersten Byteende von N50. C ist 120.474.342 auf Arduino #2995.
Der [Prüfer](wait_rxbrakegap.py) setzt die
[Rückkehr nach X986](wait_rxlatercuts.md), das Normalprofil der
[gemeinsamen Bremsrechnung](wait_rxbraketimer.md) und höchstens
1.800 TX-Dienste von +3.195.133 bis vor +3.576.538 voraus.
Die Empfangsfrist ab N50 ist getrennt zu prüfen.

## Kosten ab der Rückkehr

Der [Vorlauf](wait_rxbrakespan.md) lässt im Fenster ausschließlich
die 22 Byteenden von N49 zu. Bis B27761 bleibt der enge
[Vordergrund](wait_rxcruisefg.md) erhalten. Die Freigabe aus
X702 ist abgeschlossen. Die nächste erfolgt erst in X1052.
Wie bei der [ersten E-Ausgabe](wait_rxsecondgap.md) erhalten alle
Unterbrechungen zusammen ein einziges Budget für den ganzen Block.

| Arbeit | Takte |
|---|---:|
| Bis X987, vorsorglich ganzes Intervall ab Flag X986 | 12.086 |
| X987 bis X1051, 65 × 2.215 | 143.975 |
| Vordergrund für 66 Auswahlen, 66 × 176 | 11.616 |
| Auswahl X1052 bis einschließlich TCNT0-Lesung | 577 |
| COMPB und Überläufe einschließlich möglichem Rest | 31.027 |
| 22 RX und höchstens 1.800 TX | 153.004 |
| Ab der TCNT0-Lesung bis zum letzten RETI von COMPA | 6.096 |

Jedes der 65 Intervalle erhält den größeren Wert aus Anker plus
Periode und letzter Probe plus 128 oder 160, jeweils zuzüglich fünf
Takten. Von der Fälligkeit bis zur Auswahl des höchstrangigen
Timer1 zählen der Anschnitt und die erste Vordergrundöffnung.
Die Abschaltung innerhalb von 6.096 Takten gilt einschließlich
aller Unterbrechungen. Selbst die Gesamtsumme von 358.381 Takten
bleibt im Fenster von 381.405 Takten. Damit genügt der Ansatz
bis zum ersten denkbaren Überschreiten der Fenstergrenze.

Die sieben Eingaben stehen in der Reihenfolge von `PINS`.
SHA-256 von `WAIT_RXBRAKEGAP` samt LF
`2b5ff9657ac1998486425a16c97d3a996c23da24621adf85fbd5eb0935d050e4`.
Die [Regressionen](wait_rxbrakegap_test.py) prüfen auch ein
fehlendes Intervall und Gleichheit am nächsten Temperaturtick.
