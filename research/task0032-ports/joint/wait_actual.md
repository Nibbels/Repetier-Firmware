# X44 · Welche Antworten der Binärhost tatsächlich erhält

**In allen vier Fahrten steht zwischen ACK15 und ACK269 genau
eine zusätzliche Zeile.** Die Firmware sendet `busy: processing`
mit CR und LF zwischen ACK78 und ACK79. Das sind 18 Bytes.
Drei frühere solche Meldungen und ein `wait` gehören zum Vorlauf.
Die Positionszeile zwischen ACK272 und ACK273 liegt außerhalb des
betrachteten Bereichs.

[Der Prüfer](wait_actual.py) liest die [fünf vollständigen
Simulationen](wait_observe.md) von #2995 einschließlich der
vier zusätzlichen Aufzeichnungen. Er verlangt dieselbe [Binärspur
wie im ursprünglichen Lauf](../solo_endpoint_print.md#prüfsummen-der-kompakten-json-ausgaben),
SHA-256 `4f4e951bea6f3525d1553f90bd6199ade4704f29d905b510c04e1bf8d19d7911`.
Bei null Pause stimmen alle Felder der ursprünglichen Spur mit der
beobachteten Fahrt überein. Alle vier Varianten bestehen zusätzlich
die bisherige [Prüfung der Pausen](../solo_endpoint_pause_check.py).

## Veröffentlichung, UDR und Übertragungsende

In jeder Fahrt werden 2.413 Zeichen gesendet. Der Prüfer verfolgt
jede Veröffentlichung am Ringkopf, auch über den Umlauf von 63 auf
null, und ordnet jedem Zeichen in FIFO-Reihenfolge genau eine UDR-Schreibung
zu. Für eine Schreibung zum Takt t ist das neue Ende der größere Wert
aus t und dem bisherigen Ende, zuzüglich 640 Takte. Das Modell
erlaubt ein wartendes Byte neben dem laufenden Schieberegister.
Für alle 259 nummerierten Antworten stimmen die errechneten LF-Enden
mit den Freigabezeiten des simulierten Hosts überein.

| Antwort | Veröffentlichung | LF vollständig übertragen |
|---|---:|---:|
| ACK15 | 120.509.407 | 120.513.940 |
| ACK16 | 120.558.494 | 120.563.027 |
| ACK17 | 120.602.563 | 120.607.096 |

Bei ACK15 sind sieben der 63 nutzbaren Softwareplätze belegt.
Bei jeder Veröffentlichung bis einschließlich ACK269 stehen nur
die eigenen sieben oder acht Bytes an. Auch zwischen den Antworten
beträgt das Maximum acht. Die 18 zusätzlichen Bytes werden einzeln
veröffentlicht. Das erste erscheint bei 128.154.245, das letzte bei
128.162.325. Dieses LF erreicht UDR bei 128.166.129 und ist bei
128.167.363 vollständig übertragen. Die Zeile war in keiner der
vier Fahrten gleichzeitig vollständig im Ring.

## Was aus den Endzeiten allein folgt

Die [Zeitgrenzen für Zusatztext](wait_notices.md) liefern diese
konservativen Obergrenzen in Millisekunden. Das letzte Eingabebyte
von M110 liegt weit vor der ersten G1-Antwort. Die Zusatzprüfung
ab Ende M114 bis LF15 liefert in allen vier Fällen höchstens 367 ms.

| Pause vor N238 | Ein Abstand | Fünf Abstände | Größter Abstand Veröffentlichung bis LF in Takten |
|---:|---:|---:|---:|
| 0 ms | 370 | 158 | 6.885 |
| 200 ms | 370 | 234 | 5.190 |
| 275 ms | 370 | 313 | 5.175 |
| 500 ms | 515 | 533 | 5.173 |

Die erste Zeitgrenze beginnt bereits mit dem vorherigen Eingabepaket.
Die zweite darf mit dem aktuellen Paket beginnen, da die Ausgabe
erst nach dessen Annahme möglich ist. Darum kann die Obergrenze
für fünf Abstände kleiner ausfallen. Beide reichen für den Ausschluss
von `wait` und einer zweiten Processing-Zeile. Die stärkere Bedingung
von höchstens 200 ms für einen offenen Teilrahmen folgt daraus nicht.
Die vier Spuren erreichen dennoch das Ende ohne Übertragungsfehler.

Diese Ergebnisse belegen die Ausgabebedingungen für genau diese
Simulationen. Die drei absichtlichen Sendepausen verletzen die
Annahme des [durchgehend nachliefernden Hosts](wait_latebytes.md).
Die Bedingungen für beliebige Phasen oder andere Druckaufträge
bleiben gesondert zu prüfen.

```sh
python3 -B joint/wait_actual.py "$out"
python3 -B -m unittest joint.wait_actual_test joint.wait_observe_test joint.wait_notices_test
```

Die sortierte JSON-Zeile mit LF hat SHA-256
`0414e63c457c562b90683152d3a6e0d31409484a4ccd1b2bb1906437816655ae`.
