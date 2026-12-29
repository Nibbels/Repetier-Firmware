# X44 · Welche E-Dienste beim Z-Warten tatsächlich ein Byte kosten

**Der Rückschritt hat dieselbe Wirkung wie der Vorwärtsschritt.** Beim
[vorbereiteten Heizfall](wait_erx.md) ergibt sich daher auch mit
negativer E-Bilanz und passender Richtung ein Verlust im UART-Modell.
Die Richtung allein genügt nicht zum Ausschluss. Der reine Wechsel
der Richtung oder ein zurückgehaltener Einzelschritt kann die strenge
Frist verletzen, ohne ein Byte aus dem Schieberegister zu verdrängen.

[Der Prüfer](wait_reverse.py) führt den verknüpften COMPA mit Advance,
Intervall 36, Vorhalt und Restwartezeit null aus. Der TX hat entweder
74 Takte ohne Marker oder 84 mit Markertreffer. Die Tabelle gilt für
COMPA vor RX1. Zeitangaben zählen ab der zweiten TX-Auswahl. P ist die
offene E-Schrittzahl. In der Zeile mit Entleerung ist das entsprechende
Bit gesetzt. Die letzte Spalte zählt die Zeitlagen, in denen das dritte
Byte bereits fertig ist, aber noch bis zum Lesen gehalten wird, bei
Lesen vor gleichzeitigem Eingang.

| P und Richtung | COMPA | Erstes Lesen 74 / 84 | Verlust bei beiden Reihenfolgen 74 / 84 | Gehalten 74 / 84 |
|---|---:|---:|---:|---:|
| 0, vorwärts | 145 | 1.257 / 1.267 | 0 / 0 | 0 / 0 |
| −1, vorwärts | 168 | 1.280 / 1.290 | 0 / 0 | 0 / 10 |
| −2, vorwärts | 183 | 1.295 / 1.305 | 0 / 0 | 15 / 25 |
| −1, vorwärts, Entleerung | 186 | 1.298 / 1.308 | 0 / 0 | 18 / 28 |
| −1, rückwärts | 231 | 1.343 / 1.353 | 30 / 40 | 33 / 33 |
| +1, vorwärts | 231 | 1.343 / 1.353 | 30 / 40 | 33 / 33 |

Bei Eingang zuerst wechselt in den beiden Pulszeilen jeweils ein
gehaltenes Byte zum Verlust. Bei COMPA **nach RX1** besteht jede
Zeitlage die strenge Frist. Die [Definitionen der beiden Grenzen](wait_overlap.md)
und das dort verwendete 608-Takt-Modell gelten unverändert.

Der Test kontrolliert zusätzlich Richtung, Pulsbreite, Timerfreigabe,
Bilanz, die drei möglichen Wege nach dem Vergleich und die einzelnen
Befehlszeiten. Bei vier Eingangsbytes gibt es je Programm 3.792 Fälle
und 1.268 verschiedene geprüfte Befehlsadressen einschließlich der
COMPA-Vorprüfung. Der Test endet an der ersten RX-Lücke. Die aktivierte
E-Uhr, der Vorgänger der Bilanz, Heizticket und Senderzustand sind
vorgegeben. Insbesondere begründet die Entleerungsprobe keinen Aufruf
von drain() bei belegter Queue. Kein Versuch am Gerät.

Ab research/task0032-ports mit den [Referenzeingaben](../solo_auto.md#wiederholen)
und aktiven Assertions wiederholen. Die Ausgabe für alle vier Programme
hat einschließlich Zeilenumbruch den SHA-256
`37ad9d2b678f18de7ab30cf8335fda1a20c7ef3d05721794bac5ad219e15abdd`.

```sh
python3 -B joint/wait_reverse.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_reverse_test
```
