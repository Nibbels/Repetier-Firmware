# X44 · Welche Rückkehrzeiten die AVR-Befehle tatsächlich erreichen

**Auch nach einer ausgegebenen Z-Flanke kann der alte Timer1 ab
`0xec26` noch genau 611 Takte benötigen.** Der [Prüfer](wait_example.py)
führt den verknüpften Timer1 aus Arduino #2995 mit acht vorbereiteten
Ausgangszuständen aus. Die [Z-Frist](wait_deadline.md) und eine
Warteschwelle von mindestens 15 Schritten genügen also für sich allein
nicht, um die 611 auf 610 zu senken. Für den negativen Weg gilt die
Softwaregrenze.

| Zustand vor der Korrektur | Flanke | Neustart vor der Flanke bzw. beim Versuch | Neustart bei der Fristprobe | Rest bis RETI |
|---|---|---|---|---:|
| Negativer Rückstand, Richtung wechselt | ja | ja | nein | 611 |
| Positiver Rückstand, Richtung wechselt | ja | ja | nein | 605 |
| Ausgleich aus, Abbau um einen Schritt in beliebiger Richtung | ja | ja | nein | 584 |
| Negativer Rückstand, gleiche Richtung | nein | nein | nein | 611 |
| Negativer Rückstand, Richtung wechselt | nein | ja | ja | 608 |

Die letzte Zeile ist **nur ohne ausgegebene Flanke** mit weiterem
Richtungswechsel bei der zweiten Probe möglich. Nach der Flanke
übernimmt `0x3128a` das Vorzeichen des ursprünglichen Rückstands.
`0x31292` kombiniert es mit der neuen Stufe und `0x31294` schreibt
das Byte nach `0x020d`. Der Schritt verringert den Betrag des
Rückstands um eins. Bei bleibendem Rückstand und unverändertem Ziel
stimmen die Richtungen bei `0x28404` überein. Damit geht es beim
zweiten Vergleich nach `0x28408`. Beim ersten Vergleich kann der
kürzere Neustart über `0x28406` bereits erfolgt sein.

## Eingaben und Gegenproben

Der Zähler läuft im Modell einen Schritt pro CPU-Takt ab 100, der
anfängliche TOP ist 3.000. Beide Endlagen lassen den Schritt zu.
Die Position ist 1.000, der Z-Motor bereit und die Queue hat einen
Eintrag ohne aktiven Zeiger. Die Warteschwelle ist 320, der anfängliche
Rückstand ±400. Bei eingeschaltetem Ausgleich ist die ausgeführte
Korrektur null. Beim Abbau ist das Ziel null. Für die Flankenfälle
beträgt die Zeitbasis nach der ersten Periodengutschrift 61.001, für
die beiden letzten Zeilen eins. Im negativen Flankenfall sind es
danach B = −607 und C = 696 bei der simulierten TX-Auswahl.
Beim erneuten Test bleiben −399 Schritte. Mit 84 Takten für TX liegt
die nächste Zählerprobe P bei 1.101. Die neue Stufe ist 14.

Zwei weitere Eingaben prüfen die Rückgabe P + 1 bei `0x31090`.
Bei einem Richtungswechsel ohne Flanke und mindestens 16 Schritten
Rückstand beträgt die Stufe 15. Die Frist liegt bei 51.017. Mit
84 Takten für TX liefert die zweite Probe P = 935. Für B = 50.001
bleibt der Rest bei 608 Takten. Bei B = 50.201 ist inzwischen die
Frist erreicht, der Rest steigt auf 615. **Beide Eingaben liegen
außerhalb** von B + C ≤ 4.819. Innerhalb dieser Grenze gilt
B + P ≤ 4.819 + 84 + 625 + 4 = 5.532. Selbst die früheste mögliche
Frist von 6.002 lässt dort keine Rückgabe über `0x31090` zu.

## Geltungsbereich

Jede Eingabe läuft mit 61, 74, 78 und 84 Takten zusätzlicher Zeit
zwischen dem letzten NOP und der CLI. Diese Dauern stammen aus dem
Transportbericht des geprüften Archivs. Der Interpreter hält dabei
den Anwendungszustand fest. Er führt den TX-Handler und weitere
Nebeninterrupts nicht aus. Er prüft für den gesamten Timer1 ab
Vektorsprung jede Befehlszeit unabhängig mit der Kostenrechnung
aus dem Quellstand. Die Tabelle enthält ausschließlich den Abschnitt
ab CLI bis einschließlich RETI.

Die 32 Ausführungen sind lokale Beispiele mit vorbereiteten
Register- und Speicherwerten. Sie belegen weder eine vollständige
Druckhistorie noch die gleichzeitige Erreichbarkeit mit einem
bestimmten Vordergrund oder einer konkreten Empfangsfolge. Die
[testspezifischen Gegenproben](wait_example_test.py) prüfen auch den
exakten Fristvergleich. Für den Einzellauf aus
`research/task0032-ports` gelten die [Referenzeingaben](../solo_auto.md#wiederholen).

```sh
python3 -B joint/wait_example.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.wait_example_test
```

`prepared=True`, `syntheticTX=True`, `runHistory=False`, `releaseProof=False`.
