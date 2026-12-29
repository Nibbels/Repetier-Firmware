# X44 · Welche Arbeit in die langen Sendeabstände passt

**Beim bisherigen Grenzfall mit drei E-Diensten scheidet CR von
ACK16 bei −3.090 aus.** Die [alte Summe](wait_outlay.md) lag um
31 Takte über der Grenze. Die neue Rechnung bleibt 190 darunter,
auch wenn alle drei Timer1 mit ihrer vollen Eigenzeit zählen. Mit
den [produktiven Wegen](wait_overlap_rx.md) gelingt außerdem der
Schritt vom vorbereiteten CR zu allen [22 Positionen im nächsten
G1](wait_supply.md) unter den unten genannten Bedingungen.

## Zusammenhängende Abschnitte

Wie in der [Vorlaufrechnung](wait_chain.md) reagiert der Host mit
fünf offenen Paketen, 22 Bytes je G1 und 640 Takten je Zeichen und
Hostreaktion. Während des geprüften Reglerwegs stehen die regulären
Antworten schon zur Verfügung. Kein Nachfüllen, Resend, Marker oder
weiterer Ausgabepfad. Alle damaligen Bedingungen zu Vektoren,
Registern, Prioritäten und der über UDR fortgesetzten Ausgabe gelten.
Insbesondere ist ein freies UDR bei ausstehendem Zeichen bedienbar.
Im Folgenden beginnt der Regler vor dem jeweiligen linken Schnitt.

Ist ein Zeichenabstand länger als 640 Takte, bleibt UDR bis zum
nächsten Schreiben frei. Das gilt auch für den bis zum rechten
Schnitt erst teilweise abgelaufenen Abstand, falls er bereits länger
ist. Voriger TX-Rest und neues Schreiben kosten höchstens 32 + 42.
Kurze Abstände zählen mit 640. Bei k langen Abständen projiziert
der [Prüfer](wait_stall.py) diese k Zeitabschnitte auf die eigenen
Takte des Vordergrunds und getrennt auf den produktiven Timer1.

1. Zwischen aufeinanderfolgenden Auswahlstellen liegt jeweils ein
   Abstand. Anfang und Ende der Ausführung begrenzen die Randstücke.
   In einem langen Zeitabschnitt muss jede innere Auswahlstelle an
   einen höheren Dienst gehen. Eine TX-Auswahl ist als Rand erlaubt.
2. Mit m solchen Diensten reichen insgesamt k + m Abstände in höchstens
   k zusammenhängenden Gruppen. Angeschnittene Abstände zählen ganz.
   Berühren mehrere Gruppen denselben Abstand, reicht seine einmalige
   volle Länge. Die Gruppen dürfen direkt aneinanderstoßen.
3. Für jede Zahl von Gruppen und Abständen speichert die dynamische
   Rechnung die beste Summe bisher und die beste Summe einschließlich
   des aktuellen Abstands. Der nächste verlängert entweder die letzte
   Gruppe oder beginnt eine neue. Die [Tests](wait_stall_test.py)
   prüfen alle Teilmengen auf 64 kurzen Folgen dagegen.
4. Eine Timer1-Auswahl kann eine Vordergrundstelle belegen.
   Die übrigen höheren Dienste werden auf den Vordergrund und den
   produktiven Timer1 aufgeteilt. Die Rechnung maximiert über alle
   Aufteilungen. Derselbe Dienst kann keine Stelle in beiden Abläufen
   gleichzeitig belegen. Die anderen Timer1 werden komplett bezahlt.

Die [früheren Dienstpreise](wait_outlay.md) schließen Überhänge
ein. Die Rechnung verwendet maximal vier COMPB mit 423, 354, 354 und
423 Takten, einen Überlauf mit 85 und bis zu 22 RX mit je 82.
Bei genau einem langen Abschnitt gilt zusätzlich die dort hergeleitete
lokale RX-Grenze. Die A-Preise und die Timer1-Zahlen sind Bedingungen
für das ganze jeweilige Fenster. Die produktive Variante verlangt
eine der 16 gemessenen Folgen mit erhaltenen Öffnungen. Deren Einsatz
als obere Grenze verlangt keine tatsächlich gemeinsame Vorgeschichte.

## CR bei −3.090

Für den ersten Hotendweg mit dem vorbereiteten Registerstand
gelten −15.196 bis −3.090, also 12.106 Takte und bis zu sechs
Zeichenstarts. Bei späterem Reglerbeginn verbietet die unveränderte
[Untergrenze](wait_chain.md) von 21.353 den Eintritt. Bei früherem
Beginn reichen im alten Grenzfall schon die Abstände im Vordergrund.
Bei einer langen Wartezeit und höchstens 33 höheren Diensten passen
höchstens 232 eigene Takte des Reglers hinein. Damit bleiben in
der stabilen Rechnung bis zu 17 RX in diesem Abschnitt.

| Lange Abstände | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Drei A, alle Timer1 voll bezahlt | 3.840 | 11.916 | 11.799 | 11.258 | 10.710 | 10.156 | 9.601 |

Bei 1.716 + 1.570 + 1.405 Timer1-Takten und vier A zu 231
fehlen noch 126 Takte. Wird für den ersten Timer1 die produktive
Befehlsfolge verwendet, bleiben bei drei, vier, fünf bzw. sechs A
noch 1.300, 1.067, 834 bzw. 601 Takte bis zur Grenze.

## LF bis −3.200

Hier gelten −15.174 bis −3.200, also 11.974 Takte und höchstens
sieben Zeichenstarts. Die [spätere Regleraufnahme](wait_supply.md)
und die [notwendigen Zeichen nach dem Schnitt](wait_shifts.md)
müssen getrennt gelten. Insbesondere braucht dieser Schluss die dort
angegebene Auswahl von Vergleich 16 und den früheren E-Puls. Die
erste Spalte enthält die zusätzlichen Timer1 neben dem produktiven.
Die drei Temperaturverläufe je Kanal werden pro Grenze maximiert.

| Zusätzliche Timer1 | E-Dienste | Abstand bei Hotend allein oder mit Bett | Abstand beim Bett |
|---|---|---:|---:|
| 1.570 + 1.405 | D und ein Puls | 813 | 457 |
| 1.570 + 1.405 | dreimal 231 | 528 | 173 |
| 1.570 + 1.405 | fünfmal 231 | 62 | 293 fehlen |
| 1.570 + 1.405 ohne altes B im Fenster | fünfmal 231 | 487 | 132 |
| 1.046 + 1.405 | fünfmal 231 | 586 | 231 |
| 1.570 | fünfmal 231 | 1.469 | 1.114 |

Beim Bett mit fünf A und allen vier B kosten zwei lange Abstände
in der Obergrenze 12.267 Takte, drei lange 12.179. Es bleibt ein
offener Zeitnachweis. Ein tatsächlich verspätetes Zeichen lässt
sich aus diesen Summen nicht ableiten. Bei bereits beendeter Bedienung
des B-Flags von −17.664 entfällt der erste Betrag von 423 samt der
zugehörigen Auswahl. Diese Variante setzt den Abschluss voraus.

## Wiederholen

Mit den [vier Eingaben](../solo_auto.md#wiederholen), NumPy und
aktiven Assertions ab `research/task0032-ports`.

```sh
python3 -B -m unittest joint.wait_stall_test joint.wait_overlap_rx_test
python3 -B joint/wait_stall.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

7.159 verglichene Befehlsadressen. Der Bericht enthält die Tabellen
für alle Teilbudgets. SHA-256 der sortierten JSON-Zeile mit LF
`9812695c6cd3025e0a301b89681936f61cdcc393894a32225f83547a08d44397`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
