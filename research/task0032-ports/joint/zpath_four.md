# X44 · Die vierte Öffnung im neuen Timer1

[Die Prüfung](zpath_four.py) schließt drei weitere Paare des
[Nachlaufs](verification.md) im Arduino-Bild #2995. Sie gelten im
breiten Modell und bei fortgesetzter Fahrt, jeweils mit und ohne
Z15 und ohne zusätzliche COMPA-Frist. Die Tabelle zählt die zuvor
verbliebenen gemeinsamen Phasen je Paar. Die Modellzeilen überlappen sich.

| Timer1 bei TX | Vordergrund | TX bis 84 | TX bis 74 | Danach |
|---|---|---:|---:|---:|
| `0xe7f6` | `0x22b16` | 100 | 60 | 0 |
| `0xe802` | `0x22b16` | 76 | 36 | 0 |
| `0x2d216` | `0x1f414` | 56 | 16 | 0 |

## Zwei getrennte Wege

Der neue Timer1 wird bei Restzeit null unmittelbar nach dem alten
Rückweg und dem Vordergrund ausgewählt. Bis dahin gab es seit TX keinen
weiteren Dienst. Die Eigenzeiten bis zur Auswahl liegen bei höchstens
505 + 199, 499 + 199 bzw. 386 + 311 Takten. Die Prüfung verwendet für
alle drei Paare 704 Takte. Das Auswahlfenster für COMPA bleibt erhalten.

Im [bisherigen Profil](../solo_tx_fresh.md) lagen die Obergrenzen der
vierten und fünften Öffnung weit auseinander. Der Aufrufgraph liefert
ab der Auswahl des neuen Timer1 einschließlich acht Takten Eintritt
zunächst 170, 171 und 172 Takte bei `0xe7a4`, `0xe7a6` und `0xe7a8`.
Bei der vierten Öffnung gibt es fünf Ziele.

| Ziel | Takte |
|---|---:|
| `0xe7ba` | 181 |
| `0xec12` | 235 |
| `0x30efa` | 308 |
| `0x2d216` | 347 |
| `0x31486` | 373 |

Ist der aktuelle Platz bei `0xebea` leer, wird schon vor dem zweiten
Zeigertest eine vierte Öffnung erreicht. Andernfalls bleibt der Zeiger
bis zum Test bei `0x313d8` gesetzt. Dazwischen liegt ein gesperrter
Abschnitt ohne Speicherschreibzugriffe. Der Prüfer kontrolliert beide
Lese- und Vergleichsfolgen sowie den dazwischenliegenden Graphen.

Außer bei `0x31486` sind bis zur vierten Öffnung höchstens 347 eigene
Takte nötig. Mit TX, einem COMPA und zwei RX ergibt das
84 + 704 + 347 + 231 + 164 = **1.530 Takte**. COMPB und der Überlauf
sind in den 10.196 gemeinsamen Phasen frühestens bei 1.532 sichtbar.
Für diese vier Ziele genügt die bisherige Suche mit dem neuen Wert
für die vierte Öffnung.

Bei `0x31486` folgen zwingend `0x31488`, `0x3148a`, `0x3148c`,
`0x30c8a` und `0x30c8e`. Die kumulierten Zeiten betragen dort 374,
376, 378, 381 und 383 Takte. Dadurch lässt sich dieser Weg gesondert
bis zur ersten Empfangslücke abschließen.

## Fristen ab der Auswahl von TX

Es gelten die [Bedingungen des verlängerten Fensters](rx_tail.md),
insbesondere ein freier Empfänger zu Beginn, 640 Takte Mindestabstand
und die autonome E-Uhr mit I = 36 ohne erneute Freigabe. Bis zur
dritten Öffnung liegen selbst mit einem COMPA und zwei RX höchstens
84 + 704 + 172 + 231 + 164 = 1.355 Takte. Für die ersten beiden
Lesezugriffe reicht daher jeweils ein zusätzlicher Dienst. Auf dem
Weg über `0x31486` werden anschließend sogar ein COMPB mit 848 Takten
und ein Überlauf mit 85 Takten zusammen angesetzt.

| Ereignis | Späteste Öffnung | Takte ab TX-Auswahl | Strikt vor |
|---|---:|---:|---:|
| RX1 liest | 2 | 1.223 | 1.280 |
| RX2 liest | 3 | 1.306 | 1.920 |
| RX3 liest | 6 | 2.525 | 2.560 |
| RX4 liest | 8 | 2.843 | 3.200 |
| RX5 beendet | 9 | 2.976 | 3.200 |

Bis zur Auswahl von RX3 vergehen ab TX-Ende höchstens
2.525 − 33 − 84 = 2.408 Takte. Ein zweites autonomes COMPA ist erst
ab 2.470 möglich. Für RX4 und RX5 sind beide COMPA enthalten. Ein
drittes COMPA, ein zweites COMPB oder ein zweiter Überlauf sind in
diesem Fenster ausgeschlossen. Endet die Kette vorher, endet auch die
Aussage dort. `releaseProof=False`.

## Anschluss und Gegenproben

Nach den [bisherigen Prüfungen](zpath_retry.md) ruft der Gesamtprüfer
`zpath_four.linked(g,start,ins,irq)` auf. Die Rückgabe ist die Spalte
ab TX-Auswahl als Tupel `(1223,1306,2525,2843,2976)`.
`zpath_four.Proof(caps).timelines(case,key,split)` übernimmt das Format
`(prices,times,when,slots,a,o)` der Vorgängerprüfung. Nur bei
`i == 0`, Grundzeit bis 704 und dem geprüften Eintritt mit Restzeit
null ändert sich `times[3]`. Die übrigen sechs Werte und die Auswahl
des Timer1 bleiben erhalten. Die [Erweiterung ab zwei vorherigen
Auswahlen](rx_tail.md) bleibt davon unberührt.

Die [Tests](zpath_four_test.py) öffnen alle 10.196 Phasen neu und
vergleichen die Präfixsuche mit allen 210 Reihenfolgen. Sie verwerfen
den früheren teuren Folgeweg und eine um 35 Takte verspätete Auswahl
auf dem Weg über `0x31486`. Bereits bei Grundzeit 705 muss die frühere
Rechnung unverändert bleiben.

```sh
python3 -B joint/zpath_four.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.zpath_four_test
```
