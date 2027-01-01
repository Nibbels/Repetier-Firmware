# X44, Bewegungsring von N271 bis hinter N273

**In den vier V2-Aufnahmen kann M400 während des letzten Empfangs
keine Entleerung von Advance beginnen.** Der [Prüfer](reloc_tail_queue.py)
verwendet die vier JSON-Spuren von [Native #1443](reloc_short_clock.md).
Die Zuordnung zum [Paar #3007/#1443](reloc_pair.md) ist vorausgesetzt.

Von S, dem ersten Startbit N271, bis einschließlich H, dem letzten
Byteende N273 plus 1.919 CPU-Takten, sind auch beide Paketlücken
enthalten. Die letzten 34 Byte sind N271 M400, N272 M114 und N273 M104 S0.
Die ersten 5.700 Byte sind vor S gelesen.

| Pause | H − S | Plätze vor S | Entnahmen | Ohne Neuzugänge mindestens | Tatsächliches Minimum | N271 in Befehls-FIFO ab H | Aufruf M400 ab H |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 ms | 235.109 | 39 | 3 | 36 | 38 | 282.598 | 290.961 |
| 200 ms | 194.593 | 20 | 2 | 18 | 19 | 253.870 | 262.017 |
| 275 ms | 182.914 | 23 | 1 | 22 | 23 | 213.596 | 220.298 |
| 500 ms | 179.147 | 21 | 1 | 20 | 20 | 213.280 | 219.982 |

Die Rechnung mit den erfassten Entnahmen braucht den Aufrufzeitpunkt nicht. Die aufgezeichneten
Änderungen des Belegungszählers und die Ringbilder stimmen zeitlich
überein. Jede Entnahme zählt selbst dann, wenn inzwischen weitere Plätze
belegt wurden. Damit bleibt `PrintLine::hasLines()` im gesamten Intervall
wahr. [Commands::waitForMotion](https://github.com/Nibbels/Repetier-Firmware/blob/64cd6eefc3847c3d96bcda732c37d0db136f45ec/Repetier/Commands.cpp#L277-L303)
prüft diesen Zustand im selben gesperrten Abschnitt wie die Entscheidung
über `advance.drain()`. Zusätzlich liegen schon die FIFO-Aufnahmen
aller drei Befehle nach H.

## Belegung auch ohne die später beobachteten Entnahmen

Die zweite Rechnung verwendet nur den bis S erreichten Ring und
die zu überbrückende Zeit. Dazu wird der Ring aus den Veröffentlichungen
und den Entnahmen vor S rekonstruiert. Die letzte Veröffentlichung
gehört jeweils zu N264. Der Kopf darf bei S sofort fertig sein, der
letzte Platz liefert keine Zeitgutschrift. Dazwischen stehen reguläre
X-Linien mit 30 oder 31 Schritten und E-Anteil. Die Rechnung verlangt
geordneten Abbau, Erhalt dieser Wege, keine Freigabe durch Abbruch
und [intakte Zeitanker](../../solo_booking_scope.md#warum-ein-zwischenvergleich-keine-zeit-zurückholt).
Sie lässt Änderungen an den Anschlussraten innerhalb des
[Zahlenbereichs](https://github.com/Nibbels/Repetier-Firmware/blob/64cd6eefc3847c3d96bcda732c37d0db136f45ec/coordination/tasks/Task0032-motion-domain-working.md)
zu. Für die X44-Queue mit Einzelpulsen und beiden Wurzeln bis 31.250
kosten die 29 oder 30 inneren Abstände je mindestens
32.000.000 / 62.500 = 512 Takte. Das gilt auch bei Wiederverwendung
der Periode. Die [ältere Rechnung](../../joint/wait_rxforkm400.md)
auf #2995 verwendete die engere Voraussetzung von 14.939.

| Pause | Dauer der inneren Linien mindestens | Plätze bei H mindestens |
|---:|---:|---:|
| 0 ms | 558.592 | 23 |
| 200 ms | 271.872 | 7 |
| 275 ms | 316.928 | 10 |
| 500 ms | 287.232 | 9 |

Auch bei 200 ms bleiben 77.279 Takte Abstand zur Summe.
Die Entnahme bei Gleichstand zählt als möglich. Als Gegenprobe
erhöht der Prüfer die Intervalllänge auf die ganze Summe. Die
strikte Bedingung für die inneren Linien ist dann verletzt.
Andere Eingangsbelegungen und längere Empfangsfenster benötigen
eigene Werte.

Ein Eintritt in `drain()`
wurde nicht direkt am PC beobachtet. Andere Aufrufer bei Pause oder
Stop bleiben außerhalb der Aussage.

```sh
python3 -B reloc_tail_queue.py "$CLOCK"
```

SHA-256 der Ergebniszeile mit LF
`b44ce042e53f8b656c95ccd649f36f654e4f785a71379ee60d8dccb7ffce2eee`.
