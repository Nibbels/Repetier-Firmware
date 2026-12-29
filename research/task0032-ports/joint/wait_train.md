# X44 · Zwei aufeinanderfolgende UDRE-Dienste im alten Timer1

**Eine erste TX-Auswahl bei `0xe7a4` kann die Freigabe bei `0xec26`
im nominalen 640-Takt-Raster vorbereiten.** Für die negative Z-Flanke
führt der [Prüfer](wait_train.py) zuerst den 78-Takt-Dienst und dann
den 84-Takt-Dienst aus. Bis zum Timer1-RETI verbleiben ab der CLI
611 Takte. Für die positive Flanke sind es 605. Die beiden
[Zustände beim Abbau](wait_example.md) ergeben jeweils 584.

## Ablauf bei negativem Rückstand und Markertreffer

Zeit null ist die Auswahl des alten Timer1. Im Modell ist bereits ein
Byte im Schieberegister und eines im Sendepuffer. Im Ring warten sechs
Bytes. Der Lesezeiger erreicht den Resend-Marker nach zwei Bytes.
Kein höher priorisierter Dienst steht bei der jeweiligen TX-Auswahl an.

| Takt | Ereignis |
|---:|---|
| 34 | Der vorbereitete Sendepuffer wird frei. UDRE0 ist gesetzt. |
| 163 | Timer1 führt SEI aus. Der folgende NOP wird noch ausgeführt. |
| 165 | Erste mögliche Auswahl bei `0xe7a4`. Der UDRE-Vektor übernimmt. |
| 207 | Das Schreiben nach UDR0 endet. Die Markierung bleibt aktiv. |
| 243 | Rückkehr zum NOP bei `0xe7a4`. Fünf Bytes stehen im Ring. |
| 674 | Der Sendepuffer wird erneut frei. Die zweite Auswahl liegt bei `0xec26`. |
| 716 | Der Vektor schreibt das nächste Byte. Anschließend löscht er die Markierung. |
| 758 | Rückkehr zur CLI bei `0xec26`. |
| 1.314 | Der Sendepuffer wird wieder frei. Die Interrupts bleiben gesperrt. |
| 1.369 | Timer1-RETI abgeschlossen. |

Am zweiten Auswahlpunkt gilt B = −685 und C = 774. Durch die erste
TX-Ausführung ist C um 78 höher und B um 78 kleiner als im
[einzelnen TX-Lauf](wait_tx.md). Die Summe bleibt 89.

## Wahl der ersten Phase

Sei T die Zahl der eigenen Timer1-Takte bis `0xec26`, einschließlich
Eintritt und Vektorsprung. T beträgt 596 für die negative Flanke und
605 für die positive. Der erste UDRE-Dienst braucht D Takte. Die
passende anfängliche Restzeit im Schieberegister ist T + D − 640.
Der Prüfer setzt diese erste Phase, führt beide UDRE-Vektoren aus
dem verknüpften Arduino-Archiv #2995 aus und prüft das Eintreffen
der zweiten Freigabe genau 640 Takte nach der ersten. Der erste
Schreibzugriff muss innerhalb dieses Intervalls liegen.

| Ringgröße beim Eintritt | TX-Dauern | Erste Freigabe negativ / positiv | Zweite Freigabe negativ / positiv |
|---:|---:|---:|---:|
| 1 | 74 und 61 | 30 / 39 | 670 / 679 |
| 5 | 74 und 74 | 30 / 39 | 670 / 679 |
| 7 | 78 und 78 | 34 / 43 | 674 / 683 |
| 6 | 78 und 84 | 34 / 43 | 674 / 683 |

Bei leer gewordenem Ring sperrt der zweite Dienst UDRIE0. Die
anderen drei Fälle haben beim Timer1-RETI wieder einen offenen
TX-Auftrag. Der [Einzelprüfer](wait_tx.py) kontrolliert für beide
Vektoraufrufe die Register, den Stack und die Speicherwirkung.
Eine zweite Rechnung bewertet die Befehlszeiten aller drei Spuren.
Vier Kontrollläufe ohne TX ergänzen 16 Läufe mit zwei Diensten.
Weitere 320 Läufe prüfen einen vorbereiteten Vordergrundstack in
allen 64 Ringlagen für die negative Flanke. Der Parameter `tail`
bei `Train.run_case` bezeichnet den Lesezeiger vor dem zweiten Dienst.

Die erste Phase, der Ring, der vorherige UDR-Inhalt und der
Bewegungszustand sind vorgegeben. Die Modellierung umfasst UDRE0,
keine physische UART und keine Aussage zu TXC0. Sie setzt den
Abstand von 640 Takten bei 16 MHz, 250.000 Baud und 8N1 voraus.
Die Erreichbarkeit aus einem vollständigen Druckverlauf sowie RX
und der Vordergrund nach der Rückkehr bleiben gesondert zu prüfen.

Aus `research/task0032-ports` mit den [Referenzeingaben](../solo_auto.md#wiederholen)
ausführen.

```sh
python3 -B joint/wait_train.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.wait_train_test
```

`prepared=True`, `modeledUDRE=True`, `syntheticTX=False`,
`runHistory=False`, `releaseProof=False`.
