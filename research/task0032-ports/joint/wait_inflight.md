# X44 · Heizfreigabe innerhalb eines laufenden V2-Pakets

**Auch nach einem direkt vorausgehenden Empfang tritt der modellierte
Verlust auf.** [Der Prüfer](wait_inflight.py) verwendet die ersten fünf
Bytes des [22-Byte-G1 N21](../solo_endpoint_binary.py) mit dem Anfang
`cd 11 00 00 15`. Er zählt ab Byte 0. Byte 1 endet x Takte nach
dem zweiten TX. Im Verlustfall wird Byte 3 beim erkannten Start
von Byte 4 verdrängt. Der Verlust betrifft also das vierte Byte
dieses Pakets und entspricht dem dritten Byte im
[vorigen Viererfall](wait_overlap.md).

## Reihenfolge bei der ersten Öffnung

Mit der [alten Vorbereitung](wait_erx.md) würde Byte 0 bei 32 + x
oder 36 + x ab Timer1-Auswahl enden. Bei allen untersuchten x liegt das
vor Takt 165. RX hätte dort Vorrang vor TX. Deshalb setzt der neue Lauf
die erste UDR-Freigabe um die tatsächliche RX-Dauer später an. Der
Abstand zwischen beiden UDR-Freigaben bleibt 640 Takte. Das erste
Schreiben nach UDR0 endet 42 Takte nach der ersten TX-Auswahl.
Die CPU führt jeweils die beiden NOP ab `0xe7a4` zwischen den Diensten
bzw. unmittelbar nach dem zweiten Dienst aus.

| TX bei `0xec26` | Dauer für RX0 | UDR frei | Bei frühem RX0 | Bei späterem RX0 | Zweiter TX |
|---|---:|---:|---|---|---:|
| 74, ohne Marker | 82 | 114 | x 1–51, RX0 bei 165, TX bei 248 | x 52–74, TX bei 165, RX0 bei 240 | 754 |
| 84, Markertreffer | 66 | 102 | x 1–63, RX0 bei 165, TX bei 232 | x 64–84, TX bei 165, RX0 bei 244 | 742 |

Bei gleichzeitigem RX0-Abschluss und erster Öffnung gewinnt RX0.
In der zweiten Zeile gilt während RX0 noch die alte Resend-Sperre.
Der Vektor liest Byte 0 und verwirft es. Erst der zweite TX löscht
die Sperre. Das V2-Paket ist dort bereits unterwegs, keines seiner
Bytes kann eine Reaktion auf diese Markerausgabe sein.

Das COMPA-Flag erscheint 38 bzw. 50 Takte nach dem zweiten TX-Beginn.
Beim ersten Lesen danach sind 1.343 bzw. 1.353 Takte ab diesem TX
vergangen. Die Firmware legt ohne Marker Byte 0, 1 und 2 im Ring ab,
mit Marker nur 1 und 2, wenn Byte 3 verloren geht.
Je Programm ergeben sich **30 bzw. 40 eindeutige Verlustlagen**.
Bei x = 31 bzw. 41 entscheidet die Reihenfolge von Lesung und erkanntem
Start. Alle Verlustlagen haben RX0 vor dem ersten TX. Die Zeitlagen
sind keine Häufigkeiten.

## Welche Vorgeschichte noch fehlt

Beim 74er steht für die vorbereitete Antwort `ok 17` mit CR und LF
das o im Schieberegister und das k im Sendepuffer. Für das
[Fünf-Paket-Modell](../solo_tx_credit.md) mit 640 Takten Reaktion
muss ACK16 für N21 bis 114 + x − 1.280 abgeschlossen sein.
Die Ausgabe des o beginnt bei 114 − 640. Zwischen ACK16 und diesem
Beginn liegen damit mindestens 640 − x Takte, für eindeutigen Verlust
mindestens 610, für den Gleichstand 609. Unmittelbar aufeinanderfolgende
ACK16 und ACK17 schließen diesen konkreten Fall aus. Bei sofortiger
Hostreaktion entfällt dieser Ausschluss. Frühere Pakete und die
Entstehung beider ACKs im Vordergrund bleiben offen.

Der Lauf beginnt wie die [Heizprüfung](wait_grant_trace.md) mit
vorbereiteten Registern und Bewegungsdaten. Er prüft sämtliche
Befehlszeiten und wiederholt die Lesungen für alle fünf Bytes auf
einem gemeinsamen Empfänger bis zur ersten Lücke nach dem zweiten TX.
Die Übernahme von Byte 4 und die spätere Fehlerbehandlung bleiben offen.
Die gemessenen vier Druckverläufe werden hier nicht nachgebildet.

## Wiederholen

Mit [den Referenzeingaben](../solo_auto.md#wiederholen) ab
`research/task0032-ports` ausführen. Die [Tests](wait_inflight_test.py)
prüfen Priorität, Grenzwerte, Sendekredit und den Fletcher-Wert.
Je Bild stimmen 316 Fälle und 1.183 ausgeführte Befehlsadressen überein.
Die Ausgabe mit einem oder vier Prozessen einschließlich Zeilenumbruch
hat SHA-256 `316f23b8aa29877aa2f0a0e509641f10b3c86eefa24ffa189acdd2b7e7481b58`.

```sh
python3 -B joint/wait_inflight.py "$W/source" "$W/2995.zip" "$W/1431.zip" \
    "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_inflight_test
```

`prepared=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
