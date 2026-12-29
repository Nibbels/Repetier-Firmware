# X44 · Leere Queue bei zwei aktiven Heizanforderungen

**Das UART-Modell kann auch im Leerlauf Byte drei verlieren.** Bei
einem gewöhnlichen TX mit 74 Takten, Rest −15 und frühem E-Puls
kostet die erste Lesung am Hotend 1.314 Takte, am Bett 1.325.
Der [Prüfer](wait_powered.py) setzt die Sendelage am Heizaufruf
voraus. Die [Vorlaufrechnung](wait_column.md) schließt diesen
TX unter ihren Bedingungen für sieben Softwarebytes an beiden
Kanälen und für 14 am Bett bereits aus.

## Hauptprobe ab Heizaufruf

Der [Regler](wait_ack.md) läuft bis zum Eintritt in
`HAL::setHeaterDuty` für Kanal 0 oder 1. Bei 200 und 60 °C Soll
erneuert er die Anforderung von 91 auf 255 bzw. 208. Am Bett ist
die vorherige Erneuerung des Hotends bereits ausgeführt. Die
gemeinsame CPU-Zeitachse mit UART, Timer0 und Timer1 beginnt
jeweils hier. Beide Freigaben bleiben gültig.

Bei +40 unterbricht Timer1 an `0xe438`. Z ist bereit, die Stufe 15,
PL1 negativ, die Queue leer und der Vorhalt null. Ein Z-Puls
verkleinert den Betrag um eins. Der **Rest nach dem Puls** beträgt
1 bis 320. Der [zweite TX](wait_train.md) erreicht `0xec26` bei
+712 bis +735. Ab seiner Auswahl zählt die Tabelle. Der erste
Byteabschluss x liegt bei 1 bis zur TX-Dauer, weitere folgen alle
640 Takte. Das COMPA-Flag bei +832 erzwingt einen Schritt vor RX1.

| Kanal | Rest | RX1 bei TX 61 / 74 / 78 / 84 | Streng ab x bei 74 | Verlust bei 74 sicher | Gleichstand bei 74 |
|---|---|---|---:|---|---|
| Hotend | −320 bis −16 | 1294 / 1307 / 1311 / 1317 | 28 | keiner | keiner |
| Hotend | −15 bis −1 | 1301 / 1314 / 1318 / 1324 | 35 | 1 | 2 |
| Hotend | +1 bis +15 | 1295 / 1308 / 1312 / 1318 | 29 | keiner | keiner |
| Hotend | +16 bis +320 | 1288 / 1301 / 1305 / 1311 | 22 | keiner | keiner |
| Bett | −320 bis −16 | 1305 / 1318 / 1322 / 1328 | 39 | 1 bis 5 | 6 |
| Bett | −15 bis −1 | 1312 / 1325 / 1329 / 1335 | 46 | 1 bis 12 | 13 |
| Bett | +1 bis +15 | 1306 / 1319 / 1323 / 1329 | 40 | 1 bis 6 | 7 |
| Bett | +16 bis +320 | 1299 / 1312 / 1316 / 1322 | 33 | keiner | keiner |

Die Zeiten gelten für Entspannungszähler null und spätere
Wiederannahme nach OUT. Zur TX-Dauer kommen 580 bis 593 für den
[Leerlauf](wait_hotonly.md), 381 oder 392 für die Erneuerung,
231 für COMPA, zwei für POP und 33 bis zur Lesung. Die UDR0-Lesung
muss für die strenge Frist vor x + 1.280 enden. Im [FIFO-Modell](wait_overlap.md)
entscheidet bei x + 1.312 die Reihenfolge von Lesung und erkanntem
vierten Start. Verlust bedeutet hier Verdrängung im USART. Bei
TX 78 unterdrückt die gesetzte Resend-Sperre zusätzlich die
Übernahme in den Softwarering.

Die späteste dritte RX-Auswahl liegt bei 1.470. Das bleibt unter
1.473 für Timer1 und 1.532 für COMPB und Überlauf in den
[gemeinsamen 10.196 Phasen](wait_vacant.md) unter denselben
Bedingungen. Ausgeführt wird je Fall eine feste Timer0-Phase.

Je Bild laufen alle x und beide Gleichstandsordnungen bei Rest
±15 und ±16 auf beiden Kanälen und allen vier TX-Wegen. Das ergibt
4.752 Ausführungen. Die übrigen 636 Reste laufen je Kanal bei
TX 74, x = 1 und Eingang zuerst. Die Gegenproben mit Rest −15
und TX 74 bringen die Summe auf 6.896 Hauptläufe je Bild.

* Ein Zähler von 1 bis 70 spart einen Takt. Bei x = 1 entsteht
  am Hotend nun Gleichstand. Am Bett bleibt der Verlust.
* Die frühere Wiederannahme nach OUT spart zwei Takte. Am Hotend
  bleibt bei allen 74 Lagen das dritte Byte erhalten.
* Mit dem Flag bei +1.792 gewinnt COMPA erst nach RX1. Alle 296
  Prüfungen beider Kanäle bestehen die strenge Frist für RX1.

## Getrennte Kontrolle mit vorigem Timer1

[Ab −3.090](wait_bed.md) gelten wieder 210 °C am Hotend, OCR0A
184, zwei positive E-Schritte und die [projizierten negativen
Z-Stufen](wait_align.md) 10 und 14. Bei −6 bzw. −2 offenen Schritten
pulst Z im zweiten Aufruf. Bei −5 bzw. −1 verschiebt die Bremsstufe
den Termin. Die beiden bisherigen Anforderungen betragen je 12
oder 91, die zugehörigen gespeicherten PWM-Werte 12 bzw. 90.

Fallen **beide** Ausgänge bei PWM-Stand 12, dauert COMPB 339
Takte. Mit Zähler null trifft Timer1 dann bei +40 auf `0xe436`,
bei 1 oder 70 sogar auf `0xe438`. In keinem dieser Fälle gewinnt
TX an `0xec26`. Bei höchstens einer fallenden Flanke sperrt die
CLI bereits vor dem Vergleich. In den 2.560 Kontrollen liegt
die zweite Lesung bei +832 bis +1.878. Erfasst sind x = 1 bis
10, beide OUT- und Empfangsordnungen sowie beide lokalen COMPB-
Reihenfolgen beim Gleichstand. Die vier N21-Bytes bleiben erhalten.
Die Kontrolle erfasst auch den Start des fünften Bytes. Der fünfte
Abschluss und der Vorlauf bis −3.090 sind offen.

Mit [gebundenen Eingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_powered_test
python3 -B joint/wait_powered.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die vier Berichte und 3.490 abgerufene Befehlsadressen stimmen
überein. SHA-256 der sortierten JSON-Zeile mit LF
`5793a9703aef0bdbe1b64415ea7d45da282881a1f6156c4fb10ecb467e2fa371`.

`conditional=True`, `prepared=True`, `simultaneousOrderProved=False`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
