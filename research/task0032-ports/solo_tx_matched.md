# Solo X44 · Die 14 Sendefenster von N238 und N240

**Alle 14 beobachteten TX-Starts mit möglichem G1-Empfang bestehen die Zeitrechnung für die erste RX-Folge.** Der [Prüfer](solo_tx_matched.py) ordnet die 1.008 [zulässigen Bytezeiten](solo_tx_arrivals.md) diesen Starts zu. Er benutzt die im jeweiligen Lauf festgestellte Rückkehrstelle in Timer1, die des unterbrochenen Hauptprogramms und die Phase von Timer0. Er verschiebt das erste Byte innerhalb des Fensters bis zum ungünstigsten Zeitpunkt und lässt weitere Bytes mit mindestens 640 Takten Abstand zu.

Die Rechnung setzt die [Betriebsbedingungen in Timer1](solo_tx_inside.md) und für die frühen Rückgaben die [Bedingungen im Vordergrund](solo_tx_spacing.md) voraus. Sie lässt 84 Takte für TX, den frühestmöglichen Extruderdienst und die warmen COMPB-Zeiten zu. Die gemessenen COMPA-Zeitpunkte und tatsächlichen Dienstlängen verkürzen keine dieser Grenzen. Es darf bei TX-Auswahl kein älteres Byte warten. Keiner der 14 Fälle ermöglicht innerhalb der betrachteten Auswahlen eine zusätzliche E-Freigabe durch den Vordergrund.

| Fall | TX-Starts | Jeweils abgedeckte Phasen von 16.384 |
|---|---:|---:|
| Unabhängig von der Phase, darunter alle fünf Starts außerhalb der bisherigen 10.196 Phasen | 11 | 16.384 |
| Timer1 bei 0xe7a4, Hauptprogramm bei 0x3643a oder 0x710c | 2 | 15.044 |
| Timer1 bei 0x312c6, Hauptprogramm bei 0x29fda | 1 | 13.520 |

Bei 0xe7a4 gehen alle zulässigen frühen Rückgaben mit dem weiteren Verlauf im Hauptprogramm, einer erneuten Timer1-Auswahl und möglicher Restzeit ein. Bei 0x312c6 bleibt eine erneute Freigabe nach der ersten Öffnung zulässig, selbst wenn COMPA anfangs ausgeschaltet wäre. Für die 14 Stellen gemeinsam genügen die 13.520 Phasen mit B und Überlauf frühestens 701 Takte nach TX-Auswahl. Der Prüfer testet zusätzlich die konkrete Phase jedes einzelnen Starts.

Die Auswertung gilt bis zur ersten Empfangslücke bei unverändertem Zustand vor dem jeweiligen Start. Eine frühere Verschiebung des Datenstroms kann den Eintrittszustand ändern. Die Aussage umfasst deshalb weder beliebige weitere ACK-Verläufe noch alle 1.128 Starts. Für M400 gilt die [gesonderte Rechnung](solo_tx_drain.md). `releaseProof=False`.

Mit aktiven Assertions und denselben fünf Eingaben wie beim [Abgleich der Druckfahrten](solo_tx_arrivals.md#reproduktion) ausführen.

```sh
python3 -B "$R/solo_tx_matched.py" "$CURRENT" "$OBSERVER" "$ZIP" "$BIN" "$DIR"
```
