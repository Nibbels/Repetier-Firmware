# Vor der Entnahme von N55 fehlen selbst bei kurzen B mindestens 92 Takte

**Bei 8.989 eigenen Takten zwischen den beiden Planerlesungen
erfordert die positive Paarentscheidung mindestens 9.472 Takte
von der ersten Lesung bis zur Timer1-Auswahl für N55.** In
[Cs zweiter Fahrt](https://github.com/Nibbels/Repetier-Firmware/blob/264901115f1be948b1ebb990144fc832ab2a9346/research/task0032-ports/parallel/c/current_seam.md)
waren es 9.380. Unter den geprüften Bedingungen reicht keine
Phasenlage der PWM bei demselben Abstand. N59 war bereits bestätigt.
Die Bewegungsqueue lief zwischen den zwei X-Flanken weiter.

## Was beobachtet wurde

RF2000-X44 Solo, f37aed6b, Arduino #3006 bei 16 MHz, jeweils mit
zusätzlicher Hostpause vor N58. C hat die Fahrten ab Reset
aufgenommen. D hat die veröffentlichten Zeitpunkte nachgerechnet
und [den Entscheidungstest](https://github.com/Nibbels/Repetier-Firmware/blob/264901115f1be948b1ebb990144fc832ab2a9346/research/task0032-ports/parallel/c/current_guard.md)
auf #3006 und #1442 wiederholt. Die Rohfahrten kommen von C.

| Zeitpunkt oder Abstand in CPU-Takten | Anschluss | Neustart |
|---|---:|---:|
| Erstes Startbit von N58 | 144.006.319 | 144.010.319 |
| a, Beginn der ersten LDS | 144.101.431 | 144.105.533 |
| I, Auswahl für N55 | 144.114.770 | 144.114.913 |
| D = I − a | 13.339 | 9.380 |
| D abzüglich 8.989 + 19 eigener Takte | 4.331 | 372 |
| D abzüglich Mindestzeit mit zwei B | +3.867 | −92 |

Beim Anschluss liegen bis zur zweiten LDS 8.989 eigene und 597
B-Takte. Bis I bleiben danach 3.753 Takte. Beim Neustart liefen
bis I neben 8.714 eigenen Takten 666 Takte für COMPB. Es fehlen
**275** bis zum Beginn der zweiten LDS und zusammen mit dem
geschützten Abschluss **294** bis zur möglichen positiven
Entscheidung im selben Zeitfenster. Zwischen den beiden Lesungen
lief kein UART-Dienst. Von I bis zur zweiten LDS summieren sich
4.611 eigene Timer1-Takte, 376 COMPA, 264 COMPB, 80 Überlauf
und 275 Vordergrund auf 5.606. Verschachtelte Zeiten zählen einmal.

Die 294 gelten bei den beobachteten Kosten, die 92 schon bei
der unten hergeleiteten Untergrenze. Eine Änderung am Programm
könnte zugleich a, I oder den Rechenweg verschieben. Keiner der
Abstände ist ein Auftrag zur Beschleunigung.

## Phasenunabhängige Grenze

Vorausgesetzt sind der [laufende Timer0](solo6.md), sichtbare
B-Flags im Abstand 4.096, wirksames COMPB bis zur Quittung,
keine fremde Löschung, wacher Betrieb und dieselbe
Vordergrundklassifikation. Der Anfang a liegt im Vordergrund.
I ist die tatsächliche Auswahl, nicht der frühere Vergleich.
Kein angefangener Dienst reicht über I. Nur Timer1 lässt
Verschachtelung zu und sperrt sich selbst. Alle sieben Vektoren
beginnen auf beiden Bildern nach Eintritt und Sprung mit zwei
PUSH. Mit RETI kostet jede vollständige Auswahl mindestens
8 + 2 + 2 + 5 = 17. Jeder [vollständige B](x_pair.md)
benötigt mindestens 232 Takte.

Sei L die nachgewiesene Vordergrundarbeit ab a bis einschließlich
erfolgreicher Freigabe. Die zweite LDS liest unter CLI. Erst mit
OUT SREG nach 19 Takten ist die Auswahl im mesh-Modell wieder
möglich. Für den geprüften Pfad ist L = 8.989 + 19 = 9.008.
Das Argument gilt für alle **L ab 8.992**. Der allgemeine
Kontrollfluss liefert zwischen den Lesungen nur 584. Ein anderer
Rechenweg braucht eine eigene Einordnung.

Angenommen, eine erfolgreiche Prüfung wäre bei D < L + 464
möglich. Dann enthalten diese D Takte höchstens 463 IRQ-Takte.
Die ersten beiden sichtbaren B-Flagtermine nach a liegen
spätestens bei +4.096 und +8.192. Solange B fällig ist,
kann der Vordergrund nur eine angeschnittene Instruktion oder
nach einer Rückkehr eine offene Instruktion ausführen. Sonst
würde B oder ein höherer Dienst gewählt. Gesperrte Abschnitte
sind in der [Vordergrundkurve](solo6_fg.py) enthalten.

1. Bis zum zweiten Termin ist der erste B beendet. Insgesamt
   gibt es höchstens 27 Rückkehren. Die 28 offenen Befehle
   brauchen mit Teilung nach 20 höchstens 1.119 + 1.010 + 12
   = 2.141 Vordergrundtakte. Selbst mit allen 463 IRQ-Takten
   sind das 2.604 < 4.096. Ein vor dem Flag begonnener Dienst
   ist dabei vollständig im Fenster ab a enthalten.
2. Es bleiben höchstens r = D − L − 232 weitere IRQ-Takte.
   Bei negativem r ist die Annahme schon ausgeschlossen.
   Für r ≤ 231 passen höchstens 13 weitere Rückkehren.
   Die 14 offenen Befehle brauchen mit Anschnitt höchstens
   1.025 + 6 = 1.031. Bis I verbleiben ab dem zweiten Flag
   aber mindestens D − 8.192 = L + 232 − 8.192 + r,
   also mindestens 1.032 + r. B muss vor I ausgewählt werden.
   Wegen der fehlenden Verschachtelung ist er dann auch beendet.

Damit sind mindestens 464 IRQ-Takte notwendig. Für den betrachteten
Pfad ergibt sich **D ≥ 9.472**. Beim zusätzlichen Schutz des RJMP
im Modus delayed gilt entsprechend D ≥ 9.474. Diese notwendige
Bedingung garantiert weder die Annahme noch die spätere Reservierung.

## Wiederholung

C_DIR ist research/task0032-ports auf
`264901115f1be948b1ebb990144fc832ab2a9346`.
Dateinamen der Originalarchive und [Eingaben für D](solo6.md#wiederholung)
wie dort. OUT und ZIP absolut. Die [Tests](seam_irq_test.py)
prüfen alle 4.096 Phasen gegen alle 232 möglichen Restbudgets,
beide Schutzvarianten und die offene Untergrenze bei kürzerem L.

```sh
set -e
(cd "$C_DIR" && python3 -B -m parallel.c.current_guard "$ZIP/3006.zip" "$ZIP/1442.zip") > "$OUT/guard.txt"
python3 -B -m parallel.d.seam_irq "$C_DIR/parallel/c" "$OUT/guard.txt" "$OUT/3006.json" "$OUT/fg.json" "$ZIP/3006.zip" "$ZIP/1442.zip"
python3 -B -m unittest parallel.d.seam_irq_test
```

[Prüfer](seam_irq.py), Ergebnis mit LF, SHA-256
`ed1a2e9e8255fb43f5c70281a3ac96039c979ad820b4643fd6c615ff73d00098`.
