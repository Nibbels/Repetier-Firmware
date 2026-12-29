# X44 · Die Z-Folgestufen im laufenden Regler

**Bei allen 4.200 vorbereiteten Abläufen je Programm bleiben die
ersten vier N21-Bytes erhalten.** Bei bereits negativer Richtung
verlängert sich Timer1 im ersten Warteaufruf des Ausschnitts um
sechs Takte. Der nächste Timer1 erreicht jetzt bei +40 `0xe408`.
Zur CLI `0xe438` fehlen noch sechs eigene Takte.

Den Unterschied macht die Z-Stufe im [vorigen Timer1](wait_handoff.md).
Bei der [Ausgangsprobe mit Stufe 15](wait_compare.md) war bei sonst
gleichem Z-Rückstand von 322 der vierte Empfang gefährdet. Der neue
[Prüfer](wait_align.py) übernimmt drei Z-Alter aus der
[Rechnung mit dem E-Primärschritt](wait_age.md). Er beginnt wieder
mit dem vorbereiteten Regler bei −3.090, positiver E-Richtung,
zwei offenen E-Schritten, leerer Queue und Motorposition 1.000.

| Vorige negative Z-Pulse | Stufe | Basis vor Vergleich 16 im Ausschnitt | Nach Gutschrift | Bei Vergleich 17 |
|---|---:|---:|---:|---:|
| 5 | 10 | 30.005 | 33.006 | 36.007 |
| 4 | 11 | 32.992 | 35.993 | 38.994 |
| 1 | 14 | 42.010 | 45.011 | 48.012 |

Für die erste und dritte Zeile passt der Abstand 3.001 zwischen
den Vergleichen 15 und 16. Der erste E-Puls ab −4.352 kann rein
rechnerisch die 17 Codes 184 bis 200 erzeugen. Das Raster prüft
alle, ohne die vorherige Auswahl zu garantieren.

Die zweite Zeile ist eine gesonderte **Projektion**. Der produktive
Vorgänger direkt vor 16 hinterlässt zunächst 34.071 und eine
Periode von 1.922. Die Summe bei 16 wird im Reglerausschnitt durch
32.992 + 3.001 dargestellt. Nur Code 191 entspricht dabei dem
berechneten ersten E-Flag. Der zugehörige Timer1 endet erst bei
−3.031. Damit liegt er selbst bei −3.090 noch auf der CPU. Dieser
Vorgänger kann den vorgegebenen freien Reglerstart nicht liefern.

## Was die geänderte Auswahl bewirkt

Das Raster übernimmt pro Stufe dieselben 40 Steuerkombinationen
und die lokalen Verzweigungen bei gleichzeitigen Timer0-Ereignissen.
Bei 188 entstehen vier Pfade, bei 191 einer und sonst zwei.
Das ergibt 1.400 Ausführungen je Stufe. Die vier Leseabschlüsse liegen
bei +238, +828 bis +1.675, +1.525 bis +1.831 und +2.282 bis +2.360.
Selbst wenn TX bei `0xec26` gewinnt, ist die unterbrochene
Vordergrundadresse eine andere. 372 solcher Auswahlen liegen bei
+879 und 48 bei +1.110. Beim erkannten Start von Byte fünf liegt
in jedem Fall nur Byte vier im Empfangspuffer.

Vom Reglerstart bis hinter diesen Start laufen alle Dienste auf
derselben CPU. Der fünfte Abschluss liegt außerhalb der Probe.
Die [Zeitgrenze des Senders](wait_outlay.md) und die vorherigen
E- und Z-Buchungen sind getrennt zu prüfen. Die Zielwechsel,
Antworthistorie und CPU-Phase sind keine durchgehend erzeugte
Druckfahrt.

Mit [gebundenen Eingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_align_test
python3 -B joint/wait_align.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die [Tests](wait_align_test.py) prüfen auch den Unterschied der
beiden Gutschriften. Vier Programme und 3.177 übereinstimmende
Befehlsadressen. SHA-256 der sortierten JSON-Zeile mit LF
`e5e7b96faeb63c5c482c433101cf72ba8aa23ac8742472035ccc058d9e2f47a0`.

`conditional=True`, `prepared=True`, `simultaneousOrderProved=False`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
