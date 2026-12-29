# X44 · Laufendes G1-Paket mit E-Rückschritt und gefülltem Empfangsring

**Auch bei ausgeschaltetem Bett bleiben im vorbereiteten Modell
sechs eindeutige Verlustlagen.** Der [Prüfer](wait_packet.py) verbindet
den [letzten E-Rückschritt](wait_reverse.md) mit der [Antwort auf N17](wait_inflight.md)
und dem Beginn von N21. Er setzt keinen Resend-Marker. Im Gegensatz
zur Probe mit leerem Empfangsring liegen die drei vollständigen
V2-Pakete N18, N19 und N20 bereits im Softwarepuffer. Der Empfänger
in der Hardware beginnt ohne ältere fertige Bytes.

Die [V2-Referenzfahrt](../solo_endpoint_print.md) fordert nur die
Hotend-Heizung an. Eine gespeicherte PID-Kennung des Betts genügt
für dessen Betrieb nicht. Die erste Zeile prüft deshalb Kanal 0 mit
nur dieser aktiven Anforderung. Die beiden anderen Zeilen behandeln
zum Vergleich zwei aktive Anforderungen. Die alten Fristen und
Reglerwerte sind vorbereitet. Die Zeitangaben zählen ab der zweiten
TX-Auswahl bei `0xec26`. x ist das Ende des zweiten Bytes von N21.

| Erneuerung | Gesperrte Takte ab CLI | Erste Lesung | Eindeutiger Verlust | Gleichstand | Mindestpause vor ACK17 bei eindeutigem Verlust |
|---|---:|---:|---|---:|---:|
| Hotend allein | 368 | 1.319 | x = 1–6 | 7 | 634 |
| Hotend, Bett aktiv | 381 | 1.332 | x = 1–19 | 20 | 621 |
| Bett, Hotend aktiv | 392 | 1.343 | x = 1–30 | 31 | 610 |

Pro Zeile werden x = 1 bis 74 und beide Reihenfolgen gleichzeitiger
Empfangs- und Leseereignisse geprüft. Bei Gleichstand verdrängt nur
ein zuerst erkannter Start das vierte Byte von N21. Die 33 jeweils
gehaltenen Fälle bei Lesung zuerst verletzen die strenge Frist und
erhalten das Byte trotzdem. Die Mindestpause folgt im Fünf-Paket-Modell
aus der Hostreaktion von 640 Takten nach vollständiger ACK16.

Der RX-Ring beginnt bei Index 134 nach 68 ASCII- und 66 Binärbytes.
Die vorbereiteten weiteren 66 Bytes enden vor Index 200. Der alte
Inhalt und der Leseindex bleiben durchgehend erhalten. Bis zur ersten
Lücke steigt der Schreibindex auf 203 bzw. 204. Der Prüfer vergleicht
jedes Byte. Er sagt nichts über die spätere Verarbeitung des Fehlers
aus. Er erzeugt weder die vorausgehenden 200 Bytes auf der Leitung
noch die Vorgeschichte des Senders und der Bewegung.

## Wiederholung

Mit [den Referenzeingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports`. Je Bild stimmen 444 Fälle
und 1.180 verschiedene Befehlsadressen überein. Der Bericht mit
Zeilenumbruch hat SHA-256
`2ce22d7f171407ea76ec3cf3a995f6ef12e0cfb9a7395257a39f0cc57c73a69c`.
Der vorherige Bericht für den leeren Ring bleibt bytegleich.

```sh
python3 -B joint/wait_packet.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_packet_test joint.wait_inflight_test
```

`prepared=True`, `conditional=True`, `firstGapOnly=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
